"""Comandos de FFmpeg para generar clips (D-078). Funciones puras, salvo `ejecutar` que lanza el proceso.

Ningún comando usa cadena de shell: son listas de argumentos. El video de origen solo se lee. La salida es un
archivo temporal que se renombra al final, así un clip nunca queda a medias con su nombre definitivo.

Recorte: `-ss` antes de `-i` con re-codificación. FFmpeg decodifica desde el fotograma anterior y descarta lo que
sobra, así el inicio es exacto a fotograma, no al keyframe. Por eso el clip se re-codifica en lugar de copiar flujos.
"""

import subprocess
import time
from collections.abc import Callable
from pathlib import Path

FORMATO_ORIGINAL = "original"
FORMATO_VERTICAL = "vertical_9_16"
FORMATOS = (FORMATO_ORIGINAL, FORMATO_VERTICAL)
ANCHO_VERTICAL = 1080
ALTO_VERTICAL = 1920
TIMEOUT_MINIMO_S = 600
FACTOR_TIMEOUT = 6
INTERVALO_SONDEO_S = 0.5

# Vertical: el video entra completo, centrado, sobre un fondo del mismo video escalado a 9:16 y desenfocado.
# Así no se recorta nada del encuadre original ni queda una franja negra.
FILTRO_VERTICAL = (
    "[0:v]split=2[fondo][frente];"
    f"[fondo]scale={ANCHO_VERTICAL}:{ALTO_VERTICAL}:force_original_aspect_ratio=increase,"
    f"crop={ANCHO_VERTICAL}:{ALTO_VERTICAL},boxblur=luma_radius=40:luma_power=1[fondo_desenfocado];"
    f"[frente]scale={ANCHO_VERTICAL}:{ALTO_VERTICAL}:force_original_aspect_ratio=decrease,"
    "scale=trunc(iw/2)*2:trunc(ih/2)*2[frente_par];"
    "[fondo_desenfocado][frente_par]overlay=(W-w)/2:(H-h)/2,setsar=1[salida]"
)


class ErrorExportacion(RuntimeError):
    """Fallo al generar un clip. El mensaje es corto y puede mostrarse al usuario."""


def comando_recorte(
    ffmpeg: Path,
    origen: Path,
    destino: Path,
    inicio_ms: int,
    fin_ms: int,
    formato: str,
) -> list[str]:
    if formato not in FORMATOS:
        raise ValueError(f"Formato no admitido: {formato}")
    if not 0 <= inicio_ms < fin_ms:
        raise ValueError("El intervalo debe ser no vacío.")

    inicio_s = f"{inicio_ms / 1000:.3f}"
    duracion_s = f"{(fin_ms - inicio_ms) / 1000:.3f}"
    comando = [
        str(ffmpeg),
        "-v", "error",
        "-nostdin",
        "-y",
        "-ss", inicio_s,
        "-i", str(origen),
        "-t", duracion_s,
    ]
    if formato == FORMATO_VERTICAL:
        comando += ["-filter_complex", FILTRO_VERTICAL, "-map", "[salida]"]
    else:
        # Dimensiones pares, que exige H.264. Con dimensiones ya pares no cambia nada.
        comando += ["-map", "0:v:0", "-vf", "scale=trunc(iw/2)*2:trunc(ih/2)*2"]
    comando += [
        "-map", "0:a:0?",
        "-c:v", "libx264",
        "-preset", "medium",
        "-crf", "18",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac",
        "-b:a", "192k",
        "-movflags", "+faststart",
        "-f", "mp4",
        str(destino),
    ]
    return comando


def limite_ejecucion_s(duracion_ms: int) -> float:
    """Tiempo máximo de un clip: un múltiplo de su duración, con un mínimo fijo."""
    return max(TIMEOUT_MINIMO_S, FACTOR_TIMEOUT * duracion_ms / 1000)


def ejecutar(
    comando: list[str],
    limite_s: float,
    cancelado: Callable[[], bool],
) -> None:
    """Ejecuta FFmpeg, comprueba cancelación cada medio segundo y lo mata si se cancela o supera el límite."""
    proceso = subprocess.Popen(
        comando,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
    )
    inicio = time.monotonic()
    try:
        while True:
            try:
                proceso.wait(timeout=INTERVALO_SONDEO_S)
                break
            except subprocess.TimeoutExpired:
                if cancelado():
                    raise ErrorExportacion("Exportación cancelada.")
                if time.monotonic() - inicio > limite_s:
                    raise ErrorExportacion("FFmpeg superó el tiempo máximo para este clip.")
    finally:
        if proceso.poll() is None:
            proceso.kill()
            proceso.wait()

    if proceso.returncode != 0:
        detalle = (proceso.stderr.read() or b"").decode("utf-8", errors="replace").strip()
        primera = detalle.splitlines()[0] if detalle else "sin detalle"
        raise ErrorExportacion(f"FFmpeg no pudo generar el clip: {primera[:300]}")
