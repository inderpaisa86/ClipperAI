"""API de contenido de texto para candidatos aceptados (D-079). Todo bajo /api/v1 y con token de sesión."""

import sqlite3
from typing import Literal

from fastapi import APIRouter, Depends, Path
from fastapi.responses import Response
from pydantic import BaseModel, Field

from app.db.conexion import obtener_conexion
from app.modules.contenido import service

router = APIRouter(tags=["contenido"])


class TextoPlataforma(BaseModel):
    titulo: str | None = Field(default=None, max_length=service.LIMITE_TITULO)
    texto: str | None = Field(default=None, max_length=service.LIMITE_DESCRIPCION)
    hashtags: list[str] = Field(default_factory=list, max_length=service.MAXIMO_HASHTAGS)


class EdicionContenido(BaseModel):
    titulo: str = Field(max_length=service.LIMITE_TITULO)
    descripcion: str | None = Field(default=None, max_length=service.LIMITE_DESCRIPCION)
    copy_social: str | None = Field(default=None, max_length=service.LIMITE_COPY)
    hashtags: list[str] = Field(default_factory=list, max_length=service.MAXIMO_HASHTAGS)
    plataformas: dict[Literal["tiktok", "youtube_shorts", "instagram_reels"], TextoPlataforma] | None = None


@router.get("/candidatos/{candidato_id}/contenido")
def historial_contenido(
    candidato_id: int = Path(gt=0),
    conexion: sqlite3.Connection = Depends(obtener_conexion),
):
    return service.historial(conexion, candidato_id)


@router.post("/candidatos/{candidato_id}/contenido/generaciones", status_code=201)
def generar_contenido(
    candidato_id: int = Path(gt=0),
    conexion: sqlite3.Connection = Depends(obtener_conexion),
):
    return service.generar(conexion, candidato_id)


@router.post("/candidatos/{candidato_id}/contenido/versiones/{numero}/restaurar", status_code=201)
def restaurar_contenido(
    candidato_id: int = Path(gt=0),
    numero: int = Path(gt=0),
    conexion: sqlite3.Connection = Depends(obtener_conexion),
):
    return service.restaurar(conexion, candidato_id, numero)


@router.get("/candidatos/{candidato_id}/subtitulos")
def estado_subtitulos(
    candidato_id: int = Path(gt=0),
    conexion: sqlite3.Connection = Depends(obtener_conexion),
):
    return service.estado_subtitulos(conexion, candidato_id)


@router.get("/candidatos/{candidato_id}/subtitulos/archivo")
def descargar_subtitulos(
    candidato_id: int = Path(gt=0),
    conexion: sqlite3.Connection = Depends(obtener_conexion),
):
    texto, nombre = service.subtitulos_srt(conexion, candidato_id)
    return Response(
        content=texto.encode("utf-8"),
        media_type="application/x-subrip",
        headers={"Content-Disposition": f'attachment; filename="{nombre}"'},
    )


@router.post("/candidatos/{candidato_id}/contenido/ediciones", status_code=201)
def editar_contenido(
    cuerpo: EdicionContenido,
    candidato_id: int = Path(gt=0),
    conexion: sqlite3.Connection = Depends(obtener_conexion),
):
    edicion = service.EdicionTexto(
        titulo=cuerpo.titulo,
        descripcion=cuerpo.descripcion,
        copy_social=cuerpo.copy_social,
        hashtags=cuerpo.hashtags,
        plataformas=(
            {nombre: texto.model_dump() for nombre, texto in cuerpo.plataformas.items()}
            if cuerpo.plataformas is not None
            else None
        ),
    )
    return service.editar(conexion, candidato_id, edicion)
