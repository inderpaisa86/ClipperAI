"""API de exportación de candidatos (D-078). Todo bajo /api/v1 y con token de sesión."""

import sqlite3
from typing import Literal

from fastapi import APIRouter, Depends, Path, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from app.core.rutas import RaizDatos
from app.db.conexion import obtener_conexion
from app.modules.exportacion import service

router = APIRouter(tags=["exportacion"])

FormatoExportacion = Literal["original", "vertical_9_16"]


class SolicitudExportacion(BaseModel):
    formato: FormatoExportacion


class SolicitudLote(BaseModel):
    candidato_ids: list[int] = Field(min_length=1, max_length=service.MAXIMO_LOTE)
    formato: FormatoExportacion


def _raiz(request: Request) -> RaizDatos:
    return RaizDatos(request.app.state.configuracion.data_dir)


@router.post("/candidatos/{candidato_id}/exportaciones", status_code=202)
def exportar_candidato(
    cuerpo: SolicitudExportacion,
    candidato_id: int = Path(gt=0),
    conexion: sqlite3.Connection = Depends(obtener_conexion),
):
    """Encola la exportación de un candidato aceptado. Si ya hay una activa o completada, la devuelve."""
    return service.solicitar(conexion, [candidato_id], cuerpo.formato)[0]


@router.post("/exportaciones/lote", status_code=202)
def exportar_lote(
    cuerpo: SolicitudLote,
    conexion: sqlite3.Connection = Depends(obtener_conexion),
):
    """Encola varias exportaciones. Si un candidato no está aceptado, no se crea ninguna."""
    return service.solicitar(conexion, cuerpo.candidato_ids, cuerpo.formato)


@router.get("/videos/{video_id}/exportaciones")
def listar_exportaciones(
    video_id: int = Path(gt=0),
    conexion: sqlite3.Connection = Depends(obtener_conexion),
):
    return service.listar_de_video(conexion, video_id)


@router.get("/exportaciones/{exportacion_id}")
def obtener_exportacion(
    exportacion_id: int = Path(gt=0),
    conexion: sqlite3.Connection = Depends(obtener_conexion),
):
    return service.obtener(conexion, exportacion_id)


@router.get("/exportaciones/{exportacion_id}/archivo")
def descargar_exportacion(
    request: Request,
    exportacion_id: int = Path(gt=0),
    conexion: sqlite3.Connection = Depends(obtener_conexion),
):
    ruta, nombre = service.archivo(conexion, _raiz(request), exportacion_id)
    return FileResponse(ruta, media_type="video/mp4", filename=nombre)
