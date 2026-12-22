"""Selección diversa de clips recomendados (D-104). Función pura sobre candidatos ya evaluados.

Recorre los candidatos de mejor a peor. Un candidato entra si es "muy prometedor" o "prometedor", no está descartado,
no coincide con uno ya elegido (solape o menos de `separacion_ms` entre ellos) y su tramo del video no tiene ya
`maximo_por_tramo` elegidos. Los que coinciden con un elegido quedan como alternativas de ese elegido: no se borran.
Nunca se completa la lista con candidatos de menor categoría solo para llegar a un número.
"""

from dataclasses import dataclass
from typing import Any

from app.modules.seleccion.criterios import ORDEN_CATEGORIA

ELEGIBLES = ("muy_prometedor", "prometedor")


@dataclass(frozen=True)
class Configuracion:
    maximo: int = 10
    minimo_deseado: int = 5
    separacion_ms: int = 20_000
    tramo_ms: int = 600_000
    maximo_por_tramo: int = 3

    def __post_init__(self) -> None:
        if not 1 <= self.maximo <= 50:
            raise ValueError("El máximo debe estar entre 1 y 50.")
        if self.separacion_ms < 0 or self.tramo_ms <= 0 or self.maximo_por_tramo < 1:
            raise ValueError("Parámetros de diversidad no válidos.")


def clave_orden(clip: dict[str, Any]) -> tuple:
    r = clip["recomendacion"]
    return (ORDEN_CATEGORIA[r["categoria"]], -r["indice"], -clip["puntuacion"], clip["id"])


def _relacion(a: dict[str, Any], b: dict[str, Any], separacion_ms: int) -> str | None:
    """'mismo_momento' si se solapan la mitad o más del más corto; 'cercano' si se solapan menos o están a menos de
    `separacion_ms`; None si están separados."""
    if a["video_id"] != b["video_id"]:
        return None
    ai, af = a["limites"]["inicio_ms"], a["limites"]["fin_ms"]
    bi, bf = b["limites"]["inicio_ms"], b["limites"]["fin_ms"]
    solape = min(af, bf) - max(ai, bi)
    if solape >= 0.5 * min(af - ai, bf - bi):
        return "mismo_momento"
    if solape > 0 or max(ai, bi) - min(af, bf) < separacion_ms:
        return "cercano"
    return None


def _comparar(mejor: dict[str, Any], otro: dict[str, Any]) -> str:
    """Por qué `mejor` aparece por encima de `otro`, con datos de las dos evaluaciones."""
    rm, ro = mejor["recomendacion"], otro["recomendacion"]
    motivos = []
    if ORDEN_CATEGORIA[rm["categoria"]] < ORDEN_CATEGORIA[ro["categoria"]]:
        motivos.append("tiene una categoría mejor")
    if rm["indice"] > ro["indice"]:
        motivos.append(f"su índice es mayor ({rm['indice']} frente a {ro['indice']})")
    gm, go = (mejor.get("contexto") or {}).get("fraccion_gameplay"), (otro.get("contexto") or {}).get("fraccion_gameplay")
    if gm is not None and go is not None and gm - go >= 0.1:
        motivos.append(f"tiene más gameplay ({round(gm * 100)} % frente a {round(go * 100)} %)")
    if len(rm["advertencias"]) < len(ro["advertencias"]):
        motivos.append(f"tiene menos advertencias ({len(rm['advertencias'])} frente a {len(ro['advertencias'])})")
    if not motivos and mejor["puntuacion"] > otro["puntuacion"]:
        motivos.append(f"empatan en la evaluación y su puntuación original es mayor ({mejor['puntuacion']:.1f} frente a {otro['puntuacion']:.1f})")
    return f"Por encima de #{otro['id']}: " + ("; ".join(motivos) if motivos else "empate; se ordena por identificador") + "."


def seleccionar(clips: list[dict[str, Any]], config: Configuracion) -> dict[str, Any]:
    ordenados = sorted(clips, key=clave_orden)
    elegidos: list[dict[str, Any]] = []
    alternativas: dict[int, list[dict[str, Any]]] = {}
    fuera_por_tramo: list[int] = []
    for clip in ordenados:
        r = clip["recomendacion"]
        if r["categoria"] not in ELEGIBLES or clip["estado_revision"] == "descartado":
            continue
        coincide = next(((e, rel) for e in elegidos if (rel := _relacion(e, clip, config.separacion_ms))), None)
        if coincide is not None:
            elegido, rel = coincide
            alternativas.setdefault(elegido["id"], []).append({
                "id": clip["id"],
                "relacion": rel,
                "categoria": r["categoria"],
                "indice": r["indice"],
                "motivo": ("Mismo momento que" if rel == "mismo_momento" else "Muy cerca de") + f" #{elegido['id']}, que está mejor valorado.",
            })
            continue
        if len(elegidos) >= config.maximo:
            continue
        tramo = clip["limites"]["inicio_ms"] // config.tramo_ms
        if sum(1 for e in elegidos if e["video_id"] == clip["video_id"] and e["limites"]["inicio_ms"] // config.tramo_ms == tramo) >= config.maximo_por_tramo:
            fuera_por_tramo.append(clip["id"])
            continue
        elegidos.append(clip)

    seleccion = []
    for puesto, clip in enumerate(elegidos, start=1):
        siguiente = elegidos[puesto] if puesto < len(elegidos) else None
        seleccion.append({
            "puesto": puesto,
            "id": clip["id"],
            "comparacion": _comparar(clip, siguiente) if siguiente is not None else None,
            "alternativas": alternativas.get(clip["id"], []),
        })
    para_revisar = [c["id"] for c in ordenados if c["recomendacion"]["categoria"] == "requiere_revision" and c["estado_revision"] != "descartado"]
    aviso = None
    if len(seleccion) < config.minimo_deseado:
        aviso = (
            f"Solo {len(seleccion)} {'clip cumple' if len(seleccion) == 1 else 'clips cumplen'} los criterios para "
            "recomendarse. No se completa la lista con candidatos de menor calidad."
        )
    return {
        "seleccion": seleccion,
        "para_revisar": para_revisar,
        "fuera_por_tramo": fuera_por_tramo,
        "aviso": aviso,
        "configuracion": config.__dict__,
    }
