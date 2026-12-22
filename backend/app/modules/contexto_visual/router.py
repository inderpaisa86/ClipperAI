"""API del contexto visual (D-103). Todo bajo /api/v1 y con token de sesión."""

import sqlite3

from fastapi import APIRouter, Depends, Path, Query

from app.db.conexion import obtener_conexion
from app.modules.contexto_visual import service

router = APIRouter(tags=["contexto_visual"])


@router.post("/videos/{video_id}/contexto-visual", status_code=202)
def solicitar_analisis(
    video_id: int = Path(gt=0),
    conexion: sqlite3.Connection = Depends(obtener_conexion),
):
    return service.solicitar(conexion, video_id)


@router.get("/videos/{video_id}/contexto-visual")
def contexto_de_video(
    video_id: int = Path(gt=0),
    inicio_ms: int | None = Query(default=None, ge=0),
    fin_ms: int | None = Query(default=None, ge=1),
    conexion: sqlite3.Connection = Depends(obtener_conexion),
):
    return service.de_video(conexion, video_id, inicio_ms, fin_ms)


@router.get("/candidatos/{candidato_id}/contexto-visual")
def contexto_de_candidato(
    candidato_id: int = Path(gt=0),
    conexion: sqlite3.Connection = Depends(obtener_conexion),
):
    return service.de_candidato(conexion, candidato_id)
