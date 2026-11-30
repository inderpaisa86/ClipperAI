"""API de transcripción local (D-084). Todo bajo /api/v1 y con token de sesión."""

import sqlite3

from fastapi import APIRouter, Depends, Path, Query, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from app.core.rutas import RaizDatos
from app.db.conexion import obtener_conexion
from app.modules.transcripcion import service

router = APIRouter(tags=["transcripcion"])


class SolicitudTranscripcion(BaseModel):
    """Sin intervalo se transcribe el video completo."""

    inicio_ms: int | None = Field(default=None, ge=0)
    fin_ms: int | None = Field(default=None, ge=1)


@router.get("/transcripcion/modelo")
def estado_modelo(request: Request):
    return service.estado_modelo(request.app.state.configuracion)


@router.post("/videos/{video_id}/transcripciones", status_code=202)
def solicitar_transcripcion(
    request: Request,
    cuerpo: SolicitudTranscripcion,
    video_id: int = Path(gt=0),
    conexion: sqlite3.Connection = Depends(obtener_conexion),
):
    return service.solicitar(conexion, request.app.state.configuracion, video_id, cuerpo.inicio_ms, cuerpo.fin_ms)


@router.get("/videos/{video_id}/transcripciones")
def listar_transcripciones(
    video_id: int = Path(gt=0),
    conexion: sqlite3.Connection = Depends(obtener_conexion),
):
    return service.listar_de_video(conexion, video_id)


@router.get("/transcripciones/{transcripcion_id}")
def obtener_transcripcion(
    transcripcion_id: int = Path(gt=0),
    conexion: sqlite3.Connection = Depends(obtener_conexion),
):
    return service.obtener(conexion, transcripcion_id)


@router.get("/transcripciones/{transcripcion_id}/segmentos")
def segmentos_transcripcion(
    transcripcion_id: int = Path(gt=0),
    inicio_ms: int | None = Query(default=None, ge=0),
    fin_ms: int | None = Query(default=None, ge=1),
    conexion: sqlite3.Connection = Depends(obtener_conexion),
):
    return service.segmentos(conexion, transcripcion_id, inicio_ms, fin_ms)


@router.get("/transcripciones/{transcripcion_id}/srt")
def descargar_srt(
    request: Request,
    transcripcion_id: int = Path(gt=0),
    conexion: sqlite3.Connection = Depends(obtener_conexion),
):
    ruta, nombre = service.archivo_srt(conexion, RaizDatos(request.app.state.configuracion.data_dir), transcripcion_id)
    return FileResponse(ruta, media_type="application/x-subrip", filename=nombre)
