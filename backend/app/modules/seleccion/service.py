"""Selección recomendada de un proyecto (D-104). Solo lectura.

Reutiliza los clips que calcula la biblioteca (cada uno ya trae su evaluación) y aplica la selección diversa. No
decodifica el video, no ejecuta Whisper ni el análisis visual y no recalcula el scoring. No guarda nada: se recalcula
cada vez con los datos vigentes, así que refleja enseguida una revisión, un ajuste o un análisis nuevo.
"""

import sqlite3
import time
from typing import Any

from app.core.errores import SolicitudInvalida
from app.core.rutas import RaizDatos
from app.modules.biblioteca import service as biblioteca
from app.modules.projects import service as proyectos
from app.modules.seleccion import criterios
from app.modules.seleccion.diversidad import Configuracion, seleccionar
from app.modules.videos import repository as repositorio_videos


def seleccion(
    conexion: sqlite3.Connection,
    raiz: RaizDatos,
    proyecto_id: int,
    video_id: int | None,
    config: Configuracion,
) -> dict[str, Any]:
    inicio = time.perf_counter()
    proyecto = proyectos.obtener(conexion, proyecto_id)
    videos = [v for v in repositorio_videos.listar_por_proyecto(conexion, proyecto_id) if video_id is None or int(v["id"]) == video_id]
    if video_id is not None and not videos:
        raise SolicitudInvalida("El video no pertenece a este proyecto.")
    clips = [clip for video in videos for clip in biblioteca._clips_de_video(conexion, raiz, video)]
    resultado = seleccionar(clips, config)
    por_id = {c["id"]: c for c in clips}
    for elegido in resultado["seleccion"]:
        elegido["clip"] = por_id[elegido["id"]]
    resultado["para_revisar"] = [por_id[i] for i in resultado["para_revisar"]]
    return {
        "proyecto": {"id": proyecto.id, "nombre": proyecto.nombre},
        "version_selector": criterios.VERSION,
        "candidatos_evaluados": len(clips),
        "por_categoria": {c: sum(1 for x in clips if x["recomendacion"]["categoria"] == c) for c in criterios.CATEGORIAS},
        "milisegundos": round((time.perf_counter() - inicio) * 1000),
        **resultado,
    }
