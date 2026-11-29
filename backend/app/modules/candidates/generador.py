"""Generación de candidatos a partir de la curva de puntuación (sección 8.2 del diseño). Funciones puras.

Ningún rechazo borra nada: cada intervalo descartado vuelve con su motivo, para poder revisarlo (D-068).
Los picos se buscan sin umbral: la puntuación del evento (D-072) decide si pasan `umbral_minimo`.
La evaluación de cada intervalo (diversidad, puertas, puntuación) llega como función, así este módulo no
depende de cómo se calcula.
"""

from collections.abc import Callable
from dataclasses import dataclass

import numpy as np

from app.modules.scoring.puertas import Evaluacion
from app.modules.scoring.puntuacion import DISTANCIA_MINIMA_PICOS_S, PISO_PICOS
from app.perfiles.modelo import Niveles, Perfil

MOTIVO_UMBRAL = "umbral_minimo"
MOTIVO_REDUNDANTE = "redundante"
MOTIVO_SEPARACION = "separacion"
MOTIVO_LIMITE = "limite_maximo"
FRACCION_REDUNDANCIA = 0.30
FRACCION_EXPANSION = 0.5
RETROCESO_INICIO_S = 3

FRASES_CONTRIBUCION = {
    "contraste_audio": "audio por encima de su entorno",
    "salto_audio": "subida brusca de volumen",
    "movimiento_relativo": "movimiento alto frente a su entorno",
    "episodios_escena": "cambio de escena al inicio",
    "cambio_brillo": "variación de iluminación",
    "contraste_tras_silencio": "audio tras una pausa",
}


@dataclass(frozen=True)
class Candidato:
    evaluacion: Evaluacion
    nivel: str
    razon: str


@dataclass(frozen=True)
class Rechazado:
    inicio_s: int
    fin_s: int
    motivo: str
    evaluacion: Evaluacion | None


def picos(curva: np.ndarray, umbral: float) -> list[int]:
    """Máximos locales por encima del umbral, de mayor a menor valor, separados al menos 10 s."""
    n = len(curva)
    locales = [
        i
        for i in range(n)
        if curva[i] >= umbral
        and (i == 0 or curva[i] >= curva[i - 1])
        and (i == n - 1 or curva[i] > curva[i + 1])
    ]
    elegidos: list[int] = []
    for i in sorted(locales, key=lambda j: (-curva[j], j)):
        if all(abs(i - j) >= DISTANCIA_MINIMA_PICOS_S for j in elegidos):
            elegidos.append(i)
    return elegidos


def nucleo_de(curva: np.ndarray, pico: int, desde: int, hasta: int) -> tuple[int, int]:
    """Núcleo [inicio, fin) del evento: segundos contiguos al pico con curva mayor o igual que la mitad del pico.

    `desde` y `hasta` acotan el núcleo para que no invada el de un pico vecino (D-072).
    """
    umbral_relativo = FRACCION_EXPANSION * curva[pico]
    a = pico
    while a > desde and curva[a - 1] >= umbral_relativo:
        a -= 1
    b = pico + 1
    while b < hasta and curva[b] >= umbral_relativo:
        b += 1
    return a, b


def limites_de_nucleos(curva: np.ndarray, elegidos: list[int]) -> dict[int, tuple[int, int]]:
    """Límites [desde, hasta) del núcleo de cada pico: el valle entre picos vecinos reparte los segundos.

    El valle es el segundo de menor valor entre dos picos (el primero si hay empate). Pertenece al pico de la
    izquierda; el de la derecha empieza en el segundo siguiente. Los núcleos nunca comparten un segundo.
    """
    ordenados = sorted(elegidos)
    valles = []
    for izquierda, derecha in zip(ordenados, ordenados[1:]):
        valle = izquierda + int(np.argmin(curva[izquierda : derecha + 1]))
        valles.append(min(valle, derecha - 1))
    limites = {}
    for i, pico in enumerate(ordenados):
        desde = 0 if i == 0 else valles[i - 1] + 1
        hasta = len(curva) if i == len(ordenados) - 1 else valles[i] + 1
        limites[pico] = (desde, hasta)
    return limites


def expandir(curva: np.ndarray, pico: int, perfil: Perfil) -> tuple[int, int]:
    """Intervalo de salida [inicio, fin) alrededor del pico: su núcleo, más el contexto del perfil, ajustado a
    la duración permitida. No interviene en la puntuación del evento (D-072)."""
    n = len(curva)
    a, b = nucleo_de(curva, pico, 0, n)
    a = max(0, a - round(perfil.contexto.antes_s))
    b = min(n, b + round(perfil.contexto.despues_s))
    minima = round(perfil.duracion_clip.minima_s)
    maxima = round(perfil.duracion_clip.maxima_s)
    if b - a > maxima:
        a = max(a, pico - maxima // 2)
        b = min(b, a + maxima)
    if b - a < minima:
        a = max(0, min(a, pico - minima // 2))
        b = min(n, max(b, a + minima))
        if b - a < minima:
            a = max(0, b - minima)
    return a, b

def ajustar_inicio(inicio: int, pausa: np.ndarray) -> int:
    """Retrocede el inicio hasta 3 s para caer en un segundo de pausa, si lo hay."""
    for desplazamiento in range(RETROCESO_INICIO_S + 1):
        i = inicio - desplazamiento
        if i >= 0 and pausa[i]:
            return i
    return inicio


def nivel_de(puntuacion: float, niveles: Niveles) -> str:
    if puntuacion >= niveles.alta:
        return "alta"
    if puntuacion >= niveles.media:
        return "media"
    return "baja"


def razon_de(evaluacion: Evaluacion) -> str:
    principales = sorted(
        ((clave, valor) for clave, valor in evaluacion.desglose.items() if valor > 0),
        key=lambda par: -par[1],
    )[:2]
    partes = [FRASES_CONTRIBUCION[clave] for clave, _ in principales]
    texto = "; ".join(partes) if partes else "sin contribución relevante"
    return f"{texto}. Puntuación {evaluacion.puntuacion:.1f}."


def _conflicto(evaluacion: Evaluacion, aceptados: list[Evaluacion], separacion_minima_s: float) -> str | None:
    for otro in aceptados:
        solape = min(evaluacion.fin_s, otro.fin_s) - max(evaluacion.inicio_s, otro.inicio_s)
        if solape > 0:
            mas_corto = min(evaluacion.fin_s - evaluacion.inicio_s, otro.fin_s - otro.inicio_s)
            return MOTIVO_REDUNDANTE if solape > FRACCION_REDUNDANCIA * mas_corto else MOTIVO_SEPARACION
        distancia = max(evaluacion.inicio_s, otro.inicio_s) - min(evaluacion.fin_s, otro.fin_s)
        if distancia < separacion_minima_s:
            return MOTIVO_SEPARACION
    return None


def generar(
    curva_suave: np.ndarray,
    evaluar: Callable[[int, int, tuple[int, int]], Evaluacion],
    pausa: np.ndarray,
    perfil: Perfil,
) -> tuple[list[Candidato], list[Rechazado]]:
    if len(curva_suave) == 0:
        return [], []
    rechazados: list[Rechazado] = []
    evaluados: list[Evaluacion] = []
    elegidos = picos(curva_suave, PISO_PICOS)
    limites = limites_de_nucleos(curva_suave, elegidos)
    for pico in elegidos:
        a, b = expandir(curva_suave, pico, perfil)
        a = ajustar_inicio(a, pausa)
        evaluacion = evaluar(a, b, nucleo_de(curva_suave, pico, *limites[pico]))
        if evaluacion.motivos_rechazo:
            rechazados.append(Rechazado(a, b, evaluacion.motivos_rechazo[0], evaluacion))
        elif evaluacion.puntuacion < perfil.umbral_minimo:
            rechazados.append(Rechazado(a, b, MOTIVO_UMBRAL, evaluacion))
        else:
            evaluados.append(evaluacion)

    evaluados.sort(key=lambda e: (-e.puntuacion, e.inicio_s))
    aceptados: list[Evaluacion] = []
    for evaluacion in evaluados:
        motivo = _conflicto(evaluacion, aceptados, perfil.separacion_minima_s)
        if motivo is None and len(aceptados) >= perfil.maximo_candidatos:
            motivo = MOTIVO_LIMITE
        if motivo is not None:
            rechazados.append(Rechazado(evaluacion.inicio_s, evaluacion.fin_s, motivo, evaluacion))
            continue
        aceptados.append(evaluacion)

    propuestos = [
        Candidato(e, nivel_de(e.puntuacion, perfil.niveles), razon_de(e)) for e in aceptados
    ]
    return propuestos, rechazados
