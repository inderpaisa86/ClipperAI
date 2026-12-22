"""API de la biblioteca de clips (D-102). Solo lectura, bajo /api/v1 y con token de sesión."""

import sqlite3
from typing import Literal

from fastapi import APIRouter, Depends, Path, Query, Request

from app.core.rutas import RaizDatos
from app.db.conexion import obtener_conexion
from app.modules.biblioteca import service

router = APIRouter(tags=["biblioteca"])


@router.get("/proyectos/{proyecto_id}/biblioteca")
def biblioteca(
    request: Request,
    proyecto_id: int = Path(gt=0),
    revision: Literal["pendiente", "aceptado", "descartado"] | None = None,
    video_id: int | None = Query(default=None, gt=0),
    perfil: str | None = Query(default=None, pattern=r"^[a-z][a-z0-9_]{0,31}$"),
    buscar: str | None = Query(default=None, pattern=r"^[0-9]{1,10}$"),
    editado: bool = False,
    exportado: bool = False,
    contenido: bool = False,
    subtitulos: bool = False,
    paquete: bool = False,
    recomendacion: Literal[
        "muy_prometedor", "prometedor", "requiere_revision", "poco_prometedor", "informacion_insuficiente"
    ] | None = None,
    orden: Literal["id", "duracion", "puntuacion", "modificado", "estado", "recomendacion"] = "id",
    direccion: Literal["asc", "desc"] = "asc",
    pagina: int = Query(default=1, ge=1),
    tamano: int = Query(default=service.TAMANO_POR_DEFECTO, ge=1, le=service.TAMANO_MAXIMO),
    conexion: sqlite3.Connection = Depends(obtener_conexion),
):
    filtros = service.Filtros(
        revision=revision,
        video_id=video_id,
        perfil=perfil,
        buscar=buscar,
        editado=editado,
        exportado=exportado,
        contenido=contenido,
        subtitulos=subtitulos,
        paquete=paquete,
        recomendacion=recomendacion,
    )
    return service.biblioteca(
        conexion,
        RaizDatos(request.app.state.configuracion.data_dir),
        proyecto_id,
        filtros,
        orden,
        direccion == "desc",
        pagina,
        tamano,
    )
