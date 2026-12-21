"""API de perfiles, generaciones y candidatos. Todo bajo /api/v1 y con token de sesión (sección 7 de arquitectura)."""

import sqlite3
from typing import Literal

from fastapi import APIRouter, Depends, Path, Request
from pydantic import BaseModel, Field

from app.core.rutas import RaizDatos
from app.db.conexion import obtener_conexion
from app.modules.ajustes import service as ajustes
from app.modules.candidates import repository as repositorio_candidatos
from app.modules.candidates import revision, service
from app.modules.contenido import service as contenido
from app.perfiles.modelo import PATRON_ID, Perfil, hash_configuracion

router = APIRouter(tags=["candidatos"])


class CrearGeneracion(BaseModel):
    perfil_id: str = Field(pattern=PATRON_ID)


class CrearRevision(BaseModel):
    """Decisión humana sobre un candidato. `estado_esperado` es el estado que la persona tenía a la vista."""

    decision: Literal["pendiente", "aceptado", "descartado"]
    estado_esperado: Literal["pendiente", "aceptado", "descartado"]
    comentario: str | None = Field(default=None, max_length=revision.LONGITUD_MAXIMA_COMENTARIO)


class TrabajoGeneracion(BaseModel):
    trabajo_id: int
    perfil_id: str


def _raiz(request: Request) -> RaizDatos:
    return RaizDatos(request.app.state.configuracion.data_dir)


@router.get("/perfiles")
def listar_perfiles(request: Request) -> list[dict]:
    perfiles: dict[str, Perfil] = request.app.state.perfiles
    return [
        {
            "id": p.id,
            "nombre": p.nombre,
            "descripcion": p.descripcion,
            "version": p.version,
            "config_hash": hash_configuracion(p),
            "familias_activas": p.familias_activas(),
            "duracion_clip": p.duracion_clip.model_dump(),
            "maximo_candidatos": p.maximo_candidatos,
        }
        for p in perfiles.values()
    ]


@router.post("/videos/{video_id}/generaciones", status_code=202, response_model=TrabajoGeneracion)
def crear_generacion(
    request: Request,
    cuerpo: CrearGeneracion,
    video_id: int = Path(gt=0),
    conexion: sqlite3.Connection = Depends(obtener_conexion),
):
    trabajo_id = service.crear(conexion, video_id, cuerpo.perfil_id, request.app.state.perfiles)
    return TrabajoGeneracion(trabajo_id=trabajo_id, perfil_id=cuerpo.perfil_id)


@router.get("/videos/{video_id}/generaciones")
def listar_generaciones(
    video_id: int = Path(gt=0),
    conexion: sqlite3.Connection = Depends(obtener_conexion),
):
    return service.listar(conexion, video_id)


@router.get("/generaciones/{generacion_id}")
def obtener_generacion(
    request: Request,
    generacion_id: int = Path(gt=0),
    conexion: sqlite3.Connection = Depends(obtener_conexion),
):
    return service.detalle(conexion, _raiz(request), generacion_id)


@router.get("/generaciones/{generacion_id}/candidatos")
def listar_candidatos(
    generacion_id: int = Path(gt=0),
    origen: Literal["propuesto", "rechazado"] | None = None,
    conexion: sqlite3.Connection = Depends(obtener_conexion),
):
    lista = service.candidatos(conexion, generacion_id, origen)
    generacion = repositorio_candidatos.obtener_generacion(conexion, generacion_id)
    ajustes.anotar(conexion, lista)
    return contenido.estado_de_candidatos(conexion, generacion["video_id"], lista)


@router.post("/candidatos/{candidato_id}/revisiones", status_code=201)
def revisar_candidato(
    cuerpo: CrearRevision,
    candidato_id: int = Path(gt=0),
    conexion: sqlite3.Connection = Depends(obtener_conexion),
):
    return revision.revisar(conexion, candidato_id, cuerpo.decision, cuerpo.estado_esperado, cuerpo.comentario)


@router.get("/candidatos/{candidato_id}/revisiones")
def historial_de_revisiones(
    candidato_id: int = Path(gt=0),
    conexion: sqlite3.Connection = Depends(obtener_conexion),
):
    return revision.historial(conexion, candidato_id)
