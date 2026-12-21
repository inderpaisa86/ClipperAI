"""Acceso a la tabla `ajustes_clip`. Ninguna función de este archivo hace commit."""

import sqlite3
from typing import Any

COLUMNAS = "id, candidato_id, numero, origen, inicio_ms, fin_ms, detalle, creado"


def siguiente_numero(conexion: sqlite3.Connection, candidato_id: int) -> int:
    fila = conexion.execute(
        "SELECT COALESCE(MAX(numero), 0) + 1 FROM ajustes_clip WHERE candidato_id = ?", (candidato_id,)
    ).fetchone()
    return int(fila[0])


def insertar(conexion: sqlite3.Connection, datos: dict[str, Any]) -> int:
    columnas = list(datos)
    marcadores = ", ".join("?" for _ in columnas)
    cursor = conexion.execute(
        f"INSERT INTO ajustes_clip ({', '.join(columnas)}) VALUES ({marcadores})",
        [datos[c] for c in columnas],
    )
    return int(cursor.lastrowid)


def listar(conexion: sqlite3.Connection, candidato_id: int) -> list[sqlite3.Row]:
    """Todos los ajustes de un candidato, del más reciente al más antiguo."""
    return conexion.execute(
        f"SELECT {COLUMNAS} FROM ajustes_clip WHERE candidato_id = ? ORDER BY numero DESC", (candidato_id,)
    ).fetchall()


def vigente(conexion: sqlite3.Connection, candidato_id: int) -> sqlite3.Row | None:
    return conexion.execute(
        f"SELECT {COLUMNAS} FROM ajustes_clip WHERE candidato_id = ? ORDER BY numero DESC LIMIT 1",
        (candidato_id,),
    ).fetchone()


def vigentes_de(conexion: sqlite3.Connection, candidato_ids: list[int]) -> dict[int, sqlite3.Row]:
    """Ajuste vigente de cada candidato que tenga alguno, en una sola consulta."""
    if not candidato_ids:
        return {}
    marcadores = ", ".join("?" for _ in candidato_ids)
    filas = conexion.execute(
        f"SELECT {COLUMNAS} FROM ajustes_clip AS a WHERE candidato_id IN ({marcadores}) "
        "AND numero = (SELECT MAX(numero) FROM ajustes_clip WHERE candidato_id = a.candidato_id)",
        candidato_ids,
    ).fetchall()
    return {int(fila["candidato_id"]): fila for fila in filas}
