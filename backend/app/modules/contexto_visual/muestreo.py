"""Medidas de cada fotograma para el contexto visual (D-103). Funciones puras sobre imágenes, sin base ni archivos.

Reutiliza la captura por tubería y las medidas del analizador de video (`vision.captura`, `vision.medidas`): el mismo
cálculo de movimiento y la misma lectura sin archivos intermedios. Solo añade la densidad de bordes por zona, que es lo
que permite saber si hay HUD de juego en pantalla.
"""

from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from pathlib import Path

import cv2
import numpy as np

from app.modules.contexto_visual.parametros import ZONA_CENTRO, ZONAS_ESQUINA, ParametrosContexto
from app.modules.vision import captura, medidas
from app.modules.vision.parametros import dimensiones_proporcionales

DECIMALES = 3


@dataclass
class Muestras:
    """Medidas por muestra en columnas. `tiempos` es el instante de cada muestra en ms; `paso_ms`, el muestreo."""

    paso_ms: int
    tiempos: list[int] = field(default_factory=list)
    brillo: list[float] = field(default_factory=list)
    desviacion: list[float] = field(default_factory=list)
    movimiento: list[float] = field(default_factory=list)
    centro: list[float] = field(default_factory=list)
    esquinas: dict[str, list[float]] = field(default_factory=lambda: {z: [] for z in ZONAS_ESQUINA})

    def __len__(self) -> int:
        return len(self.brillo)

    def tiempo(self, indice: int) -> int:
        return self.tiempos[indice]

    def a_dict(self) -> dict:
        return {
            "paso_ms": self.paso_ms,
            "tiempos": self.tiempos,
            "brillo": self.brillo,
            "desviacion": self.desviacion,
            "movimiento": self.movimiento,
            "centro": self.centro,
            "esquinas": self.esquinas,
        }

    @classmethod
    def desde_dict(cls, datos: dict) -> "Muestras":
        return cls(
            paso_ms=int(datos["paso_ms"]),
            tiempos=[int(t) for t in datos["tiempos"]],
            brillo=list(datos["brillo"]),
            desviacion=list(datos["desviacion"]),
            movimiento=list(datos["movimiento"]),
            centro=list(datos["centro"]),
            esquinas={z: list(datos["esquinas"][z]) for z in ZONAS_ESQUINA},
        )


def densidad_bordes(gris: np.ndarray, zona: tuple[float, float, float, float], bajo: int, alto: int) -> float:
    """Fracción de píxeles de borde (Canny) dentro de una zona del fotograma, de 0 a 1."""
    h, w = gris.shape
    x0, y0, x1, y1 = zona
    fila0, col0 = int(y0 * h), int(x0 * w)
    recorte = gris[fila0 : max(int(y1 * h), fila0 + 1), col0 : max(int(x1 * w), col0 + 1)]
    return float(np.count_nonzero(cv2.Canny(recorte, bajo, alto))) / float(recorte.size)


def anadir(
    muestras: Muestras, tiempo_ms: int, imagen_bgr: np.ndarray, previa: np.ndarray | None, p: ParametrosContexto
) -> np.ndarray:
    """Mide un fotograma y lo añade. Devuelve la imagen reducida para medir el movimiento del siguiente."""
    gris = cv2.cvtColor(imagen_bgr, cv2.COLOR_BGR2GRAY)
    alto_mov = max(2, round(gris.shape[0] * p.ancho_movimiento / gris.shape[1]))
    pequena = medidas.reducir_gris(imagen_bgr, p.ancho_movimiento, alto_mov)
    movimiento = 0.0 if previa is None else medidas.fracciones_cambiadas(
        previa, pequena, p.umbral_pixel_movimiento, p.umbral_pixel_movimiento
    )[0]
    muestras.tiempos.append(int(tiempo_ms))
    muestras.brillo.append(round(medidas.brillo(gris), DECIMALES))
    muestras.desviacion.append(round(float(gris.std()) / 255.0, DECIMALES))
    muestras.movimiento.append(round(movimiento, DECIMALES))
    muestras.centro.append(round(densidad_bordes(gris, ZONA_CENTRO, p.canny_bajo, p.canny_alto), DECIMALES))
    for nombre, zona in ZONAS_ESQUINA.items():
        muestras.esquinas[nombre].append(round(densidad_bordes(gris, zona, p.canny_bajo, p.canny_alto), DECIMALES))
    return pequena


def medir_video(
    ejecutable_ffmpeg: Path,
    ruta_video: Path,
    duracion_ms: int,
    dimensiones_origen: tuple[int, int],
    p: ParametrosContexto,
    verificar: Callable[[], None],
    progreso: Callable[[int], None],
) -> Muestras:
    """Recorre el video por bloques con FFmpeg. Nunca hay más de un fotograma reducido en memoria."""
    ancho, alto = dimensiones_proporcionales(dimensiones_origen[0], dimensiones_origen[1], p.ancho)
    muestras = Muestras(paso_ms=p.intervalo_ms)
    previa: np.ndarray | None = None
    for inicio in range(0, duracion_ms, p.bloque_ms):
        fin = min(duracion_ms, inicio + p.bloque_ms)
        for tiempo, imagen in _fotogramas(ejecutable_ffmpeg, ruta_video, inicio, fin, ancho, alto, p, verificar):
            if tiempo >= fin:  # FFmpeg puede entregar un fotograma de más al final del bloque: es del siguiente.
                break
            previa = anadir(muestras, tiempo, imagen, previa, p)
        progreso(min(99, int(100 * fin / max(1, duracion_ms))))
    return muestras


def _fotogramas(
    ejecutable: Path, ruta: Path, inicio: int, fin: int, ancho: int, alto: int, p: ParametrosContexto,
    verificar: Callable[[], None],
) -> Iterator[tuple[int, np.ndarray]]:
    return captura.fotogramas_de_rango(ejecutable, ruta, inicio, fin, p.intervalo_ms, ancho, alto, p.hilos_ffmpeg, verificar)
