"""Audio para transcripción (D-085): PCM mono de 16 kHz leído de FFmpeg por tubería.

No se escribe ningún WAV. FFmpeg solo lee el video original. El arreglo de salida se reserva con la duración conocida,
así la memoria no crece por bloques. Los errores de FFmpeg no bloquean la tubería: stderr va a nulo y se informa el
código de salida.
"""

import math
import subprocess
from collections.abc import Callable
from pathlib import Path

import numpy as np

from app.core.configuracion import Configuracion
from app.core.herramientas import resolver_herramienta

FRECUENCIA = 16000
BLOQUE_BYTES = 1024 * 1024
ESCALA = np.float32(1.0 / 32768.0)


class ErrorAudio(RuntimeError):
    """FFmpeg no pudo leer el audio pedido."""


def comando_pcm(ejecutable: Path, origen: Path, inicio_ms: int, duracion_ms: int) -> list[str]:
    args = [str(ejecutable), "-nostdin", "-v", "error", "-protocol_whitelist", "file,pipe"]
    if inicio_ms > 0:
        args += ["-ss", f"{inicio_ms / 1000:.3f}"]
    args += ["-i", str(origen), "-t", f"{duracion_ms / 1000:.3f}"]
    args += ["-map", "0:a:0", "-vn", "-ac", "1", "-ar", str(FRECUENCIA), "-f", "s16le", "-acodec", "pcm_s16le", "pipe:1"]
    return args


def leer_audio(
    configuracion: Configuracion,
    sistema: str,
    origen: Path,
    inicio_ms: int,
    duracion_ms: int,
    cancelado: Callable[[], bool],
) -> np.ndarray:
    """Devuelve el audio del intervalo como float32 mono a 16 kHz, en el rango [-1, 1]."""
    if duracion_ms <= 0:
        raise ErrorAudio("La duración del audio a transcribir no es válida.")
    ejecutable = resolver_herramienta("ffmpeg", configuracion.ffmpeg, sistema)
    comando = comando_pcm(ejecutable, origen, inicio_ms, duracion_ms)
    esperadas = math.ceil(duracion_ms * FRECUENCIA / 1000)
    salida = np.empty(esperadas, dtype=np.float32)
    recibidas = 0
    proceso = subprocess.Popen(comando, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    terminado_bien = False
    try:
        assert proceso.stdout is not None
        pendiente = b""
        while True:
            if cancelado():
                raise ErrorAudio("Transcripción cancelada durante la lectura del audio.")
            bloque = proceso.stdout.read(BLOQUE_BYTES)
            if not bloque:
                break
            datos = pendiente + bloque
            limite = len(datos) - (len(datos) % 2)
            pendiente = datos[limite:]
            muestras = np.frombuffer(datos[:limite], dtype="<i2")
            if recibidas + muestras.size > salida.size:
                # Más audio del esperado (redondeo de la duración). Se amplía una sola vez.
                ampliado = np.empty(recibidas + muestras.size, dtype=np.float32)
                ampliado[:recibidas] = salida[:recibidas]
                salida = ampliado
            salida[recibidas : recibidas + muestras.size] = muestras.astype(np.float32) * ESCALA
            recibidas += muestras.size
        terminado_bien = True
    finally:
        if proceso.stdout is not None:
            proceso.stdout.close()
        if not terminado_bien and proceso.poll() is None:
            # Salida por error o cancelación: FFmpeg no debe seguir decodificando.
            proceso.kill()
        codigo = proceso.wait()
    if codigo != 0:
        raise ErrorAudio(f"FFmpeg no pudo leer el audio del video (código {codigo}). ¿El video tiene pista de audio?")
    if recibidas == 0:
        raise ErrorAudio("El video no tiene audio en el intervalo pedido.")
    return salida[:recibidas]
