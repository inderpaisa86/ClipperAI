"""Inserta transcripciones completadas en la base de pruebas, sin ejecutar el motor de faster-whisper.

Segmentos: (inicio_ms, fin_ms, texto) y, opcionalmente, (..., avg_logprob, no_speech_prob). Palabras: (inicio_ms,
fin_ms, texto) y, opcionalmente, (..., probabilidad).
Los tiempos son absolutos en milisegundos del video, igual que los que escribe la tarea de transcripción.
"""

import sqlite3

from app.modules.transcripcion import repository


def insertar(
    conexion: sqlite3.Connection,
    video_id: int,
    inicio_ms: int,
    fin_ms: int,
    segmentos: tuple[tuple, ...] = (),
    palabras: tuple[tuple, ...] = (),
) -> int:
    cursor = conexion.execute(
        "INSERT INTO transcripciones (video_id, inicio_ms, fin_ms, modelo, idioma, estado, progreso, segmentos, "
        "srt_relativo, srt_sha256, srt_bytes) VALUES (?, ?, ?, 'base', 'es', 'completado', 100, ?, ?, ?, 1)",
        (video_id, inicio_ms, fin_ms, len(segmentos), f"transcripciones/{video_id}/prueba.srt", "0" * 64),
    )
    transcripcion_id = int(cursor.lastrowid)
    repository.insertar_segmentos(
        conexion, transcripcion_id, [(i, *segmento) for i, segmento in enumerate(segmentos)]
    )
    repository.insertar_palabras(
        conexion, transcripcion_id, [(i, *palabra) for i, palabra in enumerate(palabras)]
    )
    conexion.commit()
    return transcripcion_id
