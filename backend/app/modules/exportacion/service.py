"""Exportación de candidatos aceptados a MP4 (D-078): solicitud, consulta y archivo.

Cada exportación es un trabajo de la cola (`exportar_candidato`). La solicitud valida todos los candidatos antes de
crear nada, así un lote con un candidato no aceptado no deja trabajos a medias. Una exportación activa o completada
del mismo candidato y formato se devuelve en lugar de crear otra.
"""

import logging
import sqlite3
from pathlib import Path
from typing import Any

from app.core.errores import Conflicto, NoEncontrado, SolicitudInvalida
from app.core.rutas import RaizDatos
from app.jobs import service as trabajos
from app.modules.ajustes import service as ajustes
from app.modules.candidates import service as candidatos
from app.modules.exportacion import repository
from app.modules.exportacion.ffmpeg import FORMATOS
from app.modules.videos import service as videos

log = logging.getLogger("clipperai.exportacion")

TIPO_TRABAJO = "exportar_candidato"
TIPO_SEGMENTO = "exportacion"
DIRECTORIO_RAIZ = "exportaciones"
MAXIMO_LOTE = 50


def ruta_relativa(
    proyecto_id: int,
    video_id: int,
    generacion_id: int,
    candidato_id: int,
    formato: str,
    limites_ajustados: tuple[int, int] | None = None,
) -> str:
    """Ruta del MP4. Con límites ajustados (D-097) el nombre los incluye y no pisa el archivo de otros límites."""
    base = f"{DIRECTORIO_RAIZ}/{proyecto_id}/{video_id}/{generacion_id}/{candidato_id}-{formato}"
    if limites_ajustados is None:
        return f"{base}.mp4"
    return f"{base}-{limites_ajustados[0]}-{limites_ajustados[1]}.mp4"


def ruta_de_exportacion(conexion: sqlite3.Connection, fila: dict[str, Any]) -> str:
    """Ruta del MP4 de una exportación. Usa el nombre sin límites si son los originales del candidato."""
    original = candidatos.detalle_candidato(conexion, int(fila["candidato_id"]))
    ajustados = None
    if (int(fila["inicio_ms"]), int(fila["fin_ms"])) != (original["inicio_ms"], original["fin_ms"]):
        ajustados = (int(fila["inicio_ms"]), int(fila["fin_ms"]))
    proyecto_id = fila.get("proyecto_id")
    if proyecto_id is None:
        proyecto_id = videos.obtener(conexion, int(fila["video_id"])).proyecto_id
    return ruta_relativa(
        int(proyecto_id), int(fila["video_id"]), int(fila["generacion_id"]), int(fila["candidato_id"]),
        str(fila["formato"]), ajustados,
    )


def _respuesta(conexion: sqlite3.Connection, fila: sqlite3.Row, existente: bool | None = None) -> dict[str, Any]:
    proyecto_id = videos.obtener(conexion, int(fila["video_id"])).proyecto_id
    completada = fila["estado"] == "completado"
    datos: dict[str, Any] = {
        "id": fila["id"],
        "candidato_id": fila["candidato_id"],
        "generacion_id": fila["generacion_id"],
        "video_id": fila["video_id"],
        "proyecto_id": proyecto_id,
        "trabajo_id": fila["trabajo_id"],
        "formato": fila["formato"],
        "inicio_ms": fila["inicio_ms"],
        "fin_ms": fila["fin_ms"],
        "estado": fila["estado"],
        "progreso": fila["progreso"],
        "error": fila["error"],
        "archivo_disponible": completada,
        "archivo_bytes": fila["archivo_bytes"] if completada else None,
        "archivo_sha256": fila["archivo_sha256"] if completada else None,
        "ancho": fila["ancho"],
        "alto": fila["alto"],
        "fps": fila["fps"],
        "duracion_ms": fila["duracion_ms"],
        "creado": fila["creado"],
        "actualizado": fila["actualizado"],
    }
    if existente is not None:
        datos["existente"] = existente
    return datos


def _crear_uno(conexion: sqlite3.Connection, datos: dict[str, Any], formato: str) -> dict[str, Any]:
    activa = repository.activa_para(conexion, datos["candidato_id"], formato, datos["inicio_ms"], datos["fin_ms"])
    if activa is not None:
        return _respuesta(conexion, activa, existente=True)

    ahora = trabajos.ahora_iso()
    duracion_ms = datos["fin_ms"] - datos["inicio_ms"]
    try:
        trabajo_id = trabajos.crear(
            conexion,
            TIPO_TRABAJO,
            {"candidato_id": datos["candidato_id"], "formato": formato},
            [(TIPO_SEGMENTO, 0, 0, duracion_ms)],
            al_insertar=lambda c, tid: repository.insertar(
                c,
                {
                    "candidato_id": datos["candidato_id"],
                    "generacion_id": datos["generacion_id"],
                    "video_id": datos["video_id"],
                    "trabajo_id": tid,
                    "formato": formato,
                    "inicio_ms": datos["inicio_ms"],
                    "fin_ms": datos["fin_ms"],
                    "estado": "en_cola",
                    "creado": ahora,
                    "actualizado": ahora,
                },
            ),
        )
    except sqlite3.IntegrityError:
        # Otra petición creó la misma exportación entre la consulta y la inserción.
        activa = repository.activa_para(
            conexion, datos["candidato_id"], formato, datos["inicio_ms"], datos["fin_ms"]
        )
        if activa is None:
            raise
        return _respuesta(conexion, activa, existente=True)

    fila = repository.obtener_por_trabajo(conexion, trabajo_id)
    return _respuesta(conexion, fila, existente=False)


def _con_limites_vigentes(conexion: sqlite3.Connection, datos: dict[str, Any]) -> dict[str, Any]:
    """Sustituye los límites originales por los vigentes (D-095). El candidato no cambia."""
    limites = ajustes.limites_vigentes(conexion, datos["candidato_id"])
    return {**datos, "inicio_ms": limites["inicio_ms"], "fin_ms": limites["fin_ms"]}


def solicitar(conexion: sqlite3.Connection, candidato_ids: list[int], formato: str) -> list[dict[str, Any]]:
    """Pide la exportación de uno o varios candidatos aceptados. Devuelve una entrada por candidato, en orden."""
    if formato not in FORMATOS:
        raise SolicitudInvalida("Formato de exportación no admitido.")
    ids = list(dict.fromkeys(candidato_ids))
    if not ids or len(ids) > MAXIMO_LOTE:
        raise SolicitudInvalida(f"Indique entre 1 y {MAXIMO_LOTE} candidatos.")

    # Todo se valida antes de crear nada: un candidato no aceptado cancela el lote entero.
    validados = [_con_limites_vigentes(conexion, candidatos.candidato_para_exportacion(conexion, cid)) for cid in ids]
    return [_crear_uno(conexion, datos, formato) for datos in validados]


def obtener(conexion: sqlite3.Connection, exportacion_id: int) -> dict[str, Any]:
    fila = repository.obtener(conexion, exportacion_id)
    if fila is None:
        raise NoEncontrado("La exportación no existe.")
    return _respuesta(conexion, fila)


def listar_de_video(conexion: sqlite3.Connection, video_id: int) -> list[dict[str, Any]]:
    if not videos.existe(conexion, video_id):
        raise NoEncontrado("El video no existe.")
    return [_respuesta(conexion, fila) for fila in repository.listar_de_video(conexion, video_id)]


def archivo(conexion: sqlite3.Connection, raiz: RaizDatos, exportacion_id: int) -> tuple[Path, str]:
    """Ruta del MP4 y nombre de descarga. Solo si la exportación está completada y el archivo existe."""
    fila = repository.obtener(conexion, exportacion_id)
    if fila is None:
        raise NoEncontrado("La exportación no existe.")
    if fila["estado"] != "completado" or fila["archivo_relativo"] is None:
        raise Conflicto("La exportación todavía no tiene archivo disponible.")
    ruta = raiz.resolver(fila["archivo_relativo"])
    if not ruta.is_file():
        raise NoEncontrado("El archivo de la exportación ya no está en disco.")
    nombre = f"clip-video{fila['video_id']}-candidato{fila['candidato_id']}-{fila['formato']}.mp4"
    return ruta, nombre


def preparar_eliminacion(conexion: sqlite3.Connection, video_id: int) -> list[str]:
    """Paso de eliminación de un video. Lanza Conflicto si hay una exportación en curso. Devuelve sus archivos."""
    if repository.hay_trabajo_activo_de_video(conexion, video_id):
        raise Conflicto("Hay una exportación en curso para este video. Espere a que termine.")
    return repository.archivos_de_video(conexion, video_id)


def borrar_archivos(raiz: RaizDatos, relativos: list[str]) -> None:
    """Borra los MP4 de un video eliminado. Un fallo se registra; el archivo queda huérfano."""
    for relativo in relativos:
        try:
            raiz.resolver(relativo).unlink(missing_ok=True)
        except OSError:
            log.warning("No se pudo borrar un clip exportado de un video eliminado: %s", relativo)
