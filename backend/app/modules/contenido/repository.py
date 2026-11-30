"""Acceso a la tabla `contenidos_clip`. Ninguna función de este archivo hace commit."""

import sqlite3
from typing import Any

COLUMNAS = (
    "id, candidato_id, numero, origen, fuente, generador_id, generador_version, perfil_id, perfil_version, "
    "idioma, estado, titulo, descripcion, copy_social, hashtags_json, metadatos_json, entradas_digest, creado"
)


def siguiente_numero(conexion: sqlite3.Connection, candidato_id: int) -> int:
    fila = conexion.execute(
        "SELECT COALESCE(MAX(numero), 0) + 1 FROM contenidos_clip WHERE candidato_id = ?", (candidato_id,)
    ).fetchone()
    return int(fila[0])


def insertar(conexion: sqlite3.Connection, datos: dict[str, Any]) -> int:
    columnas = list(datos)
    marcadores = ", ".join("?" for _ in columnas)
    cursor = conexion.execute(
        f"INSERT INTO contenidos_clip ({', '.join(columnas)}) VALUES ({marcadores})",
        [datos[c] for c in columnas],
    )
    return int(cursor.lastrowid)


def listar(conexion: sqlite3.Connection, candidato_id: int) -> list[sqlite3.Row]:
    """Todas las versiones de un candidato, de la más reciente a la más antigua."""
    return conexion.execute(
        f"SELECT {COLUMNAS} FROM contenidos_clip WHERE candidato_id = ? ORDER BY numero DESC",
        (candidato_id,),
    ).fetchall()


def obtener(conexion: sqlite3.Connection, contenido_id: int) -> sqlite3.Row | None:
    return conexion.execute(f"SELECT {COLUMNAS} FROM contenidos_clip WHERE id = ?", (contenido_id,)).fetchone()
