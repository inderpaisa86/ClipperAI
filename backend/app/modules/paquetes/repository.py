"""Acceso a la tabla `paquetes`. Ninguna función de este archivo hace commit."""

import sqlite3
from typing import Any

COLUMNAS = (
    "id, video_id, trabajo_id, candidatos_json, nombre_descarga, estado, progreso, archivo_relativo, "
    "archivo_sha256, archivo_bytes, resumen_json, error, creado, actualizado"
)
ESTADOS_ACTIVOS = ("en_cola", "procesando")


def insertar(conexion: sqlite3.Connection, datos: dict[str, Any]) -> int:
    columnas = list(datos)
    marcadores = ", ".join("?" for _ in columnas)
    cursor = conexion.execute(
        f"INSERT INTO paquetes ({', '.join(columnas)}) VALUES ({marcadores})",
        [datos[c] for c in columnas],
    )
    return int(cursor.lastrowid)


def obtener(conexion: sqlite3.Connection, paquete_id: int) -> sqlite3.Row | None:
    return conexion.execute(f"SELECT {COLUMNAS} FROM paquetes WHERE id = ?", (paquete_id,)).fetchone()


def obtener_por_trabajo(conexion: sqlite3.Connection, trabajo_id: int) -> sqlite3.Row | None:
    return conexion.execute(f"SELECT {COLUMNAS} FROM paquetes WHERE trabajo_id = ?", (trabajo_id,)).fetchone()


def activo_de_video(conexion: sqlite3.Connection, video_id: int) -> sqlite3.Row | None:
    marcadores = ", ".join("?" for _ in ESTADOS_ACTIVOS)
    return conexion.execute(
        f"SELECT {COLUMNAS} FROM paquetes WHERE video_id = ? AND estado IN ({marcadores}) ORDER BY id DESC LIMIT 1",
        (video_id, *ESTADOS_ACTIVOS),
    ).fetchone()


def listar_de_video(conexion: sqlite3.Connection, video_id: int) -> list[sqlite3.Row]:
    return conexion.execute(
        f"SELECT {COLUMNAS} FROM paquetes WHERE video_id = ? ORDER BY id DESC", (video_id,)
    ).fetchall()


def fijar_trabajo(conexion: sqlite3.Connection, paquete_id: int, trabajo_id: int) -> None:
    conexion.execute("UPDATE paquetes SET trabajo_id = ? WHERE id = ?", (trabajo_id, paquete_id))


def fijar_estado(
    conexion: sqlite3.Connection,
    paquete_id: int,
    estado: str,
    ahora: str,
    progreso: int | None = None,
    error: str | None = None,
) -> None:
    if progreso is None:
        conexion.execute(
            "UPDATE paquetes SET estado = ?, error = ?, actualizado = ? WHERE id = ?",
            (estado, error, ahora, paquete_id),
        )
    else:
        conexion.execute(
            "UPDATE paquetes SET estado = ?, progreso = ?, error = ?, actualizado = ? WHERE id = ?",
            (estado, progreso, error, ahora, paquete_id),
        )


def completar(conexion: sqlite3.Connection, paquete_id: int, datos: dict[str, Any], ahora: str) -> None:
    conexion.execute(
        "UPDATE paquetes SET estado = 'completado', progreso = 100, archivo_relativo = ?, archivo_sha256 = ?, "
        "archivo_bytes = ?, resumen_json = ?, error = NULL, actualizado = ? "
        "WHERE id = ? AND estado = 'procesando'",
        (
            datos["archivo_relativo"],
            datos["archivo_sha256"],
            datos["archivo_bytes"],
            datos["resumen_json"],
            ahora,
            paquete_id,
        ),
    )


def cerrar_por_trabajo(
    conexion: sqlite3.Connection, trabajo_id: int, estado: str, error: str | None, ahora: str
) -> None:
    """Marca como fallido o cancelado el paquete de un trabajo que terminó sin éxito."""
    conexion.execute(
        "UPDATE paquetes SET estado = ?, error = ?, actualizado = ? "
        "WHERE trabajo_id = ? AND estado IN ('en_cola', 'procesando')",
        (estado, error, ahora, trabajo_id),
    )


def archivos_de_video(conexion: sqlite3.Connection, video_id: int) -> list[str]:
    filas = conexion.execute(
        "SELECT archivo_relativo FROM paquetes WHERE video_id = ? AND archivo_relativo IS NOT NULL",
        (video_id,),
    ).fetchall()
    return [fila["archivo_relativo"] for fila in filas]
