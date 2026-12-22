"""API de la selección recomendada (D-104). Solo lectura, bajo /api/v1 y con token de sesión."""

import sqlite3

from fastapi import APIRouter, Depends, Path, Query, Request

from app.core.rutas import RaizDatos
from app.db.conexion import obtener_conexion
from app.modules.seleccion import service
from app.modules.seleccion.diversidad import Configuracion

router = APIRouter(tags=["seleccion"])


@router.get("/proyectos/{proyecto_id}/seleccion")
def seleccion_recomendada(
    request: Request,
    proyecto_id: int = Path(gt=0),
    video_id: int | None = Query(default=None, gt=0),
    maximo: int = Query(default=10, ge=1, le=50),
    separacion_s: int = Query(default=20, ge=0, le=600),
    por_tramo: int = Query(default=3, ge=1, le=50),
    conexion: sqlite3.Connection = Depends(obtener_conexion),
):
    config = Configuracion(maximo=maximo, separacion_ms=separacion_s * 1000, maximo_por_tramo=por_tramo)
    return service.seleccion(conexion, RaizDatos(request.app.state.configuracion.data_dir), proyecto_id, video_id, config)
