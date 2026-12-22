"""Crea estados variados en la COPIA aislada de Warzone2 (w2_biblio en el scratch) usando la API real por el proxy.

No toca la base principal ni el entorno aislado original. Pasos:
1. Descarta los candidatos 5 y 35, y acepta el 6 (aceptado sin exportar ni texto).
2. Añade una transcripción sintética con confianza alta en 120-150 s (candidato 34), para que tenga SRT.
3. Edita a mano el texto del candidato 2.
4. Crea un ZIP nuevo (con metadatos) y espera a que termine.
5. Ajusta los límites del candidato 4 después del ZIP: su exportación y su paquete pasan a "requiere atención".
"""

import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, r"C:\Jose\ClipperAI\backend")

from app.db.conexion import conectar  # noqa: E402
from tests import ayudas_transcripcion  # noqa: E402

DATOS = Path(os.environ["KIROCREW_SCRATCH"]) / "w2_biblio"
BASE = "http://127.0.0.1:3000/api/backend/"


def api(metodo: str, ruta: str, cuerpo: dict | None = None):
    datos = None if cuerpo is None else json.dumps(cuerpo).encode()
    peticion = urllib.request.Request(
        BASE + ruta, data=datos, method=metodo,
        headers={"Origin": "http://127.0.0.1:3000", "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(peticion, timeout=120) as r:
            return json.loads(r.read() or b"null")
    except urllib.error.HTTPError as e:
        raise SystemExit(f"{metodo} {ruta} -> {e.code} {e.read()[:200]!r}") from None


assert "scratch" in str(DATOS).lower(), "Solo se trabaja sobre la copia del scratch."
for cid, decision, esperado in ((5, "descartado", "pendiente"), (35, "descartado", "pendiente"), (6, "aceptado", "pendiente")):
    r = api("POST", f"candidatos/{cid}/revisiones", {"decision": decision, "estado_esperado": esperado})
    print("revision", cid, r["candidato"]["estado_revision"])

conexion = conectar(DATOS / "clipperai.db")
try:
    ya = conexion.execute("SELECT COUNT(*) FROM transcripciones WHERE inicio_ms = 120000").fetchone()[0]
    if not ya:
        palabras, t = [], 123000
        frase = "¿Dónde está el resto del equipo ahora mismo? Cubran la puerta del fondo.".split()
        for w in frase:
            palabras.append((t, t + 400, w, 0.95))
            t += 500
        segmentos = ((123000, t, " ".join(frase), -0.2, 0.02),)
        print("transcripcion sintetica", ayudas_transcripcion.insertar(conexion, 1, 120000, 150000, segmentos, tuple(palabras)))
finally:
    conexion.close()

v = api("POST", "candidatos/2/contenido/ediciones", {"titulo": "Entrada al edificio", "descripcion": "Texto escrito a mano.", "hashtags": ["warzone"]})
print("contenido manual 2 -> version", v["numero"])

p = api("POST", "videos/1/paquetes", {"candidato_ids": None})
while True:
    x = api("GET", f"paquetes/{p['id']}")
    if x["estado"] in ("completado", "fallido", "cancelado"):
        break
    time.sleep(2)
print("paquete", x["id"], x["estado"], x.get("error"))

ajuste = api("GET", "candidatos/4/ajuste")
r = api("POST", "candidatos/4/ajustes", {"inicio_ms": 2052000, "fin_ms": 2070000, "numero_esperado": ajuste["numero"]})
print("ajuste 4", r["inicio_ms"], r["fin_ms"], "numero", r["numero"])
