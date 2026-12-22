"""API del flujo de producción (D-105). Todo bajo /api/v1 y con token de sesión."""

import sqlite3

from fastapi import APIRouter, Depends, Path, Query, Request
from pydantic import BaseModel, Field

from app.core.rutas import RaizDatos
from app.db.conexion import obtener_conexion
from app.modules.produccion import service
from app.perfiles.modelo import PATRON_ID

router = APIRouter(tags=["produccion"])


class SolicitudProcesamiento(BaseModel):
    perfil_id: str = Field(pattern=PATRON_ID)
    contexto_visual: bool = True
    transcripcion: bool = True


@router.get("/proyectos/{proyecto_id}/produccion")
def estado_produccion(
    request: Request,
    proyecto_id: int = Path(gt=0),
    video_id: int | None = Query(default=None, gt=0),
    conexion: sqlite3.Connection = Depends(obtener_conexion),
):
    raiz = RaizDatos(request.app.state.configuracion.data_dir)
    return service.produccion(conexion, raiz, proyecto_id, video_id)


@router.post("/videos/{video_id}/produccion", status_code=202)
def procesar_video(
    request: Request,
    cuerpo: SolicitudProcesamiento,
    video_id: int = Path(gt=0),
    conexion: sqlite3.Connection = Depends(obtener_conexion),
):
    """Encola lo que falta del video: análisis, candidatos, contexto visual y transcripción. No repite nada."""
    estado = request.app.state
    return service.procesar(
        conexion,
        estado.configuracion,
        estado.lanzadores,
        estado.configuraciones,
        estado.perfiles,
        video_id,
        cuerpo.perfil_id,
        cuerpo.contexto_visual,
        cuerpo.transcripcion,
    )
