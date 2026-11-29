"""Características por segundo del scoring (sección 3 del diseño). Funciones puras sobre arrays de numpy.

Todas las características se calculan sobre una rejilla de un segundo. Aquí van sin normalizar; la
normalización es otra función (`normalizacion.py`). Las dos características que dependen de la transcripción
no se calculan en este bloque: quedan listadas como inactivas.
"""

import math
from dataclasses import dataclass

import numpy as np

from app.modules.scoring.episodios import TIPO_ESCENA, Episodio, agrupar_escenas
from app.perfiles.modelo import CARACTERISTICAS_SIN_TRANSCRIPCION

RADIO_CONTRASTE_S = 45
RADIO_MOVIMIENTO_S = 60
RETRASO_SALTO_S = 2
DURACION_MINIMA_SILENCIO_S = 1.5
VENTANA_TRAS_SILENCIO_S = 3


@dataclass(frozen=True)
class SerieVideo:
    """Señales del video en rejilla de un segundo. `audio_db` usa NaN donde no hay datos."""

    duracion_s: int
    audio_db: np.ndarray
    movimiento: np.ndarray
    brillo: np.ndarray
    silencios: tuple[tuple[float, float], ...]
    escenas_ms: tuple[int, ...]


@dataclass(frozen=True)
class Caracteristicas:
    crudas: dict[str, np.ndarray]
    episodios: tuple[Episodio, ...]
    escena_cubierta: np.ndarray  # Segundos dentro de un episodio de escena (no de movimiento sostenido).
    silencio_cobertura: np.ndarray  # Fracción de cada segundo cubierta por silencio, entre 0 y 1.
    audio_db: np.ndarray
    inactivas: tuple[str, ...]


def _mediana_local(valores: np.ndarray, s: int, radio: int) -> float:
    lo, hi = max(0, s - radio), min(len(valores), s + radio + 1)
    ventana = valores[lo:hi]
    ventana = ventana[np.isfinite(ventana)]
    return float(np.median(ventana)) if ventana.size else math.nan


def calcular(serie: SerieVideo, max_separacion_s: float, max_duracion_s: float) -> Caracteristicas:
    n = serie.duracion_s
    audio = np.asarray(serie.audio_db, dtype=float)
    movimiento = np.nan_to_num(np.asarray(serie.movimiento, dtype=float))
    brillo = np.nan_to_num(np.asarray(serie.brillo, dtype=float))

    contraste = np.zeros(n)
    salto = np.zeros(n)
    mov_rel = np.zeros(n)
    for s in range(n):
        if np.isfinite(audio[s]):
            mediana = _mediana_local(audio, s, RADIO_CONTRASTE_S)
            if math.isfinite(mediana):
                contraste[s] = max(0.0, audio[s] - mediana)
            if s >= RETRASO_SALTO_S and np.isfinite(audio[s - RETRASO_SALTO_S]):
                salto[s] = max(0.0, audio[s] - audio[s - RETRASO_SALTO_S])
        mediana_mov = _mediana_local(movimiento, s, RADIO_MOVIMIENTO_S)
        if math.isfinite(mediana_mov) and mediana_mov > 0:
            mov_rel[s] = movimiento[s] / mediana_mov

    cambio_brillo = np.zeros(n)
    cambio_brillo[1:] = np.abs(np.diff(brillo)) if n > 1 else 0.0

    episodios = agrupar_escenas(serie.escenas_ms, max_separacion_s, max_duracion_s)
    onset = np.zeros(n)
    escena_cubierta = np.zeros(n, dtype=bool)
    for episodio in episodios:
        if episodio.tipo != TIPO_ESCENA or episodio.inicio_s >= n:
            continue
        onset[episodio.inicio_s] = 1.0
        escena_cubierta[episodio.inicio_s : min(episodio.fin_s + 1, n)] = True

    cobertura = np.zeros(n)
    tras_silencio_activo = np.zeros(n, dtype=bool)
    for inicio, fin in serie.silencios:
        for s in range(int(math.floor(inicio)), min(n, int(math.ceil(fin)))):
            solape = min(fin, s + 1) - max(inicio, s)
            if solape > 0:
                cobertura[s] = min(1.0, cobertura[s] + solape)
        if fin - inicio >= DURACION_MINIMA_SILENCIO_S:
            fin_segundo = int(math.floor(fin))
            tras_silencio_activo[fin_segundo : min(n, fin_segundo + VENTANA_TRAS_SILENCIO_S + 1)] = True
    tras_silencio = np.where(tras_silencio_activo, contraste, 0.0)

    crudas = {
        "contraste_audio": contraste,
        "salto_audio": salto,
        "movimiento_relativo": mov_rel,
        "episodios_escena": onset,
        "cambio_brillo": cambio_brillo,
        "contraste_tras_silencio": tras_silencio,
    }
    return Caracteristicas(
        crudas=crudas,
        episodios=tuple(episodios),
        escena_cubierta=escena_cubierta,
        silencio_cobertura=cobertura,
        audio_db=audio,
        inactivas=CARACTERISTICAS_SIN_TRANSCRIPCION,
    )
