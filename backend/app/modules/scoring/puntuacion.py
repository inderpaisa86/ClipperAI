"""Puntuación por segundo, por intervalo y por evento (sección 5 del diseño, D-072). Funciones puras.

S(s) = 100 · Σ w_k,efectivo · f_k(s). La puntuación de un intervalo es la suma de sus contribuciones, que
coincide con la media de S sobre el intervalo. La puntuación de un evento es la media de los 5 segundos más
altos de S dentro de su núcleo. En ambos casos el desglose suma exactamente la puntuación.
"""

import numpy as np

# Versión del código de cálculo. Sube cuando cambia una regla, no la configuración de un perfil (D-067).
ALGORITMO_VERSION = "1.1.0"
VENTANA_SUAVIZADO_S = 5
DISTANCIA_MINIMA_PICOS_S = 10
# Segundos que forman la puntuación de un evento (D-072).
SEGUNDOS_EVENTO = 5
# Los picos se buscan sin umbral editorial: solo se descarta una curva nula (D-072).
PISO_PICOS = 1e-6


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


def segundos_del_evento(curva: np.ndarray, inicio_s: int, fin_s: int, k: int = SEGUNDOS_EVENTO) -> tuple[int, ...]:
    """Los k segundos de mayor valor de la curva bruta dentro del núcleo [inicio_s, fin_s) (D-072).

    En un empate gana el segundo más temprano. Si el núcleo tiene menos de k segundos, devuelve todos.
    El resultado va en orden cronológico.
    """
    if not 0 <= inicio_s < fin_s <= len(curva):
        raise ValueError("El núcleo debe ser no vacío y estar dentro de la curva.")
    orden = np.argsort(-curva[inicio_s:fin_s], kind="stable")[:k]
    return tuple(sorted(inicio_s + int(i) for i in orden))


def puntuacion_evento(curva: np.ndarray, segundos: tuple[int, ...], k: int = SEGUNDOS_EVENTO) -> float:
    """Suma de la curva en los segundos del evento entre k. Los segundos que faltan cuentan como 0 (D-072)."""
    return float(sum(curva[s] for s in segundos)) / k


def desglose_evento(
    normalizadas: dict[str, np.ndarray],
    efectivos: dict[str, float],
    segundos: tuple[int, ...],
    k: int = SEGUNDOS_EVENTO,
) -> dict[str, float]:
    """Contribución de cada característica a la puntuación del evento. La suma es la puntuación."""
    return {
        clave: 100.0 * peso * float(sum(normalizadas[clave][s] for s in segundos)) / k
        for clave, peso in efectivos.items()
    }


def desglose_intervalo(
    normalizadas: dict[str, np.ndarray], efectivos: dict[str, float], inicio_s: int, fin_s: int
) -> dict[str, float]:
    """Contribución de cada característica al intervalo [inicio_s, fin_s). La suma es la puntuación."""
    return {
        clave: 100.0 * peso * float(np.mean(normalizadas[clave][inicio_s:fin_s]))
        for clave, peso in efectivos.items()
    }
