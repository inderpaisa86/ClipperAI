"""API de ajustes de límites y sugerencias de recorte (D-095, D-096). Todo bajo /api/v1 y con token de sesión."""

import sqlite3
from typing import Literal

from fastapi import APIRouter, Depends, Path
from pydantic import BaseModel, Field

from app.db.conexion import obtener_conexion
from app.modules.ajustes import service, sugerencias

router = APIRouter(tags=["ajustes"])


class CrearAjuste(BaseModel):
    """Límites nuevos. `numero_esperado` es el número de ajuste que la persona veía (0 si no había ninguno)."""

    inicio_ms: int = Field(ge=0)
    fin_ms: int = Field(gt=0)
    origen: Literal["manual", "sugerencia"] = "manual"
    detalle: str | None = Field(default=None, max_length=service.LONGITUD_MAXIMA_DETALLE)
    numero_esperado: int | None = Field(default=None, ge=0)


class RestaurarAjuste(BaseModel):
    numero_esperado: int | None = Field(default=None, ge=0)


@router.get("/candidatos/{candidato_id}/ajuste")
def obtener_ajuste(
    candidato_id: int = Path(gt=0),
    conexion: sqlite3.Connection = Depends(obtener_conexion),
):
    return service.obtener(conexion, candidato_id)


@router.post("/candidatos/{candidato_id}/ajustes", status_code=201)
def guardar_ajuste(
    cuerpo: CrearAjuste,
    candidato_id: int = Path(gt=0),
    conexion: sqlite3.Connection = Depends(obtener_conexion),
):
    return service.guardar(
        conexion, candidato_id, cuerpo.inicio_ms, cuerpo.fin_ms, cuerpo.origen, cuerpo.detalle, cuerpo.numero_esperado
    )


@router.post("/candidatos/{candidato_id}/ajustes/restaurar", status_code=201)
def restaurar_ajuste(
    cuerpo: RestaurarAjuste | None = None,
    candidato_id: int = Path(gt=0),
    conexion: sqlite3.Connection = Depends(obtener_conexion),
):
    return service.restaurar(conexion, candidato_id, cuerpo.numero_esperado if cuerpo else None)


@router.get("/candidatos/{candidato_id}/sugerencias-recorte")
def sugerencias_de_recorte(
    candidato_id: int = Path(gt=0),
    conexion: sqlite3.Connection = Depends(obtener_conexion),
):
    return sugerencias.sugerir(conexion, candidato_id)
