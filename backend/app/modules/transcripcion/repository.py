"""Acceso a `transcripciones` y `segmentos_transcripcion`. Ninguna función de este archivo hace commit."""

import sqlite3
from typing import Any

COLUMNAS = (
    "id, video_id, trabajo_id, inicio_ms, fin_ms, modelo, idioma, probabilidad_idioma, estado, progreso, segmentos, "
    "srt_relativo, srt_sha256, srt_bytes, resumen_json, error, creado, actualizado"
)
ESTADOS_ACTIVOS = ("en_cola", "procesando")


def insertar(conexion: sqlite3.Connection, datos: dict[str, Any]) -> int:
    columnas = list(datos)
    marcadores = ", ".join("?" for _ in columnas)
    cursor = conexion.execute(
        f"INSERT INTO transcripciones ({', '.join(columnas)}) VALUES ({marcadores})",
        [datos[c] for c in columnas],
    )
    return int(cursor.lastrowid)


def obtener(conexion: sqlite3.Connection, transcripcion_id: int) -> sqlite3.Row | None:
    return conexion.execute(f"SELECT {COLUMNAS} FROM transcripciones WHERE id = ?", (transcripcion_id,)).fetchone()


def obtener_por_trabajo(conexion: sqlite3.Connection, trabajo_id: int) -> sqlite3.Row | None:
    return conexion.execute(f"SELECT {COLUMNAS} FROM transcripciones WHERE trabajo_id = ?", (trabajo_id,)).fetchone()


def activa_de_video(conexion: sqlite3.Connection, video_id: int) -> sqlite3.Row | None:
    marcadores = ", ".join("?" for _ in ESTADOS_ACTIVOS)
    return conexion.execute(
        f"SELECT {COLUMNAS} FROM transcripciones WHERE video_id = ? AND estado IN ({marcadores}) ORDER BY id DESC LIMIT 1",
        (video_id, *ESTADOS_ACTIVOS),
    ).fetchone()


def listar_de_video(conexion: sqlite3.Connection, video_id: int) -> list[sqlite3.Row]:
    return conexion.execute(
        f"SELECT {COLUMNAS} FROM transcripciones WHERE video_id = ? ORDER BY id DESC", (video_id,)
    ).fetchall()


def fijar_trabajo(conexion: sqlite3.Connection, transcripcion_id: int, trabajo_id: int) -> None:
    conexion.execute("UPDATE transcripciones SET trabajo_id = ? WHERE id = ?", (trabajo_id, transcripcion_id))


def fijar_estado(
    conexion: sqlite3.Connection,
    transcripcion_id: int,
    estado: str,
    ahora: str,
    progreso: int | None = None,
    error: str | None = None,
) -> None:
    if progreso is None:
        conexion.execute(
            "UPDATE transcripciones SET estado = ?, error = ?, actualizado = ? WHERE id = ?",
            (estado, error, ahora, transcripcion_id),
        )
    else:
        conexion.execute(
            "UPDATE transcripciones SET estado = ?, progreso = ?, error = ?, actualizado = ? WHERE id = ?",
            (estado, progreso, error, ahora, transcripcion_id),
        )


def insertar_segmentos(
    conexion: sqlite3.Connection, transcripcion_id: int, filas: list[tuple[int, int, int, str]]
) -> None:
    """`filas` son (indice, inicio_ms, fin_ms, texto)."""
    conexion.executemany(
        "INSERT INTO segmentos_transcripcion (transcripcion_id, indice, inicio_ms, fin_ms, texto) VALUES (?, ?, ?, ?, ?)",
        [(transcripcion_id, indice, inicio, fin, texto) for indice, inicio, fin, texto in filas],
    )


def insertar_palabras(
    conexion: sqlite3.Connection, transcripcion_id: int, filas: list[tuple[int, int, int, str]]
) -> None:
    """`filas` son (indice, inicio_ms, fin_ms, texto), con tiempos absolutos en el video."""
    conexion.executemany(
        "INSERT INTO palabras_transcripcion (transcripcion_id, indice, inicio_ms, fin_ms, texto) VALUES (?, ?, ?, ?, ?)",
        [(transcripcion_id, indice, inicio, fin, texto) for indice, inicio, fin, texto in filas],
    )


def completar(conexion: sqlite3.Connection, transcripcion_id: int, datos: dict[str, Any], ahora: str) -> None:
    conexion.execute(
        "UPDATE transcripciones SET estado = 'completado', progreso = 100, idioma = ?, probabilidad_idioma = ?, "
        "segmentos = ?, srt_relativo = ?, srt_sha256 = ?, srt_bytes = ?, resumen_json = ?, error = NULL, "
        "actualizado = ? WHERE id = ? AND estado = 'procesando'",
        (
            datos["idioma"],
            datos["probabilidad_idioma"],
            datos["segmentos"],
            datos["srt_relativo"],
            datos["srt_sha256"],
            datos["srt_bytes"],
            datos["resumen_json"],
            ahora,
            transcripcion_id,
        ),
    )


def cerrar_por_trabajo(
    conexion: sqlite3.Connection, trabajo_id: int, estado: str, error: str | None, ahora: str
) -> None:
    conexion.execute(
        "UPDATE transcripciones SET estado = ?, error = ?, actualizado = ? "
        "WHERE trabajo_id = ? AND estado IN ('en_cola', 'procesando')",
        (estado, error, ahora, trabajo_id),
    )


def segmentos_en_intervalo(
    conexion: sqlite3.Connection, transcripcion_id: int, inicio_ms: int, fin_ms: int
) -> list[sqlite3.Row]:
    """Segmentos que se solapan con [inicio_ms, fin_ms), en orden temporal."""
    return conexion.execute(
        "SELECT indice, inicio_ms, fin_ms, texto FROM segmentos_transcripcion "
        "WHERE transcripcion_id = ? AND fin_ms > ? AND inicio_ms < ? ORDER BY inicio_ms, indice",
        (transcripcion_id, inicio_ms, fin_ms),
    ).fetchall()


def todos_los_segmentos(conexion: sqlite3.Connection, transcripcion_id: int) -> list[sqlite3.Row]:
    return conexion.execute(
        "SELECT indice, inicio_ms, fin_ms, texto FROM segmentos_transcripcion WHERE transcripcion_id = ? ORDER BY indice",
        (transcripcion_id,),
    ).fetchall()


def archivos_de_video(conexion: sqlite3.Connection, video_id: int) -> list[str]:
    filas = conexion.execute(
        "SELECT srt_relativo FROM transcripciones WHERE video_id = ? AND srt_relativo IS NOT NULL", (video_id,)
    ).fetchall()
    return [fila["srt_relativo"] for fila in filas]


def completadas_de_video(conexion: sqlite3.Connection, video_id: int) -> list[sqlite3.Row]:
    """Transcripciones terminadas del video, de la más reciente a la más antigua."""
    return conexion.execute(
        f"SELECT {COLUMNAS} FROM transcripciones WHERE video_id = ? AND estado = 'completado' ORDER BY id DESC",
        (video_id,),
    ).fetchall()


def palabras_en_intervalo(
    conexion: sqlite3.Connection, transcripcion_id: int, inicio_ms: int, fin_ms: int
) -> list[sqlite3.Row]:
    """Palabras con tiempos del video que se solapan con [inicio_ms, fin_ms), en orden temporal."""
    return conexion.execute(
        "SELECT indice, inicio_ms, fin_ms, texto FROM palabras_transcripcion "
        "WHERE transcripcion_id = ? AND fin_ms > ? AND inicio_ms < ? ORDER BY inicio_ms, indice",
        (transcripcion_id, inicio_ms, fin_ms),
    ).fetchall()


def todas_las_palabras(conexion: sqlite3.Connection, transcripcion_id: int) -> list[sqlite3.Row]:
    return conexion.execute(
        "SELECT indice, inicio_ms, fin_ms, texto FROM palabras_transcripcion WHERE transcripcion_id = ? ORDER BY inicio_ms, indice",
        (transcripcion_id,),
    ).fetchall()
