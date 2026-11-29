"""Acceso a las tablas generaciones y candidatos. Ninguna función de este archivo hace commit."""

import sqlite3
from typing import Any

COLUMNAS_GENERACION = (
    "id, video_id, trabajo_id, perfil_id, perfil_version, config_hash, algoritmo_version, "
    "analisis_audio_id, version_audio, parametros_hash_audio, implementacion_audio, "
    "analisis_video_id, version_video, parametros_hash_video, implementacion_video, entradas_digest, "
    "caracteristicas_activas_json, pesos_efectivos_json, normalizacion_json, archivo_relativo, "
    "archivo_sha256, creado"
)
COLUMNAS_CANDIDATO = (
    "id, generacion_id, origen, motivo_rechazo, inicio_ms, fin_ms, puntuacion, nivel, razon, "
    "desglose_json, familias_json, eventos_json, advertencias_json, estado_revision"
)


def insertar_generacion(conexion: sqlite3.Connection, datos: dict[str, Any]) -> int:
    columnas = list(datos)
    marcadores = ", ".join("?" for _ in columnas)
    cursor = conexion.execute(
        f"INSERT INTO generaciones ({', '.join(columnas)}) VALUES ({marcadores})",
        [datos[c] for c in columnas],
    )
    return int(cursor.lastrowid)


def fijar_archivo(conexion: sqlite3.Connection, generacion_id: int, relativo: str, sha256: str) -> int:
    """Único cambio permitido tras crear una generación: registrar su archivo de características."""
    cursor = conexion.execute(
        "UPDATE generaciones SET archivo_relativo = ?, archivo_sha256 = ? "
        "WHERE id = ? AND archivo_relativo IS NULL",
        (relativo, sha256, generacion_id),
    )
    return cursor.rowcount


def insertar_candidato(conexion: sqlite3.Connection, datos: dict[str, Any]) -> int:
    columnas = list(datos)
    marcadores = ", ".join("?" for _ in columnas)
    cursor = conexion.execute(
        f"INSERT INTO candidatos ({', '.join(columnas)}) VALUES ({marcadores})",
        [datos[c] for c in columnas],
    )
    return int(cursor.lastrowid)


def obtener_generacion(conexion: sqlite3.Connection, generacion_id: int) -> sqlite3.Row | None:
    return conexion.execute(
        f"SELECT {COLUMNAS_GENERACION} FROM generaciones WHERE id = ?", (generacion_id,)
    ).fetchone()


def listar_generaciones(conexion: sqlite3.Connection, video_id: int) -> list[sqlite3.Row]:
    return conexion.execute(
        f"SELECT {COLUMNAS_GENERACION} FROM generaciones WHERE video_id = ? ORDER BY id DESC",
        (video_id,),
    ).fetchall()


def contar_candidatos(conexion: sqlite3.Connection, generacion_id: int) -> dict[str, int]:
    filas = conexion.execute(
        "SELECT origen, COUNT(*) AS total FROM candidatos WHERE generacion_id = ? GROUP BY origen",
        (generacion_id,),
    ).fetchall()
    conteo = {"propuesto": 0, "rechazado": 0}
    for fila in filas:
        conteo[fila["origen"]] = int(fila["total"])
    return conteo


def listar_candidatos(
    conexion: sqlite3.Connection, generacion_id: int, origen: str | None
) -> list[sqlite3.Row]:
    return conexion.execute(
        f"SELECT {COLUMNAS_CANDIDATO} FROM candidatos WHERE generacion_id = ? "
        "AND (? IS NULL OR origen = ?) ORDER BY origen, puntuacion DESC, inicio_ms",
        (generacion_id, origen, origen),
    ).fetchall()


def trabajos_de_video(conexion: sqlite3.Connection, video_id: int) -> list[int]:
    filas = conexion.execute(
        "SELECT DISTINCT trabajo_id FROM generaciones WHERE video_id = ? AND trabajo_id IS NOT NULL",
        (video_id,),
    ).fetchall()
    return [int(fila["trabajo_id"]) for fila in filas]
