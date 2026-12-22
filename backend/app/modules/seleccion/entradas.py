"""Arma la entrada del selector (D-104) con datos que la biblioteca ya cargó. Solo lee; no decodifica nada.

La única consulta nueva es el texto con confianza de la transcripción, y solo para los candidatos cuyo intervalo
tiene texto suficiente (el estado ya lo calcula `contenido.estado_de_candidatos`).
"""

import sqlite3
from typing import Any

from app.modules.contenido import service as contenido
from app.modules.seleccion import criterios


def puestos_por_generacion(lista: list[dict[str, Any]]) -> dict[int, tuple[int, int]]:
    """(puesto, total) de cada candidato dentro de su generación, por puntuación original."""
    por_generacion: dict[int, list[dict[str, Any]]] = {}
    for c in lista:
        por_generacion.setdefault(c["generacion_id"], []).append(c)
    salida = {}
    for grupo in por_generacion.values():
        ordenados = sorted(grupo, key=lambda c: (-c["puntuacion"], c["id"]))
        for puesto, c in enumerate(ordenados, start=1):
            salida[c["id"]] = (puesto, len(ordenados))
    return salida


def transcripcion_del_clip(conexion: sqlite3.Connection, video_id: int, c: dict[str, Any]) -> dict[str, Any] | None:
    estado = c.get("transcripcion")
    if estado is None or not estado.get("disponible"):
        return None
    if not estado.get("texto_suficiente"):
        return {"disponible": True, "palabras_fiables": 0, "dudosa": False, "repeticiones": False}
    limites = c["limites"]
    texto = contenido._transcripcion_del_clip(
        conexion, {"video_id": video_id, "inicio_ms": limites["inicio_ms"], "fin_ms": limites["fin_ms"]}
    )
    if texto is None:
        return None
    fiables = len(" ".join(texto.grupos_fiables()).split()) if texto.tiene_confianza else 0
    return {
        "disponible": True,
        "palabras_fiables": fiables,
        "dudosa": fiables < criterios.PALABRAS_FIABLES_MINIMAS,
        "repeticiones": texto.hay_repeticiones,
    }


def entrada(
    c: dict[str, Any], puesto: tuple[int, int], contexto: dict[str, Any] | None, transcripcion: dict[str, Any] | None
) -> criterios.Entrada:
    limites = c["limites"]
    nucleo = (
        (c["nucleo_inicio_ms"], c["nucleo_fin_ms"])
        if c["nucleo_inicio_ms"] is not None and c["nucleo_fin_ms"] is not None
        else (limites["inicio_ms"], limites["fin_ms"])
    )
    return criterios.Entrada(
        id=c["id"],
        puntuacion=float(c["puntuacion"]),
        nivel=c["nivel"],
        puesto=puesto[0],
        total_generacion=puesto[1],
        desglose={k: float(v) for k, v in (c["desglose"] or {}).items()},
        segundos_evento=[int(s) for s in (c["segundos_evento"] or [])],
        inicio_ms=limites["inicio_ms"],
        fin_ms=limites["fin_ms"],
        nucleo=nucleo,
        estado_revision=c["estado_revision"],
        contexto=contexto,
        tiene_hud=bool(contexto and contexto.get("tiene_hud")),
        transcripcion=transcripcion,
    )
