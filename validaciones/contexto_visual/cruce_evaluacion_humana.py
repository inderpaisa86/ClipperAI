"""Cruce del contexto visual de Warzone (real) con los 30 fragmentos de la evaluación humana del 2026-12-14. Solo lectura.

Para cada fragmento M01-M30 se calcula la composición de contexto en [inicio_s, fin_s] con los intervalos de
resultados_warzone.json y se imprime junto a la descripción visual de la auditoría y la etiqueta del evaluador 1.
Salida: cruce_evaluacion_humana.csv en esta carpeta.
"""

import csv
import json
from pathlib import Path

AQUI = Path(__file__).resolve().parent
BASE = Path(r"C:\Jose\ClipperAI\data\auditoria_calidad_warzone\evaluacion_humana")
intervalos = json.loads((AQUI / "resultados_warzone.json").read_text(encoding="utf-8"))["intervalos"]
with open(BASE / "muestra_metadatos.csv", encoding="utf-8-sig") as f:
    muestra = {r["muestra_id"]: r for r in csv.DictReader(f)}
with open(BASE / "respuestas" / "analisis" / "cruce_E1_con_scoring.csv", encoding="utf-8-sig") as f:
    etiquetas = {r["fragmento_id"]: r for r in csv.DictReader(f)}

filas = []
for mid, m in sorted(muestra.items()):
    a, b = int(m["inicio_s"]) * 1000, int(m["fin_s"]) * 1000
    comp: dict[str, int] = {}
    for i in intervalos:
        solape = min(b, i["fin_ms"]) - max(a, i["inicio_ms"])
        if solape > 0:
            comp[i["categoria"]] = comp.get(i["categoria"], 0) + solape
    total = max(1, b - a)
    texto = ", ".join(f"{k} {round(100 * v / total)} %" for k, v in sorted(comp.items(), key=lambda kv: -kv[1]))
    e = etiquetas.get(mid, {})
    filas.append({
        "fragmento": mid, "inicio": m["inicio"], "fin": m["fin"], "contexto": texto,
        "descripcion_auditoria": m["motivo_inclusion"], "etiqueta_E1": e.get("etiqueta_E1", ""), "tipo_E1": e.get("tipo_E1", ""),
    })
    print(f"{mid} {m['inicio']}-{m['fin']} | {texto} | {m['motivo_inclusion'][:90]} | E1: {e.get('etiqueta_E1', '')} / {e.get('tipo_E1', '')}")
with open(AQUI / "cruce_evaluacion_humana.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(filas[0]))
    w.writeheader()
    w.writerows(filas)
