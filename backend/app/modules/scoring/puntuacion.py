"""Puntuación por segundo y por intervalo (sección 5 del diseño). Funciones puras.

S(s) = 100 · Σ w_k,efectivo · f_k(s). La puntuación de un intervalo es la suma de sus contribuciones, que
coincide con la media de S sobre el intervalo. Así el desglose suma exactamente la puntuación.
"""

import numpy as np

# Versión del código de cálculo. Sube cuando cambia una regla, no la configuración de un perfil (D-067).
ALGORITMO_VERSION = "1.0.0"
VENTANA_SUAVIZADO_S = 5
DISTANCIA_MINIMA_PICOS_S = 10


def pesos_efectivos(pesos: dict[str, float], activas: list[str] | tuple[str, ...]) -> dict[str, float]:
    """Renormaliza los pesos sobre las características activas. Sin transcripción, suman 1 sin las inactivas."""
    total = sum(pesos[k] for k in activas)
    if total <= 0:
        raise ValueError("Ninguna característica activa tiene peso positivo.")
    return {k: pesos[k] / total for k in activas}


def puntuacion_por_segundo(normalizadas: dict[str, np.ndarray], efectivos: dict[str, float]) -> np.ndarray:
    n = len(next(iter(normalizadas.values())))
    total = np.zeros(n)
    for clave, peso in efectivos.items():
        total += peso * normalizadas[clave]
    return 100.0 * total


def suavizar(serie: np.ndarray, ventana_s: int = VENTANA_SUAVIZADO_S) -> np.ndarray:
    """Media móvil centrada, sin desbordar en los bordes."""
    if len(serie) == 0:
        return serie.copy()
    nucleo = np.ones(ventana_s)
    sumas = np.convolve(serie, nucleo, mode="same")
    cuentas = np.convolve(np.ones(len(serie)), nucleo, mode="same")
    return sumas / cuentas


def desglose_intervalo(
    normalizadas: dict[str, np.ndarray], efectivos: dict[str, float], inicio_s: int, fin_s: int
) -> dict[str, float]:
    """Contribución de cada característica al intervalo [inicio_s, fin_s). La suma es la puntuación."""
    return {
        clave: 100.0 * peso * float(np.mean(normalizadas[clave][inicio_s:fin_s]))
        for clave, peso in efectivos.items()
    }
