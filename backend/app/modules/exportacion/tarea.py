"""Tarea `exportar_candidato`. Corre en el proceso hijo del trabajo (`app.jobs.ejecutar`).

Genera el MP4 en un temporal, lo verifica con FFprobe (duración, resolución, FPS y códec) y solo entonces lo
renombra a su nombre definitivo y marca la exportación como completada, en la misma transacción del segmento.
El video original solo se lee. Si el trabajo falla o se cancela, el temporal se borra y el gancho `al_terminar`
marca la exportación como fallida o cancelada.
"""

import hashlib
import os
from typing import TYPE_CHECKING, Any

from app.core.configuracion import cargar_configuracion
from app.core.herramientas import HerramientaNoDisponible, resolver_herramienta
from app.core.plataforma import detectar_plataforma
from app.core.rutas import RaizDatos
from app.db.conexion import transaccion_inmediata
from app.jobs import service as trabajos
from app.modules.exportacion import ffmpeg, repository, service
from app.modules.exportacion.ffmpeg import ErrorExportacion
from app.modules.videos import service as videos
from app.modules.videos.ffprobe import leer_metadatos

if TYPE_CHECKING:
    from app.jobs.contexto import ContextoTrabajo

VERSION_EXPORTADOR = "1.0.0"
TOLERANCIA_DURACION_S = 0.25
TOLERANCIA_FPS = 0.05


def exportar(payload: dict[str, Any], ctx: "ContextoTrabajo") -> None:
    formato = str(payload["formato"])
    conexion = ctx.conexion
    fila = repository.obtener_por_trabajo(conexion, ctx.trabajo_id)
    if fila is None:
        raise ValueError("La exportación ya no existe.")
    exportacion_id = int(fila["id"])

    if not trabajos.marcar_segmento_procesando(conexion, ctx.trabajo_id, ctx.token, service.TIPO_SEGMENTO, 0):
        return
    with transaccion_inmediata(conexion):
        repository.fijar_estado(conexion, exportacion_id, "procesando", trabajos.ahora_iso(), progreso=0)
    ctx.verificar_cancelacion()

    configuracion = cargar_configuracion()
    sistema = detectar_plataforma().sistema
    try:
        ejecutable = resolver_herramienta("ffmpeg", configuracion.ffmpeg, sistema)
    except HerramientaNoDisponible as error:
        raise ErrorExportacion(str(error)) from error

    video_id = int(fila["video_id"])
    datos_video = videos.obtener(conexion, video_id)
    origen = videos.ruta_para_analisis(conexion, video_id)
    proyecto_id = datos_video.proyecto_id
    relativo = service.ruta_relativa(
        proyecto_id, video_id, int(fila["generacion_id"]), int(fila["candidato_id"]), formato
    )
    raiz = RaizDatos(ctx.ruta_db.parent)
    destino = raiz.resolver(relativo)
    destino.parent.mkdir(parents=True, exist_ok=True)
    temporal = destino.with_name(destino.name + ".tmp")

    inicio_ms = int(fila["inicio_ms"])
    fin_ms = int(fila["fin_ms"])
    duracion_ms = fin_ms - inicio_ms
    try:
        comando = ffmpeg.comando_recorte(ejecutable, origen, temporal, inicio_ms, fin_ms, formato)
        ffmpeg.ejecutar(comando, ffmpeg.limite_ejecucion_s(duracion_ms), ctx.cancelado)
        datos = _verificar(temporal, configuracion, sistema, datos_video, formato, duracion_ms)
    except BaseException:
        temporal.unlink(missing_ok=True)
        raise

    ctx.verificar_cancelacion()
    datos["archivo_relativo"] = relativo
    datos["archivo_sha256"] = _sha256(temporal)
    datos["archivo_bytes"] = temporal.stat().st_size
    os.replace(temporal, destino)
    try:
        trabajos.confirmar_segmento(
            conexion,
            ctx.trabajo_id,
            ctx.token,
            service.TIPO_SEGMENTO,
            0,
            None,
            None,
            VERSION_EXPORTADOR,
            persistir=lambda c: repository.completar(c, exportacion_id, datos, trabajos.ahora_iso()),
        )
    except BaseException:
        # La base no confirmó el archivo: se retira para no dejar un clip sin fila.
        destino.unlink(missing_ok=True)
        raise
    ctx.progreso(100)


def _verificar(
    ruta,
    configuracion,
    sistema: str,
    datos_video,
    formato: str,
    duracion_ms: int,
) -> dict[str, Any]:
    """Comprueba el MP4 generado. Lanza ErrorExportacion si no coincide con lo pedido."""
    try:
        meta = leer_metadatos(ruta, configuracion.ffprobe, sistema, ruta.stat().st_size)
    except Exception as error:  # noqa: BLE001 - cualquier fallo de lectura es un clip no verificable
        raise ErrorExportacion(f"El clip generado no se pudo leer: {error}") from error

    if meta.duracion_segundos is None:
        raise ErrorExportacion("El clip generado no tiene duración medible.")
    if abs(meta.duracion_segundos - duracion_ms / 1000) > TOLERANCIA_DURACION_S:
        raise ErrorExportacion(
            f"La duración del clip ({meta.duracion_segundos:.2f} s) no coincide con el candidato "
            f"({duracion_ms / 1000:.2f} s)."
        )
    if meta.codec_video != "h264":
        raise ErrorExportacion(f"El clip no tiene el códec esperado: {meta.codec_video}.")

    if formato == ffmpeg.FORMATO_VERTICAL:
        esperado = (ffmpeg.ANCHO_VERTICAL, ffmpeg.ALTO_VERTICAL)
    else:
        esperado = (datos_video.ancho // 2 * 2, datos_video.alto // 2 * 2)
    if (meta.ancho, meta.alto) != esperado:
        raise ErrorExportacion(
            f"La resolución del clip ({meta.ancho}x{meta.alto}) no es la esperada ({esperado[0]}x{esperado[1]})."
        )

    fps_origen = datos_video.fps
    if fps_origen is not None and meta.fps is not None and abs(meta.fps - fps_origen) > TOLERANCIA_FPS:
        raise ErrorExportacion(f"Los FPS del clip ({meta.fps}) no coinciden con el video ({fps_origen}).")

    return {
        "ancho": meta.ancho,
        "alto": meta.alto,
        "fps": meta.fps,
        "duracion_ms": round(meta.duracion_segundos * 1000),
    }


def _sha256(ruta) -> str:
    digest = hashlib.sha256()
    with ruta.open("rb") as entrada:
        for bloque in iter(lambda: entrada.read(1024 * 1024), b""):
            digest.update(bloque)
    return digest.hexdigest()


def al_terminar(conexion, trabajo_id: int, estado: str, error: str | None) -> None:
    """Gancho de `jobs`: marca la exportación de un trabajo que terminó sin éxito."""
    ahora = trabajos.ahora_iso()
    if estado == "cancelado":
        repository.cerrar_por_trabajo(conexion, trabajo_id, "cancelado", None, ahora)
    else:
        repository.cerrar_por_trabajo(
            conexion, trabajo_id, "fallido", error or "La exportación falló sin detalle.", ahora
        )
