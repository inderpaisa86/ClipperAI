"""Inicio del análisis de audio de un video. Lo llama código del servidor, no un cliente HTTP."""

import sqlite3
from pathlib import Path

from app.core.errores import Conflicto, NoEncontrado, SolicitudInvalida
from app.core.huella import huella_de_directorios
from app.jobs import service as trabajos
from app.modules.analisis import service as analisis
from app.modules.audio import analizador, energia
from app.modules.audio import senales as calculo_senales
from app.modules.videos import service as videos
from app.plugins.registro import REGISTRO

TIPO_TRABAJO = "analisis_audio"
DURACION_SEGMENTO_MS = 60_000  # Múltiplo de 200 ms: las ventanas de energía quedan alineadas entre segmentos.
TIPO_SEGMENTO_ENERGIA = "energia"
TIPO_SEGMENTO_CONSOLIDACION = "consolidacion"


def configuracion_vigente() -> tuple[dict[str, float | int], str]:
    """Parámetros actuales y huella de la implementación del analizador de audio (D-066)."""
    paquete = Path(__file__).resolve().parent
    huella = huella_de_directorios((str(paquete), str(paquete.parent / "plugins")))
    return parametros_analisis(), huella


def parametros_analisis() -> dict[str, float | int]:
    """Constantes que determinan el resultado del análisis de audio. Se guardan con cada ejecución (D-063).

    Si cambia cualquiera, hay que subir la versión del analizador para que los resultados anteriores
    se consideren obsoletos (D-015).
    """
    return {
        "duracion_segmento_ms": DURACION_SEGMENTO_MS,
        "frecuencia_muestreo": energia.FRECUENCIA_MUESTREO,
        "ventana_ms": energia.VENTANA_MS,
        "suelo_db": energia.SUELO_DB,
        "umbral_minimo_db": calculo_senales.UMBRAL_MINIMO_DB,
        "umbral_maximo_db": calculo_senales.UMBRAL_MAXIMO_DB,
        "percentil_suelo": calculo_senales.PERCENTIL_SUELO,
        "margen_sobre_suelo_db": calculo_senales.MARGEN_SOBRE_SUELO_DB,
        "duracion_minima_silencio_ms": calculo_senales.DURACION_MINIMA_SILENCIO_MS,
        "profundidad_silencio_completa_db": calculo_senales.PROFUNDIDAD_SILENCIO_COMPLETA_DB,
        "salto_minimo_db": calculo_senales.SALTO_MINIMO_DB,
        "salto_completo_db": calculo_senales.SALTO_COMPLETO_DB,
    }


def planificar_segmentos(duracion_ms: int) -> list[tuple[str, int, int, int]]:
    """Segmentos de trabajo como (tipo, indice, inicio_ms, fin_ms).

    Los segmentos de energía cubren el video en bloques de 60 s. El segmento de consolidación va al final
    y abarca todo el video, porque los silencios dependen de la serie completa.
    """
    segmentos: list[tuple[str, int, int, int]] = []
    inicio = 0
    indice = 0
    while inicio < duracion_ms:
        fin = min(inicio + DURACION_SEGMENTO_MS, duracion_ms)
        segmentos.append((TIPO_SEGMENTO_ENERGIA, indice, inicio, fin))
        inicio = fin
        indice += 1
    segmentos.append((TIPO_SEGMENTO_CONSOLIDACION, 0, 0, duracion_ms))
    return segmentos


def iniciar_analisis(conexion: sqlite3.Connection, video_id: int) -> int:
    """Crea el trabajo de análisis de audio de un video y devuelve su id.

    El análisis queda en curso dentro de la misma transacción que crea el trabajo. Si el video ya tiene un
    análisis de audio completo con esta versión, lanza Conflicto.
    """
    datos = videos.datos_para_analisis(conexion, video_id)
    if not datos.tiene_audio:
        raise SolicitudInvalida("El video no tiene pista de audio.")
    if datos.duracion_ms is None or datos.duracion_ms <= 0:
        raise SolicitudInvalida("No se conoce la duración del video.")
    if not REGISTRO.existe(analizador.IDENTIFICADOR):
        raise NoEncontrado("El analizador no está disponible.")
    parametros, implementacion = configuracion_vigente()
    digest = analisis.canonico_y_hash(parametros)[1]
    if analisis.completado_vigente(
        conexion, video_id, analizador.IDENTIFICADOR, analizador.VERSION, digest, implementacion
    ):
        raise Conflicto("El audio de este video ya está analizado con esta versión, parámetros e implementación.")
    return trabajos.crear(
        conexion,
        TIPO_TRABAJO,
        {"video_id": video_id, "analizador": analizador.IDENTIFICADOR},
        planificar_segmentos(datos.duracion_ms),
        al_insertar=lambda conexion_trabajo, trabajo_id: analisis.reservar_para_trabajo(
            conexion_trabajo,
            video_id,
            analizador.IDENTIFICADOR,
            analizador.VERSION,
            trabajo_id,
            parametros=parametros,
            implementacion=implementacion,
        ),
    )
