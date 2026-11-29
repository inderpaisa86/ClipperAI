"""Análisis sintéticos completos (audio y video) para probar el scoring y la generación de candidatos.

No son grabaciones reales. Sirven para comprobar reglas, persistencia e integridad, no calidad editorial.
"""

import hashlib

from app.modules.analisis import repository as repo_analisis
from app.modules.analisis import service as analisis
from tests.ayudas import insertar_video_directo

VERSION = "1.0.0"
IMPLEMENTACION = hashlib.sha256(b"implementacion-de-prueba").hexdigest()
PARAMETROS = {"ventana_ms": 200, "prueba": True}


def video_con_senales(
    conexion,
    *,
    duracion_s: int = 120,
    audio_base_db: float = -50.0,
    rafagas_db: tuple[tuple[float, float, float], ...] = (),
    movimiento_alto: tuple[int, int] | None = None,
    movimiento_base: float = 0.45,
    silencios: tuple[tuple[float, float], ...] = (),
    escenas_ms: tuple[int, ...] = (),
) -> int:
    """Registra un video con análisis de audio y video completos. Devuelve el id del video.

    `rafagas_db` es una lista de (inicio_s, fin_s, dB) con nivel de audio por encima del base.
    `movimiento_alto` es un intervalo [inicio_s, fin_s) con movimiento alto sostenido.
    """
    proyecto = conexion.execute("INSERT INTO proyectos (nombre) VALUES ('proyecto de prueba')").lastrowid
    video = insertar_video_directo(conexion, proyecto, f"video-{proyecto}.mp4")
    conexion.execute("UPDATE videos SET duracion_segundos = ? WHERE id = ?", (duracion_s, video))
    conexion.commit()

    audio = analisis.reservar_para_trabajo(
        conexion, video, "audio", VERSION, None, parametros=PARAMETROS, implementacion=IMPLEMENTACION
    )
    visual = analisis.reservar_para_trabajo(
        conexion, video, "video", VERSION, None, parametros=PARAMETROS, implementacion=IMPLEMENTACION
    )

    filas_audio = []
    for ventana in range(duracion_s * 5):
        inicio = ventana * 200
        db = audio_base_db
        for ini_s, fin_s, nivel in rafagas_db:
            if ini_s * 1000 <= inicio < fin_s * 1000:
                db = nivel
        filas_audio.append((audio, "energia_audio", inicio, inicio + 200, (db + 90) / 90, 1.0))
    for ini_s, fin_s in silencios:
        filas_audio.append((audio, "silencio", int(ini_s * 1000), int(fin_s * 1000), 0.5, 1.0))
    repo_analisis.insertar_senales(conexion, filas_audio)

    filas_video = []
    for segundo in range(duracion_s):
        movimiento = movimiento_base
        if movimiento_alto and movimiento_alto[0] <= segundo < movimiento_alto[1]:
            movimiento = 0.95
        filas_video.append((visual, "movimiento", segundo * 1000, segundo * 1000 + 1000, movimiento, 0.6))
        filas_video.append((visual, "brillo", segundo * 1000, segundo * 1000 + 1000, 0.3, 1.0))
    for ms in escenas_ms:
        filas_video.append((visual, "cambio_escena", ms, ms + 1000, 0.5, 0.8))
    repo_analisis.insertar_senales(conexion, filas_video)

    analisis.completar_consolidacion(conexion, audio, (), VERSION)
    analisis.completar_consolidacion(conexion, visual, (), VERSION)
    conexion.commit()
    return video
