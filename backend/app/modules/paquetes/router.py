"""API de paquetes de publicación (D-082). Todo bajo /api/v1 y con token de sesión."""

import sqlite3

from fastapi import APIRouter, Depends, Path, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel

from app.core.rutas import RaizDatos
from app.db.conexion import obtener_conexion
from app.modules.paquetes import service

router = APIRouter(tags=["paquetes"])


class SolicitudPaquete(BaseModel):
    """`candidato_ids` ausente o nulo incluye todos los clips exportados del video."""

    candidato_ids: list[int] | None = None


def _raiz(request: Request) -> RaizDatos:
    return RaizDatos(request.app.state.configuracion.data_dir)


@router.get("/candidatos/{candidato_id}/preparacion")
def preparacion_candidato(
    request: Request,
    candidato_id: int = Path(gt=0),
    conexion: sqlite3.Connection = Depends(obtener_conexion),
):
    return service.preparacion(conexion, _raiz(request), candidato_id)


@router.post("/videos/{video_id}/paquetes/previa")
def previa_paquete(
    request: Request,
    cuerpo: SolicitudPaquete,
    video_id: int = Path(gt=0),
    conexion: sqlite3.Connection = Depends(obtener_conexion),
):
    return service.previa(conexion, _raiz(request), video_id, cuerpo.candidato_ids)


@router.post("/videos/{video_id}/paquetes", status_code=202)
def crear_paquete(
    request: Request,
    cuerpo: SolicitudPaquete,
    video_id: int = Path(gt=0),
    conexion: sqlite3.Connection = Depends(obtener_conexion),
):
    return service.solicitar(conexion, _raiz(request), video_id, cuerpo.candidato_ids)


@router.get("/videos/{video_id}/paquetes")
def listar_paquetes(
    video_id: int = Path(gt=0),
    conexion: sqlite3.Connection = Depends(obtener_conexion),
):
    return service.listar_de_video(conexion, video_id)


@router.get("/paquetes/{paquete_id}")
def obtener_paquete(
    paquete_id: int = Path(gt=0),
    conexion: sqlite3.Connection = Depends(obtener_conexion),
):
    return service.obtener(conexion, paquete_id)


@router.get("/paquetes/{paquete_id}/archivo")
def descargar_paquete(
    request: Request,
    paquete_id: int = Path(gt=0),
    conexion: sqlite3.Connection = Depends(obtener_conexion),
):
    ruta, nombre = service.archivo(conexion, _raiz(request), paquete_id)
    return FileResponse(ruta, media_type="application/zip", filename=nombre)
