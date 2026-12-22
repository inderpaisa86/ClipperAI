"""Consultas de lectura de la biblioteca de clips (D-102). Agrupan por video o por lista de candidatos: nunca una por candidato."""

import sqlite3
from typing import Any

from app.modules.candidates.repository import COLUMNAS_CANDIDATO


def _marcadores(ids: list[int]) -> str:
    return ", ".join("?" for _ in ids)


def propuestos_de_video(conexion: sqlite3.Connection, video_id: int) -> list[sqlite3.Row]:
    """Candidatos propuestos de todas las generaciones del video, con el perfil y la fecha de su generación."""
    columnas = ", ".join(f"c.{c.strip()}" for c in COLUMNAS_CANDIDATO.split(","))
    return conexion.execute(
        f"SELECT {columnas}, g.perfil_id, g.perfil_version, g.creado AS generacion_creada "
        "FROM candidatos AS c JOIN generaciones AS g ON g.id = c.generacion_id "
        "WHERE c.video_id = ? AND c.origen = 'propuesto' ORDER BY c.id",
        (video_id,),
    ).fetchall()


def ultimas_fechas(conexion: sqlite3.Connection, tabla: str, columna_fecha: str, ids: list[int]) -> dict[int, str]:
    """Fecha más reciente por candidato en una tabla de historial. `tabla` y `columna_fecha` son constantes del código."""
    if not ids:
        return {}
    filas = conexion.execute(
        f"SELECT candidato_id, MAX({columna_fecha}) FROM {tabla} WHERE candidato_id IN ({_marcadores(ids)}) "
        "GROUP BY candidato_id",
        ids,
    ).fetchall()
    return {int(f[0]): f[1] for f in filas}


def contenidos_vigentes(conexion: sqlite3.Connection, ids: list[int]) -> dict[int, dict[str, Any]]:
    """Versión vigente (número mayor) de `contenidos_clip` de cada candidato, en una sola consulta."""
    if not ids:
        return {}
    filas = conexion.execute(
        "SELECT candidato_id, numero, origen, fuente, estado, titulo, metadatos_json, creado FROM contenidos_clip AS c "
        f"WHERE candidato_id IN ({_marcadores(ids)}) "
        "AND numero = (SELECT MAX(numero) FROM contenidos_clip WHERE candidato_id = c.candidato_id)",
        ids,
    ).fetchall()
    return {int(f["candidato_id"]): dict(f) for f in filas}
