"""Tarea `analizar_contexto_visual` (D-103). Corre en el proceso hijo del trabajo (`app.jobs.ejecutar`).

Lee el video por bloques con FFmpeg, mide cada muestra, clasifica y guarda todo en una sola transacción. El video
original solo se lee y no se escriben archivos: el resultado va a la base.
"""

import json
import time
import tracemalloc
from typing import TYPE_CHECKING, Any

from app.core.configuracion import cargar_configuracion
from app.core.herramientas import resolver_herramienta
from app.core.plataforma import detectar_plataforma
from app.db.conexion import transaccion_inmediata
from app.jobs import service as trabajos
from app.modules.contexto_visual import repository, service
from app.modules.contexto_visual.clasificador import clasificar
from app.modules.contexto_visual.muestreo import medir_video
from app.modules.contexto_visual.parametros import PARAMETROS, UMBRALES, VERSION_MUESTREO
from app.modules.videos import service as videos
from app.perfiles.modelo import canonico

if TYPE_CHECKING:
    from app.jobs.contexto import ContextoTrabajo


class ErrorContexto(RuntimeError):
    """El análisis no puede completarse. El mensaje se muestra al usuario."""


def analizar(payload: dict[str, Any], ctx: "ContextoTrabajo") -> None:
    conexion = ctx.conexion
    fila = repository.obtener_por_trabajo(conexion, ctx.trabajo_id)
    if fila is None:
        raise ErrorContexto("El análisis de contexto ya no existe.")
    contexto_id = int(fila["id"])
    video_id = int(fila["video_id"])
    if not trabajos.marcar_segmento_procesando(conexion, ctx.trabajo_id, ctx.token, service.TIPO_SEGMENTO, 0):
        return
    with transaccion_inmediata(conexion):
        repository.fijar_estado(conexion, contexto_id, "procesando", trabajos.ahora_iso(), progreso=0)
    ctx.verificar_cancelacion()

    datos_video = videos.datos_para_analisis(conexion, video_id)
    if not datos_video.duracion_ms or datos_video.ancho is None or datos_video.alto is None:
        raise ErrorContexto("No se conocen la duración o las dimensiones del video.")
    ruta = videos.ruta_para_analisis(conexion, video_id)
    ffmpeg = resolver_herramienta("ffmpeg", cargar_configuracion().ffmpeg, detectar_plataforma().sistema)

    def progreso(valor: int) -> None:
        ctx.progreso(valor)
        with transaccion_inmediata(conexion):
            repository.fijar_progreso(conexion, contexto_id, valor, trabajos.ahora_iso())

    inicio = time.perf_counter()
    tracemalloc.start()
    try:
        muestras = medir_video(
            ffmpeg, ruta, int(datos_video.duracion_ms), (datos_video.ancho, datos_video.alto), PARAMETROS,
            ctx.verificar_cancelacion, progreso,
        )
        _, pico = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    segundos = time.perf_counter() - inicio
    if len(muestras) == 0:
        raise ErrorContexto("FFmpeg no entregó fotogramas del video.")
    ctx.verificar_cancelacion()
    resultado = clasificar(muestras, UMBRALES)
    resumen = {
        **resultado.resumen(),
        "version_muestreo": VERSION_MUESTREO,
        "segundos_proceso": round(segundos, 1),
        "pico_memoria_python_mb": round(pico / 1e6, 1),
        "duracion_video_ms": int(datos_video.duracion_ms),
    }
    datos = {
        "version_clasificador": resultado.version,
        "muestras": len(muestras),
        "muestras_json": json.dumps(muestras.a_dict(), separators=(",", ":")),
        "intervalos_json": canonico([i.a_dict() for i in resultado.intervalos]),
        "resumen_json": canonico(resumen),
    }
    trabajos.confirmar_segmento(
        conexion, ctx.trabajo_id, ctx.token, service.TIPO_SEGMENTO, 0, None, None, VERSION_MUESTREO,
        persistir=lambda c: repository.completar(c, contexto_id, datos, trabajos.ahora_iso()),
    )
    ctx.progreso(100)


def al_terminar(conexion, trabajo_id: int, estado: str, error: str | None) -> None:
    """Gancho de `jobs`: marca el análisis de un trabajo que terminó sin éxito."""
    ahora = trabajos.ahora_iso()
    if estado == "cancelado":
        repository.cerrar_por_trabajo(conexion, trabajo_id, "cancelado", None, ahora)
    else:
        repository.cerrar_por_trabajo(conexion, trabajo_id, "fallido", error or "El análisis falló sin detalle.", ahora)
