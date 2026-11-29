"""Normalización por percentiles del propio video (sección 4 del diseño). Funciones puras.

f(s) = clip((x(s) − P50) / (P99 − P50), 0, 1). Si el video no varía (P99 − P50 casi cero), la característica
vale 0 en todo el video y la normalización queda marcada como degenerada. Los percentiles se guardan en la
generación para poder reconstruir cada puntaje.
"""

import numpy as np

EPSILON_RANGO = 1e-6


def normalizar(valores: np.ndarray) -> tuple[np.ndarray, dict[str, float | bool]]:
    datos = np.asarray(valores, dtype=float)
    finitos = datos[np.isfinite(datos)]
    if finitos.size == 0:
        return np.zeros(len(datos)), {"p50": 0.0, "p99": 0.0, "degenerada": True}
    p50, p99 = (float(x) for x in np.percentile(finitos, [50, 99]))
    if p99 - p50 < EPSILON_RANGO:
        return np.zeros(len(datos)), {"p50": round(p50, 6), "p99": round(p99, 6), "degenerada": True}
    normalizado = np.clip((datos - p50) / (p99 - p50), 0.0, 1.0)
    normalizado = np.where(np.isfinite(normalizado), normalizado, 0.0)
    return normalizado, {"p50": round(p50, 6), "p99": round(p99, 6), "degenerada": False}
