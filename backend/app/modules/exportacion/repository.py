"""Acceso a la tabla `exportaciones`. Ninguna función de este archivo hace commit."""

import sqlite3
from typing import Any

COLUMNAS = (
    "id, candidato_id, generacion_id, video_id, trabajo_id, formato, inicio_ms, fin_ms, estado, progreso, "
    "archivo_relativo, archivo_sha256, archivo_bytes, ancho, alto, fps, duracion_ms, error, creado, actualizado"
)
ESTADOS_ACTIVOS = ("en_cola", "procesando", "completado")


def insertar(conexion: sqlite3.Connection, datos: dict[str, Any]) -> int:
    columnas = list(datos)
    marcadores = ", ".join("?" for _ in columnas)
    cursor = conexion.execute(
        f"INSERT INTO exportaciones ({', '.join(columnas)}) VALUES ({marcadores})",
        [datos[c] for c in columnas],
    )
    return int(cursor.lastrowid)


def obtener(conexion: sqlite3.Connection, exportacion_id: int) -> sqlite3.Row | None:
    return conexion.execute(f"SELECT {COLUMNAS} FROM exportaciones WHERE id = ?", (exportacion_id,)).fetchone()


def obtener_por_trabajo(conexion: sqlite3.Connection, trabajo_id: int) -> sqlite3.Row | None:
    return conexion.execute(
        f"SELECT {COLUMNAS} FROM exportaciones WHERE trabajo_id = ?", (trabajo_id,)
    ).fetchone()


def activa_para(
    conexion: sqlite3.Connection, candidato_id: int, formato: str, inicio_ms: int, fin_ms: int
) -> sqlite3.Row | None:
    """La exportación en cola, en curso o completada del candidato, formato y límites, si existe."""
    marcadores = ", ".join("?" for _ in ESTADOS_ACTIVOS)
    return conexion.execute(
        f"SELECT {COLUMNAS} FROM exportaciones WHERE candidato_id = ? AND formato = ? "
        f"AND inicio_ms = ? AND fin_ms = ? AND estado IN ({marcadores}) ORDER BY id DESC LIMIT 1",
        (candidato_id, formato, inicio_ms, fin_ms, *ESTADOS_ACTIVOS),
    ).fetchone()


def listar_de_video(conexion: sqlite3.Connection, video_id: int) -> list[sqlite3.Row]:
    return conexion.execute(
        f"SELECT {COLUMNAS} FROM exportaciones WHERE video_id = ? ORDER BY id DESC", (video_id,)
    ).fetchall()


def fijar_trabajo(conexion: sqlite3.Connection, exportacion_id: int, trabajo_id: int) -> None:
    conexion.execute("UPDATE exportaciones SET trabajo_id = ? WHERE id = ?", (trabajo_id, exportacion_id))


def fijar_estado(
    conexion: sqlite3.Connection,
    exportacion_id: int,
    estado: str,
    ahora: str,
    progreso: int | None = None,
    error: str | None = None,
) -> None:
    if progreso is None:
        conexion.execute(
            "UPDATE exportaciones SET estado = ?, error = ?, actualizado = ? WHERE id = ?",
            (estado, error, ahora, exportacion_id),
        )
    else:
        conexion.execute(
            "UPDATE exportaciones SET estado = ?, progreso = ?, error = ?, actualizado = ? WHERE id = ?",
            (estado, progreso, error, ahora, exportacion_id),
        )


def completar(conexion: sqlite3.Connection, exportacion_id: int, datos: dict[str, Any], ahora: str) -> None:
    conexion.execute(
        "UPDATE exportaciones SET estado = 'completado', progreso = 100, archivo_relativo = ?, archivo_sha256 = ?, "
        "archivo_bytes = ?, ancho = ?, alto = ?, fps = ?, duracion_ms = ?, error = NULL, actualizado = ? "
        "WHERE id = ? AND estado = 'procesando'",
        (
            datos["archivo_relativo"], datos["archivo_sha256"], datos["archivo_bytes"],
            datos["ancho"], datos["alto"], datos["fps"], datos["duracion_ms"], ahora, exportacion_id,
        ),
    )


def cerrar_por_trabajo(
    conexion: sqlite3.Connection, trabajo_id: int, estado: str, error: str | None, ahora: str
) -> None:
    """Marca como fallida o cancelada la exportación de un trabajo que terminó sin éxito."""
    conexion.execute(
        "UPDATE exportaciones SET estado = ?, error = ?, actualizado = ? "
        "WHERE trabajo_id = ? AND estado IN ('en_cola', 'procesando')",
        (estado, error, ahora, trabajo_id),
    )


def archivos_de_video(conexion: sqlite3.Connection, video_id: int) -> list[str]:
    filas = conexion.execute(
        "SELECT archivo_relativo FROM exportaciones WHERE video_id = ? AND archivo_relativo IS NOT NULL",
        (video_id,),
    ).fetchall()
    return [fila["archivo_relativo"] for fila in filas]


def hay_trabajo_activo_de_video(conexion: sqlite3.Connection, video_id: int) -> bool:
    fila = conexion.execute(
        "SELECT 1 FROM exportaciones WHERE video_id = ? AND estado IN ('en_cola', 'procesando') LIMIT 1",
        (video_id,),
    ).fetchone()
    return fila is not None
