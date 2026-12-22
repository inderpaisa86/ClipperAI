"""Validación con videos REALES (Warzone2 y Warzone) del análisis de contexto visual (D-103).

Copia la base de cada entorno aislado a la carpeta temporal de la sesión ($KIROCREW_SCRATCH), aplica la migración 0015
a la COPIA, encola el análisis por el servicio real y lo ejecuta con el mismo camino que el worker (`jobs.ejecutar`).
El video original solo se lee. No toca `data/clipperai.db` ni las bases aisladas originales.

Salida: resultados_<nombre>.json en esta carpeta (resumen, tiempos, memoria, intervalos y relación con cada candidato
propuesto), y una comprobación de que ningún candidato, ajuste ni generación cambió.
Uso: python validar_videos_reales.py <nombre> <carpeta de datos aislada> [video_id]
"""

import ctypes
import ctypes.wintypes
import hashlib
import json
import os
import shutil
import sys
import time
from pathlib import Path

sys.path.insert(0, r"C:\Jose\ClipperAI\backend")

from app import composicion  # noqa: E402
from app.db.conexion import conectar  # noqa: E402
from app.db.migraciones import aplicar_migraciones  # noqa: E402
from app.jobs import service as trabajos  # noqa: E402
from app.jobs.ejecutar import ejecutar  # noqa: E402
from app.modules.contexto_visual import service  # noqa: E402

SALIDA = Path(__file__).resolve().parent


class _Memoria(ctypes.Structure):
    _fields_ = [
        ("cb", ctypes.wintypes.DWORD), ("PageFaultCount", ctypes.wintypes.DWORD),
        ("PeakWorkingSetSize", ctypes.c_size_t), ("WorkingSetSize", ctypes.c_size_t),
        ("QuotaPeakPagedPoolUsage", ctypes.c_size_t), ("QuotaPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t), ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
        ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t),
    ]


def memoria_mb() -> tuple[float, float]:
    m = _Memoria()
    m.cb = ctypes.sizeof(m)
    # En 64 bits el seudoidentificador del proceso es -1 y hay que declarar los tipos para no truncarlo.
    obtener = ctypes.windll.psapi.GetProcessMemoryInfo
    obtener.argtypes = [ctypes.wintypes.HANDLE, ctypes.POINTER(_Memoria), ctypes.wintypes.DWORD]
    obtener.restype = ctypes.wintypes.BOOL
    actual = ctypes.windll.kernel32.GetCurrentProcess
    actual.restype = ctypes.wintypes.HANDLE
    if not obtener(actual(), ctypes.byref(m), m.cb):
        raise OSError("GetProcessMemoryInfo falló")
    return m.WorkingSetSize / 1e6, m.PeakWorkingSetSize / 1e6


def huella(conexion) -> str:
    """Huella de todo lo que el análisis no debe tocar."""
    h = hashlib.sha256()
    for tabla in ("candidatos", "ajustes_clip", "generaciones", "senales", "revisiones", "contenidos_clip"):
        for fila in conexion.execute(f"SELECT * FROM {tabla} ORDER BY id"):
            h.update(repr(tuple(fila)).encode())
    return h.hexdigest()


def hms(ms: int) -> str:
    s = ms // 1000
    return f"{s // 3600}:{s // 60 % 60:02d}:{s % 60:02d}"


def main() -> None:
    nombre, origen = sys.argv[1], Path(sys.argv[2])
    video_id = int(sys.argv[3]) if len(sys.argv) > 3 else 1
    # `reusar`: recalcula solo la relación con los candidatos sobre el análisis ya guardado en la copia (sin FFmpeg).
    reusar = len(sys.argv) > 4 and sys.argv[4] == "reusar"
    copia = Path(os.environ["KIROCREW_SCRATCH"]) / f"ctx_{nombre}"
    copia.mkdir(parents=True, exist_ok=True)
    if not reusar:
        shutil.copy2(origen / "clipperai.db", copia / "clipperai.db")
    composicion.registrar()
    conexion = conectar(copia / "clipperai.db")
    aplicar_migraciones(conexion)
    if reusar:
        anterior = json.loads((SALIDA / f"resultados_{nombre}.json").read_text(encoding="utf-8"))
        escribir(
            conexion, nombre, video_id, anterior["tiempo_total_trabajo_s"], anterior["memoria_proceso_mb"],
            anterior["datos_no_modificados"],
        )
        return
    antes = huella(conexion)
    # La copia puede traer trabajos antiguos en cola: se cancelan EN LA COPIA para que se ejecute solo este análisis.
    for (pendiente,) in conexion.execute("SELECT id FROM trabajos WHERE estado = 'en_cola'").fetchall():
        trabajos.cancelar(conexion, int(pendiente))

    pedido = service.solicitar(conexion, video_id)
    token = f"validacion-{nombre}-{trabajos.ahora_iso()}"
    trabajo = trabajos.reclamar_siguiente(conexion, token)
    assert trabajo == pedido["trabajo_id"], (trabajo, pedido)
    base_mb, _ = memoria_mb()
    inicio = time.perf_counter()
    codigo = ejecutar(trabajo, token, copia / "clipperai.db", copia / "work" / str(trabajo), 5.0)
    segundos = time.perf_counter() - inicio
    actual_mb, pico_mb = memoria_mb()
    assert codigo == 0, f"El trabajo terminó con código {codigo}"

    memoria = {"antes": round(base_mb, 1), "despues": round(actual_mb, 1), "pico": round(pico_mb, 1)}
    escribir(conexion, nombre, video_id, round(segundos, 1), memoria, antes == huella(conexion))


def escribir(conexion, nombre: str, video_id: int, segundos: float, memoria: dict, sin_cambios: bool) -> None:
    datos = service.de_video(conexion, video_id)
    assert datos["disponible"], datos["ultimo"]
    candidatos = [dict(f) for f in conexion.execute(
        "SELECT id, inicio_ms, fin_ms, estado_revision FROM candidatos WHERE video_id = ? AND origen = 'propuesto' ORDER BY inicio_ms",
        (video_id,),
    )]
    relaciones = []
    for c in candidatos:
        r = service.de_candidato(conexion, c["id"])
        relaciones.append({
            "candidato_id": c["id"],
            "intervalo": f"{hms(c['inicio_ms'])}-{hms(c['fin_ms'])}",
            "predominante": r["predominante"],
            "fraccion_gameplay": r["fraccion_gameplay"],
            "confianza": r["confianza"],
            "advertencias": [a["texto"] for a in r["advertencias"]],
            "sugerencias": [
                {"lado": s["lado"], "nuevo": hms(s["inicio_ms"] if s["lado"] == "inicio" else s["fin_ms"]), "confianza": s["confianza"], "titulo": s["titulo"]}
                for s in r["sugerencias"]
            ],
        })
    salida = {
        "video": nombre,
        "video_id": video_id,
        "resumen": datos["resumen"],
        "tiempo_total_trabajo_s": segundos,
        "memoria_proceso_mb": memoria,
        "datos_no_modificados": sin_cambios,
        "intervalos": [{**i, "inicio": hms(i["inicio_ms"]), "fin": hms(i["fin_ms"])} for i in datos["intervalos"]],
        "candidatos": relaciones,
    }
    (SALIDA / f"resultados_{nombre}.json").write_text(json.dumps(salida, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: salida[k] for k in ("video", "tiempo_total_trabajo_s", "memoria_proceso_mb", "datos_no_modificados")}, ensure_ascii=False))
    print(json.dumps(datos["resumen"], ensure_ascii=False))
    con_avisos = [r for r in relaciones if r["advertencias"]]
    print(f"candidatos {len(relaciones)}, con advertencias {len(con_avisos)}, con sugerencias {sum(1 for r in relaciones if r['sugerencias'])}")
    for r in con_avisos:
        print(r["candidato_id"], r["intervalo"], r["predominante"], r["fraccion_gameplay"], r["advertencias"], r["sugerencias"])
    conexion.close()


if __name__ == "__main__":
    main()
