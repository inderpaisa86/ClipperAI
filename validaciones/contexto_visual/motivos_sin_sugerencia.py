"""Por qué no hay sugerencia en los candidatos con advertencia (copia aislada de Warzone2). Solo lectura."""

import os
import sys
from pathlib import Path

sys.path.insert(0, r"C:\Jose\ClipperAI\backend")
from app.db.conexion import conectar  # noqa: E402
from app.modules.candidates import service as candidatos  # noqa: E402
from app.modules.contexto_visual import service  # noqa: E402

conexion = conectar(Path(os.environ["KIROCREW_SCRATCH"]) / "ctx_warzone2" / "clipperai.db")
for cid in (45, 41, 32, 38, 42):
    r = service.de_candidato(conexion, cid)
    d = candidatos.detalle_candidato(conexion, cid)
    print(cid, "clip", r["inicio_ms"] // 1000, r["fin_ms"] // 1000, "protegido", service._protegido(d), "segundos", d["segundos_evento"])
    print("   tramos", [(i["inicio_ms"] // 1000, i["fin_ms"] // 1000, i["categoria"], i["confianza"]) for i in r["intervalos"]])
    print("   sin_sugerencia", r["sin_sugerencia"])
