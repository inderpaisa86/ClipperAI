"""Generadores de texto para clips (D-079).

Un generador recibe un `ContextoClip` con datos ya medidos y devuelve un `TextoGenerado`. No lee la base, no usa
red y no conoce la persistencia. Para cambiar a otro generador (por ejemplo, un modelo de lenguaje local), se
implementa el protocolo `GeneradorTexto` y se registra en `service.GENERADOR_ACTIVO`. Nada más cambia.

El generador por plantillas solo nombra señales técnicas (volumen, escenas, movimiento, brillo). No afirma que
ocurra un hecho en el video. Si las señales no bastan para describir el clip, no inventa texto.
"""

from dataclasses import dataclass
from typing import Protocol

FUENTE_SENALES = "senales"
FUENTE_NINGUNA = "ninguna"
ESTADO_BORRADOR = "borrador"
ESTADO_CONTEXTO_INSUFICIENTE = "contexto_insuficiente"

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
HASHTAGS_BASE = ("#clip",)
HASHTAGS_POR_PERFIL = {"gaming": ("#gaming", "#clip")}
AVISO_SENALES = (
    "Texto basado en señales técnicas. No describe lo que ocurre en el video."
)
AVISO_SIN_TRANSCRIPCION = "Sin transcripción: no hay subtítulos ni texto del audio."
AVISO_SIN_CONTEXTO = (
    "Las señales de este candidato no bastan para describirlo. Escriba el texto a mano."
)
AVISOS_ADVERTENCIA = {
    "nucleo_corto": (
        "El núcleo del evento es más corto que el clip. El texto puede no reflejar el momento principal."
    ),
}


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


class PlantillasSenales:
    """Generador inicial: plantillas fijas que nombran solo señales medidas (D-079)."""

    id = "plantillas_senales"
    version = "1.0.0"

    def generar(self, contexto: ContextoClip) -> TextoGenerado:
        senales = senales_del_clip(contexto)
        hashtags = HASHTAGS_POR_PERFIL.get(contexto.perfil_id, HASHTAGS_BASE)
        avisos_advertencia = tuple(
            AVISOS_ADVERTENCIA[a] for a in contexto.advertencias if a in AVISOS_ADVERTENCIA
        )

        if not senales or not any(contexto.familias.values()):
            return TextoGenerado(
                estado=ESTADO_CONTEXTO_INSUFICIENTE,
                fuente=FUENTE_NINGUNA,
                titulo=None,
                descripcion=None,
                copy_social=None,
                hashtags=(),
                avisos=(AVISO_SIN_CONTEXTO, AVISO_SIN_TRANSCRIPCION) + avisos_advertencia,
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
            avisos=(AVISO_SENALES, AVISO_SIN_TRANSCRIPCION) + avisos_advertencia,
            senales=senales,
        )
