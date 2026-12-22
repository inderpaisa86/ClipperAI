"""Acceso a `contextos_visuales` (D-103). Ninguna función de este archivo hace commit."""

import sqlite3
from typing import Any

# Sin `muestras_json`: es la columna grande y solo se lee para reclasificar.
COLUMNAS = (
    "id, video_id, trabajo_id, version_muestreo, version_clasificador, parametros_json, estado, progreso, muestras, "
    "intervalos_json, resumen_json, error, creado, actualizado"
)
ESTADOS_ACTIVOS = ("en_cola", "procesando")


def insertar(conexion: sqlite3.Connection, datos: dict[str, Any]) -> int:
    columnas = list(datos)
    cursor = conexion.execute(
        f"INSERT INTO contextos_visuales ({', '.join(columnas)}) VALUES ({', '.join('?' for _ in columnas)})",
        [datos[c] for c in columnas],
    )
    return int(cursor.lastrowid)


def obtener_por_trabajo(conexion: sqlite3.Connection, trabajo_id: int) -> sqlite3.Row | None:
    return conexion.execute(f"SELECT {COLUMNAS} FROM contextos_visuales WHERE trabajo_id = ?", (trabajo_id,)).fetchone()


def activo_de_video(conexion: sqlite3.Connection, video_id: int) -> sqlite3.Row | None:
    return conexion.execute(
        f"SELECT {COLUMNAS} FROM contextos_visuales WHERE video_id = ? AND estado IN ('en_cola', 'procesando') "
        "ORDER BY id DESC LIMIT 1",
        (video_id,),
    ).fetchone()


def ultimo_de_video(conexion: sqlite3.Connection, video_id: int) -> sqlite3.Row | None:
    return conexion.execute(
        f"SELECT {COLUMNAS} FROM contextos_visuales WHERE video_id = ? ORDER BY id DESC LIMIT 1", (video_id,)
    ).fetchone()


def completado_de_video(conexion: sqlite3.Connection, video_id: int) -> sqlite3.Row | None:
    return conexion.execute(
        f"SELECT {COLUMNAS} FROM contextos_visuales WHERE video_id = ? AND estado = 'completado' ORDER BY id DESC LIMIT 1",
        (video_id,),
    ).fetchone()


def muestras_json(conexion: sqlite3.Connection, contexto_id: int) -> str | None:
    fila = conexion.execute("SELECT muestras_json FROM contextos_visuales WHERE id = ?", (contexto_id,)).fetchone()
    return fila[0] if fila is not None else None


def fijar_estado(conexion: sqlite3.Connection, contexto_id: int, estado: str, ahora: str, progreso: int | None = None) -> None:
    if progreso is None:
        conexion.execute("UPDATE contextos_visuales SET estado = ?, actualizado = ? WHERE id = ?", (estado, ahora, contexto_id))
    else:
        conexion.execute(
            "UPDATE contextos_visuales SET estado = ?, progreso = ?, actualizado = ? WHERE id = ?",
            (estado, progreso, ahora, contexto_id),
        )


def fijar_progreso(conexion: sqlite3.Connection, contexto_id: int, progreso: int, ahora: str) -> None:
    conexion.execute(
        "UPDATE contextos_visuales SET progreso = ?, actualizado = ? WHERE id = ? AND estado = 'procesando'",
        (progreso, ahora, contexto_id),
    )


def completar(conexion: sqlite3.Connection, contexto_id: int, datos: dict[str, Any], ahora: str) -> None:
    conexion.execute(
        "UPDATE contextos_visuales SET estado = 'completado', progreso = 100, version_clasificador = ?, muestras = ?, "
        "muestras_json = ?, intervalos_json = ?, resumen_json = ?, error = NULL, actualizado = ? "
        "WHERE id = ? AND estado = 'procesando'",
        (
            datos["version_clasificador"],
            datos["muestras"],
            datos["muestras_json"],
            datos["intervalos_json"],
            datos["resumen_json"],
            ahora,
            contexto_id,
        ),
    )


def cerrar_por_trabajo(conexion: sqlite3.Connection, trabajo_id: int, estado: str, error: str | None, ahora: str) -> None:
    conexion.execute(
        "UPDATE contextos_visuales SET estado = ?, error = ?, actualizado = ? "
        "WHERE trabajo_id = ? AND estado IN ('en_cola', 'procesando')",
        (estado, error, ahora, trabajo_id),
    )
