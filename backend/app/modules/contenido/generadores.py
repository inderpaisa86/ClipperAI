"""Generadores de texto para clips (D-079, D-088).

Un generador recibe un `ContextoClip` con datos ya medidos y devuelve un `TextoGenerado`. No lee la base, no usa
red y no conoce la persistencia. Para cambiar a otro generador (por ejemplo, un modelo de lenguaje local), se
implementa el protocolo `GeneradorTexto` y se registra en `service.GENERADOR_ACTIVO`. Nada más cambia.

Hay dos fuentes de texto:
- Señales técnicas: solo nombran señales medidas. No afirman que ocurra un hecho en el video.
- Transcripción (D-088): cita el texto reconocido del intervalo del clip, marcado como reconocimiento automático.
  Solo se usa si hay al menos MINIMO_PALABRAS_TEXTO palabras. El título no afirma nada que el texto no diga.

Sin transcripción, el resultado es el mismo que antes de D-088.
"""

import re
from dataclasses import dataclass
from typing import Protocol

FUENTE_SENALES = "senales"
FUENTE_TRANSCRIPCION = "transcripcion"
FUENTE_NINGUNA = "ninguna"
ESTADO_BORRADOR = "borrador"
ESTADO_CONTEXTO_INSUFICIENTE = "contexto_insuficiente"

COBERTURA_COMPLETA = "completa"

# Solo características que se miden sin transcripción. `densidad_habla` y `palabras_clave` quedan fuera hasta que
# exista transcripción: sin ella su valor es cero y no describen nada.
ETIQUETAS_SENAL = {
    "contraste_audio": "subida de volumen",
    "salto_audio": "salto brusco de volumen",
    "movimiento_relativo": "movimiento por encima de lo habitual en este video",
    "episodios_escena": "cambios de escena",
    "cambio_brillo": "cambio de brillo",
    "contraste_tras_silencio": "volumen tras una pausa",
}
MAXIMO_SENALES_EN_TEXTO = 3
MINIMO_PALABRAS_TEXTO = 4
MAXIMO_CARACTERES_EXTRACTO = 300
# Elección de la oración que sirve de título (D-093).
MAXIMO_CARACTERES_TITULO = 70
MAXIMO_CARACTERES_COPY = 200
PALABRAS_MIN_TITULO = 4
PALABRAS_MAX_TITULO = 14
PALABRAS_IDEAL_TITULO = 8
PROPORCION_MIN_PALABRAS_DISTINTAS = 0.6
PUNTOS_PREGUNTA = 3.0
PUNTOS_EXCLAMACION = 2.0
PATRON_FIN_ORACION = re.compile(r"(?<=[.!?…])\s+")
# Criterios PROVISIONALES de fiabilidad de un segmento (D-094). Salen de 7 ventanas de un solo video (Warzone, modelos
# base y small) y no están validados. Se ajustarán con las medidas guardadas de más videos. Un segmento es fiable solo
# si cumple los tres que tenga medidos y tiene `avg_logprob`.
AVG_LOGPROB_MINIMO = -0.9
NO_SPEECH_MAXIMO = 0.6
PROBABILIDAD_PALABRAS_MINIMA = 0.5
AVISO_TEXTO_POCO_FIABLE = (
    "El reconocimiento de voz tiene poca confianza en este fragmento. No se usó su texto para el título."
)
AVISO_PARTE_POCO_FIABLE = "Se omitieron partes del audio con poca confianza de reconocimiento."
AVISO_SIN_CONFIANZA = (
    "Esta transcripción no guardó medidas de confianza. No se usó su texto para el título. Vuelva a transcribir "
    "el video para obtener títulos desde el audio."
)
AVISO_TITULO_DE_LA_TRANSCRIPCION = (
    "El título y el texto para redes son una frase del audio reconocido. Confirme que es correcta antes de publicar."
)
HASHTAGS_BASE = ("#clip",)
HASHTAGS_POR_PERFIL = {"gaming": ("#gaming", "#clip")}
AVISO_SENALES = (
    "Texto basado en señales técnicas. No describe lo que ocurre en el video."
)
AVISO_SIN_TRANSCRIPCION = "Sin transcripción: no hay subtítulos ni texto del audio."
AVISO_SIN_TEXTO_EN_INTERVALO = "La transcripción no contiene texto en el intervalo de este clip."
AVISO_TEXTO_INSUFICIENTE = "El texto transcrito es demasiado corto para describir el clip."
AVISO_COBERTURA_PARCIAL = "La transcripción cubre solo una parte del clip. El texto puede estar incompleto."
AVISO_TRANSCRIPCION_AUTOMATICA = (
    "Texto reconocido automáticamente. Puede contener errores de reconocimiento."
)
AVISO_SIN_CONTEXTO = (
    "Las señales de este candidato no bastan para describirlo. Escriba el texto a mano."
)
AVISOS_ADVERTENCIA = {
    "nucleo_corto": (
        "El núcleo del evento es más corto que el clip. El texto puede no reflejar el momento principal."
    ),
}


@dataclass(frozen=True)
class ConfianzaSegmento:
    """Medidas de confianza del reconocimiento para un segmento (D-094). None si no se guardaron."""

    avg_logprob: float | None = None
    no_speech_prob: float | None = None
    prob_palabras: float | None = None

    @property
    def es_fiable(self) -> bool:
        if self.avg_logprob is None or self.avg_logprob < AVG_LOGPROB_MINIMO:
            return False
        if self.no_speech_prob is not None and self.no_speech_prob > NO_SPEECH_MAXIMO:
            return False
        return self.prob_palabras is None or self.prob_palabras >= PROBABILIDAD_PALABRAS_MINIMA


@dataclass(frozen=True)
class TranscripcionClip:
    """Texto transcrito del intervalo del clip, ya recortado al intervalo (D-088).

    `confianza` va en paralelo a `textos` (D-094). Vacío, o con una longitud distinta, equivale a "sin medidas".
    """

    cobertura: str
    textos: tuple[str, ...]
    confianza: tuple[ConfianzaSegmento | None, ...] = ()

    def texto(self) -> str:
        return " ".join(self.textos)

    @property
    def suficiente(self) -> bool:
        return len(self.texto().split()) >= MINIMO_PALABRAS_TEXTO

    @property
    def tiene_confianza(self) -> bool:
        return len(self.confianza) == len(self.textos) and any(
            c is not None and c.avg_logprob is not None for c in self.confianza
        )

    def grupos_fiables(self) -> tuple[str, ...]:
        """Textos de los tramos de segmentos fiables seguidos. Un segmento dudoso corta el tramo."""
        grupos: list[list[str]] = []
        anterior_fiable = False
        for texto, medida in zip(self.textos, self.confianza):
            fiable = medida is not None and medida.es_fiable
            if fiable:
                if anterior_fiable:
                    grupos[-1].append(texto)
                else:
                    grupos.append([texto])
            anterior_fiable = fiable
        return tuple(" ".join(g) for g in grupos)

    @property
    def hay_partes_dudosas(self) -> bool:
        return any(medida is None or not medida.es_fiable for medida in self.confianza)


@dataclass(frozen=True)
class ContextoClip:
    """Datos medidos de un candidato. Son la única fuente de un texto generado por señales."""

    inicio_ms: int
    fin_ms: int
    perfil_id: str
    nivel: str | None
    desglose: dict[str, float]
    familias: dict[str, bool]
    advertencias: tuple[str, ...] = ()
    # None si el video no tiene transcripción que solape el clip. Sin él, el texto es el de antes de D-088.
    transcripcion: TranscripcionClip | None = None


@dataclass(frozen=True)
class TextoGenerado:
    estado: str
    fuente: str
    titulo: str | None
    descripcion: str | None
    copy_social: str | None
    hashtags: tuple[str, ...]
    avisos: tuple[str, ...]
    senales: tuple[str, ...]


class GeneradorTexto(Protocol):
    @property
    def id(self) -> str: ...

    @property
    def version(self) -> str: ...

    def generar(self, contexto: ContextoClip) -> TextoGenerado: ...


def tiempo(ms: int) -> str:
    """Formato mm:ss, o h:mm:ss desde una hora."""
    total = ms // 1000
    horas, resto = divmod(total, 3600)
    minutos, segundos = divmod(resto, 60)
    if horas:
        return f"{horas}:{minutos:02d}:{segundos:02d}"
    return f"{minutos:02d}:{segundos:02d}"


def senales_del_clip(contexto: ContextoClip) -> tuple[str, ...]:
    """Características con puntos positivos que sí se miden sin transcripción, de mayor a menor aporte."""
    activas = [(valor, clave) for clave, valor in contexto.desglose.items() if valor > 0 and clave in ETIQUETAS_SENAL]
    activas.sort(key=lambda par: (-par[0], par[1]))
    return tuple(clave for _, clave in activas[:MAXIMO_SENALES_EN_TEXTO])


def _extracto(texto: str, maximo: int = MAXIMO_CARACTERES_EXTRACTO) -> str:
    """Corta el texto en la última palabra completa que quepa. No añade ni cambia palabras."""
    if len(texto) <= maximo:
        return texto
    corte = texto.rfind(" ", 0, maximo)
    return texto[: corte if corte > 0 else maximo] + "…"


def titulo_neutro(contexto: ContextoClip) -> str:
    """Título presentable que solo dice lo medido: duración e intervalo. No afirma nada del contenido."""
    duracion_s = round((contexto.fin_ms - contexto.inicio_ms) / 1000)
    return f"Fragmento de {duracion_s} s ({tiempo(contexto.inicio_ms)}–{tiempo(contexto.fin_ms)})"


def _oraciones(texto: str) -> list[str]:
    """Separa en oraciones por la puntuación final que escribe el reconocimiento. Sin puntuación, es una sola."""
    return [o.strip() for o in PATRON_FIN_ORACION.split(texto) if o.strip()]


def _puntuar_frase(frase: str) -> float | None:
    """Puntúa una oración como posible título. `None` si no sirve (muy corta, muy larga o repetitiva)."""
    palabras = [p.strip(".,;:!?¿¡…«»\"'").lower() for p in frase.split()]
    palabras = [p for p in palabras if p]
    if not PALABRAS_MIN_TITULO <= len(palabras) <= PALABRAS_MAX_TITULO:
        return None
    if len(set(palabras)) / len(palabras) < PROPORCION_MIN_PALABRAS_DISTINTAS:
        return None  # "eh eh eh" o una palabra repetida: casi seguro un error de reconocimiento.
    puntos = 0.0
    if frase.endswith("?"):
        puntos += PUNTOS_PREGUNTA
    elif frase.endswith("!"):
        puntos += PUNTOS_EXCLAMACION
    # Entre las demás, se prefiere la que tiene longitud de título (cerca de PALABRAS_IDEAL_TITULO).
    puntos -= abs(len(palabras) - PALABRAS_IDEAL_TITULO) * 0.1
    return puntos


def frase_destacada(texto: str) -> str | None:
    """Oración del propio texto transcrito que mejor sirve de título. Nunca añade ni cambia palabras.

    Prefiere una pregunta, luego una exclamación y luego la de longitud más cercana a un título. Si hay empate,
    la que aparece primero. Devuelve `None` si ninguna oración sirve, y entonces se usa el título neutro.
    """
    return frase_destacada_de_grupos((texto,))


def frase_destacada_de_grupos(grupos: tuple[str, ...]) -> str | None:
    """Como `frase_destacada`, pero las oraciones no cruzan de un grupo a otro (un tramo dudoso las separa)."""
    mejor: tuple[float, str] | None = None
    for grupo in grupos:
        for frase in _oraciones(grupo):
            puntos = _puntuar_frase(frase)
            if puntos is not None and (mejor is None or puntos > mejor[0]):
                mejor = (puntos, frase)
    return mejor[1] if mejor is not None else None


def titulo_desde_frase(frase: str) -> str:
    """Quita el punto final, pone la inicial en mayúscula y corta en palabra completa si excede el límite."""
    titulo = frase.strip().rstrip(".…").strip()
    if len(titulo) > MAXIMO_CARACTERES_TITULO:
        corte = titulo.rfind(" ", 0, MAXIMO_CARACTERES_TITULO)
        titulo = titulo[: corte if corte > 0 else MAXIMO_CARACTERES_TITULO].rstrip(",;: ") + "…"
    for i, caracter in enumerate(titulo):
        if caracter.isalpha():
            return titulo[:i] + caracter.upper() + titulo[i + 1 :]
    return titulo


class PlantillasSenales:
    """Generador inicial: plantillas fijas que nombran señales medidas, y citan la transcripción si la hay.

    Versión 1.2.0: con transcripción suficiente, el título y el texto para redes usan una oración del propio
    audio; sin ella, el título es neutro (duración e intervalo). No inventa hechos, emociones ni diálogos.
    Versión 1.3.0 (D-094): solo se usan segmentos con confianza de reconocimiento suficiente. Sin medidas de
    confianza, o si ningún segmento es fiable, el título es neutro.
    """

    id = "plantillas_senales"
    version = "1.3.0"

    def generar(self, contexto: ContextoClip) -> TextoGenerado:
        transcripcion = contexto.transcripcion
        if transcripcion is not None and transcripcion.suficiente:
            if not transcripcion.tiene_confianza:
                # Transcripción anterior a D-094: no hay evidencia de fiabilidad, así que el título es neutro.
                return self._desde_transcripcion(contexto, transcripcion, None)
            grupos = transcripcion.grupos_fiables()
            if len(" ".join(grupos).split()) >= MINIMO_PALABRAS_TEXTO:
                return self._desde_transcripcion(contexto, transcripcion, grupos)
            return self._desde_senales(contexto, texto_poco_fiable=True)
        return self._desde_senales(contexto)

    def _desde_senales(self, contexto: ContextoClip, texto_poco_fiable: bool = False) -> TextoGenerado:
        senales = senales_del_clip(contexto)
        hashtags = HASHTAGS_POR_PERFIL.get(contexto.perfil_id, HASHTAGS_BASE)
        avisos_advertencia = _avisos_de_advertencia(contexto)
        avisos_transcripcion = (
            (AVISO_TEXTO_POCO_FIABLE,) if texto_poco_fiable else _avisos_de_transcripcion_sin_texto(contexto)
        )

        if not senales or not any(contexto.familias.values()):
            return TextoGenerado(
                estado=ESTADO_CONTEXTO_INSUFICIENTE,
                fuente=FUENTE_NINGUNA,
                titulo=None,
                descripcion=None,
                copy_social=None,
                hashtags=(),
                avisos=(AVISO_SIN_CONTEXTO,) + avisos_transcripcion + avisos_advertencia,
                senales=(),
            )

        inicio = tiempo(contexto.inicio_ms)
        fin = tiempo(contexto.fin_ms)
        duracion_s = round((contexto.fin_ms - contexto.inicio_ms) / 1000)
        etiquetas = ", ".join(ETIQUETAS_SENAL[s] for s in senales)
        return TextoGenerado(
            estado=ESTADO_BORRADOR,
            fuente=FUENTE_SENALES,
            # El título no nombra una señal como si fuera lo que ocurre en el clip. Las señales van en la descripción.
            titulo=titulo_neutro(contexto),
            descripcion=(
                f"Fragmento de {duracion_s} s, de {inicio} a {fin}. Señales detectadas: {etiquetas}. "
                "Las señales miden el audio y el video. No indican qué ocurre en la escena."
            ),
            copy_social=(
                f"Fragmento seleccionado por señales de audio y video ({etiquetas}). "
                "Revíselo antes de publicar."
            ),
            hashtags=hashtags,
            avisos=(AVISO_SENALES,) + avisos_transcripcion + avisos_advertencia,
            senales=senales,
        )

    def _desde_transcripcion(
        self, contexto: ContextoClip, transcripcion: TranscripcionClip, grupos: tuple[str, ...] | None
    ) -> TextoGenerado:
        """`grupos` son los tramos fiables. None si la transcripción no tiene medidas: se cita, pero sin título."""
        senales = senales_del_clip(contexto)
        hashtags = HASHTAGS_POR_PERFIL.get(contexto.perfil_id, HASHTAGS_BASE)
        inicio = tiempo(contexto.inicio_ms)
        fin = tiempo(contexto.fin_ms)
        duracion_s = round((contexto.fin_ms - contexto.inicio_ms) / 1000)
        extracto = _extracto(" ".join(grupos) if grupos is not None else transcripcion.texto())
        descripcion = (
            f"Fragmento de {duracion_s} s, de {inicio} a {fin}. "
            f"Texto reconocido automáticamente (puede contener errores): «{extracto}»."
        )
        if senales:
            etiquetas = ", ".join(ETIQUETAS_SENAL[s] for s in senales)
            descripcion += f" Señales detectadas: {etiquetas}."
        avisos = [AVISO_TRANSCRIPCION_AUTOMATICA]
        if transcripcion.cobertura != COBERTURA_COMPLETA:
            avisos.append(AVISO_COBERTURA_PARCIAL)
        if grupos is not None and transcripcion.hay_partes_dudosas:
            avisos.append(AVISO_PARTE_POCO_FIABLE)
        frase = frase_destacada_de_grupos(grupos) if grupos is not None else None
        if grupos is None:
            avisos.append(AVISO_SIN_CONFIANZA)
        if frase is not None:
            titulo = titulo_desde_frase(frase)
            copy_social = _extracto(frase, MAXIMO_CARACTERES_COPY)
            avisos.append(AVISO_TITULO_DE_LA_TRANSCRIPCION)
        else:
            titulo = titulo_neutro(contexto)
            copy_social = "Fragmento con audio transcrito automáticamente. Revíselo antes de publicar."
        return TextoGenerado(
            estado=ESTADO_BORRADOR,
            fuente=FUENTE_TRANSCRIPCION,
            titulo=titulo,
            descripcion=descripcion,
            copy_social=copy_social,
            hashtags=hashtags,
            avisos=tuple(avisos) + _avisos_de_advertencia(contexto),
            senales=senales,
        )


def _avisos_de_advertencia(contexto: ContextoClip) -> tuple[str, ...]:
    return tuple(AVISOS_ADVERTENCIA[a] for a in contexto.advertencias if a in AVISOS_ADVERTENCIA)


def _avisos_de_transcripcion_sin_texto(contexto: ContextoClip) -> tuple[str, ...]:
    """Qué decir del audio cuando no hay texto usable. Sin transcripción, mantiene el aviso de siempre."""
    transcripcion = contexto.transcripcion
    if transcripcion is None:
        return (AVISO_SIN_TRANSCRIPCION,)
    if not transcripcion.textos:
        aviso = AVISO_SIN_TEXTO_EN_INTERVALO
    else:
        aviso = AVISO_TEXTO_INSUFICIENTE
    if transcripcion.cobertura != COBERTURA_COMPLETA:
        return (aviso, AVISO_COBERTURA_PARCIAL)
    return (aviso,)
