"""Huella lógica de una generación (D-073). Funciones puras.

`archivo_sha256` prueba que los bytes del archivo no cambiaron. La huella lógica prueba que dos generaciones
tienen el mismo contenido que define el resultado: perfil, entradas, normalización, curvas y candidatos.
Excluye los identificadores volátiles (generación, video, trabajo, filas de análisis), las fechas y las rutas.
Todo flotante se redondea a seis decimales antes de serializar, para que diferencias mínimas de coma flotante
entre plataformas no cambien la huella.
"""

import hashlib
import math
from typing import Any

import numpy as np

from app.perfiles.modelo import canonico

DECIMALES = 6


def redondear(valor: Any) -> Any:
    """Copia del valor con todo flotante redondeado a seis decimales. Los no finitos pasan a None."""
    if isinstance(valor, dict):
        return {str(clave): redondear(v) for clave, v in valor.items()}
    if isinstance(valor, (list, tuple)):
        return [redondear(v) for v in valor]
    if isinstance(valor, np.ndarray):
        return [redondear(v) for v in valor.tolist()]
    if isinstance(valor, np.generic):
        valor = valor.item()
    if isinstance(valor, bool) or valor is None or isinstance(valor, (int, str)):
        return valor
    if isinstance(valor, float):
        if not math.isfinite(valor):
            return None
        return round(valor, DECIMALES) + 0.0  # `+ 0.0` convierte -0.0 en 0.0.
    raise TypeError(f"Tipo no admitido en la huella lógica: {type(valor).__name__}")


def contenido_logico(
    *,
    algoritmo_version: str,
    agregacion: dict[str, Any],
    perfil: dict[str, Any],
    entradas_digest: str,
    pesos_efectivos: dict[str, float],
    normalizacion: dict[str, Any],
    duracion_s: int,
    puntuacion_bruta: Any,
    puntuacion_suavizada: Any,
    candidatos: list[dict[str, Any]],
    rechazos: dict[str, Any],
) -> dict[str, Any]:
    """Objeto canónico sobre el que se calcula la huella. Los candidatos se ordenan por posición."""
    ordenados = sorted(
        candidatos,
        key=lambda c: (c["origen"], c["inicio_ms"], c["fin_ms"], c["nucleo_inicio_ms"], c["nucleo_fin_ms"]),
    )
    return {
        "algoritmo_version": algoritmo_version,
        "agregacion": agregacion,
        "perfil": perfil,
        "entradas_digest": entradas_digest,
        "pesos_efectivos": pesos_efectivos,
        "normalizacion": normalizacion,
        "duracion_s": duracion_s,
        "puntuacion_bruta": puntuacion_bruta,
        "puntuacion_suavizada": puntuacion_suavizada,
        "candidatos": ordenados,
        "rechazos": rechazos,
    }


def calcular(contenido: dict[str, Any]) -> str:
    """SHA-256 del JSON canónico del contenido, con los flotantes redondeados a seis decimales."""
    return hashlib.sha256(canonico(redondear(contenido)).encode("utf-8")).hexdigest()
