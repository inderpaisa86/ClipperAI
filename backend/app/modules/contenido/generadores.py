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
class TranscripcionClip:
    """Texto transcrito del intervalo del clip, ya recortado al intervalo (D-088)."""

    cobertura: str
    textos: tuple[str, ...]

    def texto(self) -> str:
        return " ".join(self.textos)

    @property
    def suficiente(self) -> bool:
        return len(self.texto().split()) >= MINIMO_PALABRAS_TEXTO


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


def _extracto(texto: str) -> str:
    """Corta el texto en la última palabra completa que quepa. No añade ni cambia palabras."""
    if len(texto) <= MAXIMO_CARACTERES_EXTRACTO:
        return texto
    corte = texto.rfind(" ", 0, MAXIMO_CARACTERES_EXTRACTO)
    return texto[: corte if corte > 0 else MAXIMO_CARACTERES_EXTRACTO] + "…"


class PlantillasSenales:
    """Generador inicial: plantillas fijas que nombran señales medidas, y citan la transcripción si la hay."""

    id = "plantillas_senales"
    version = "1.1.0"

    def generar(self, contexto: ContextoClip) -> TextoGenerado:
        transcripcion = contexto.transcripcion
        if transcripcion is not None and transcripcion.suficiente:
            return self._desde_transcripcion(contexto, transcripcion)
        return self._desde_senales(contexto)

    def _desde_senales(self, contexto: ContextoClip) -> TextoGenerado:
        senales = senales_del_clip(contexto)
        hashtags = HASHTAGS_POR_PERFIL.get(contexto.perfil_id, HASHTAGS_BASE)
        avisos_advertencia = _avisos_de_advertencia(contexto)
        avisos_transcripcion = _avisos_de_transcripcion_sin_texto(contexto)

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
            titulo=f"Fragmento {inicio}–{fin}, marcado por señales técnicas",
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

    def _desde_transcripcion(self, contexto: ContextoClip, transcripcion: TranscripcionClip) -> TextoGenerado:
        senales = senales_del_clip(contexto)
        hashtags = HASHTAGS_POR_PERFIL.get(contexto.perfil_id, HASHTAGS_BASE)
        inicio = tiempo(contexto.inicio_ms)
        fin = tiempo(contexto.fin_ms)
        duracion_s = round((contexto.fin_ms - contexto.inicio_ms) / 1000)
        extracto = _extracto(transcripcion.texto())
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
        return TextoGenerado(
            estado=ESTADO_BORRADOR,
            fuente=FUENTE_TRANSCRIPCION,
            titulo=f"Fragmento {inicio}–{fin} con audio transcrito",
            descripcion=descripcion,
            copy_social=(
                "Fragmento con audio transcrito automáticamente. Revíselo antes de publicar."
            ),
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
