r"""Mide el análisis y la generación de candidatos de un video completo (D-R8).

Uso, desde la raíz del repositorio:

    backend\.venv\Scripts\python.exe scripts\medir_video_completo.py --video RUTA_DEL_VIDEO

Procesa el video por la API real y el worker real, pero con una base de datos y un directorio de datos propios
dentro de `data/mediciones/<fecha>/`. No toca `data/clipperai.db` ni el video original (solo lo lee por
referencia). No usa el directorio temporal del sistema. Escribe `resultados.json` y `resultados.md` junto a
esos datos.

Qué mide, y con qué resolución:
- Los tiempos de cada trabajo salen de sondear su estado cada 0,5 s: la resolución es de medio segundo.
- La generación de candidatos corre en un trabajo (tiempo total, con escritura). Sus etapas se miden aparte,
  calculando la generación otra vez en este proceso con cada etapa envuelta en un cronómetro.
- Tamaños: bytes del archivo almacenado (gzip) y bytes del mismo contenido sin comprimir.
- La memoria no se mide: no hay una forma fiable y portable sin una dependencia nueva (D-017, AGENTS.md).
"""

import argparse
import json
import sys
import time
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "backend"))

from fastapi.testclient import TestClient  # noqa: E402

from app.core.configuracion import Configuracion  # noqa: E402
from app.core.rutas import RaizDatos  # noqa: E402
from app.db.conexion import conectar  # noqa: E402
from app.main import ENCABEZADO_TOKEN, crear_aplicacion  # noqa: E402
from app.modules.analisis import service as analisis  # noqa: E402
from app.modules.candidates import almacenamiento, generador, service as candidatos  # noqa: E402
from app.modules.scoring import caracteristicas  # noqa: E402
from app.perfiles.cargador import cargar_perfiles  # noqa: E402

BASE = "/api/v1"
SONDEO_S = 0.5
ESTADOS_FINALES = {"completado", "fallido", "cancelado"}


def _esperar(http, trabajo_id: int, limite_s: float) -> dict:
    """Sondea un trabajo hasta que termina. Devuelve su estado final y los instantes observados."""
    inicio = time.monotonic()
    observado_ejecucion = None
    while True:
        trabajo = http.get(f"{BASE}/jobs/{trabajo_id}").json()
        ahora = time.monotonic()
        if observado_ejecucion is None and trabajo["estado"] != "en_cola":
            observado_ejecucion = ahora
        if trabajo["estado"] in ESTADOS_FINALES:
            return {
                "estado": trabajo["estado"],
                "error": trabajo["error"],
                "espera_en_cola_s": round((observado_ejecucion or ahora) - inicio, 2),
                "ejecucion_s": round(ahora - (observado_ejecucion or inicio), 2),
                "total_s": round(ahora - inicio, 2),
            }
        if ahora - inicio > limite_s:
            raise TimeoutError(f"El trabajo {trabajo_id} superó el límite de {limite_s:.0f} s.")
        time.sleep(SONDEO_S)


class _Cronometros:
    """Envuelve funciones del scoring para medir cuánto tarda cada etapa sin cambiar su comportamiento."""

    def __init__(self) -> None:
        self.tiempos: dict[str, float] = {}
        self._originales: list[tuple[object, str, object]] = []

    def envolver(self, modulo, nombre: str, etiqueta: str) -> None:
        original = getattr(modulo, nombre)

        def medida(*args, **kwargs):
            inicio = time.perf_counter()
            try:
                return original(*args, **kwargs)
            finally:
                self.tiempos[etiqueta] = self.tiempos.get(etiqueta, 0.0) + time.perf_counter() - inicio

        setattr(modulo, nombre, medida)
        self._originales.append((modulo, nombre, original))

    def restaurar(self) -> None:
        for modulo, nombre, original in self._originales:
            setattr(modulo, nombre, original)


def _etapas(conexion, video_id: int, perfil) -> dict[str, float]:
    cronometros = _Cronometros()
    cronometros.envolver(analisis, "entradas_para_scoring", "lectura_de_senales_s")
    cronometros.envolver(caracteristicas, "calcular", "caracteristicas_s")
    cronometros.envolver(generador, "generar", "scoring_y_candidatos_s")
    try:
        inicio = time.perf_counter()
        candidatos.calcular(conexion, video_id, perfil)
        total = time.perf_counter() - inicio
    finally:
        cronometros.restaurar()
    etapas = {k: round(v, 3) for k, v in cronometros.tiempos.items()}
    etapas["normalizacion_y_curva_s"] = round(total - sum(cronometros.tiempos.values()), 3)
    etapas["calculo_total_s"] = round(total, 3)
    return etapas


def _resumen_generacion(http, raiz: RaizDatos, generacion_id: int) -> dict:
    detalle = http.get(f"{BASE}/generaciones/{generacion_id}").json()
    lista = http.get(f"{BASE}/generaciones/{generacion_id}/candidatos").json()
    almacenado = raiz.resolver(detalle["archivo_relativo"]).read_bytes()
    sin_comprimir = len(almacenamiento.descomprimir(almacenado))
    propuestos = [c for c in lista if c["origen"] == "propuesto"]
    niveles: dict[str, int] = {}
    for c in propuestos:
        niveles[c["nivel"]] = niveles.get(c["nivel"], 0) + 1
    rechazos = detalle["rechazos"]
    return {
        "generacion_id": generacion_id,
        "integridad": detalle["integridad"],
        "huella_logica": detalle["huella_logica"],
        "archivo_sha256": detalle["archivo_sha256"],
        "bytes_sin_comprimir": sin_comprimir,
        "bytes_comprimidos": len(almacenado),
        "razon_compresion": round(len(almacenado) / sin_comprimir, 4),
        "candidatos_propuestos": len(propuestos),
        "propuestos_por_nivel": niveles,
        "propuestos": [
            {"inicio_ms": c["inicio_ms"], "fin_ms": c["fin_ms"], "puntuacion": round(c["puntuacion"], 1), "nivel": c["nivel"],
             "familias": c["familias"], "advertencias": c["advertencias"]}
            for c in propuestos
        ],
        "rechazos_total": rechazos["total"],
        "rechazos_por_motivo": rechazos["por_motivo"],
        "rechazos_global": rechazos["global"],
        "rechazos_guardados_como_muestra": detalle["rechazos_guardados_como_muestra"],
    }

def _markdown(r: dict) -> str:
    lineas = [
        "# Medición de un video completo",
        "",
        f"- Video: `{r['video']['nombre_archivo']}`, {r['video']['duracion_segundos']:.1f} s, "
        f"{r['video']['tamano_bytes'] / 1e6:.1f} MB.",
        f"- Duración total del procesamiento: {r.get('duracion_total_procesamiento_s')} s.",
        f"- Fecha: {r['fecha']}. Resolución de los tiempos de trabajo: {SONDEO_S} s.",
        "",
        "## Tiempos de análisis",
        "",
        "| Trabajo | Estado | Ejecución (s) |",
        "|---|---|---|",
    ]
    for nombre, t in r["analisis"].items():
        lineas.append(f"| {nombre} | {t['estado']} | {t['ejecucion_s']} |")
    lineas += ["", "## Generación por perfil", ""]
    for perfil, g in r["generaciones"].items():
        lineas += [
            f"### {perfil}",
            "",
            f"- Trabajo de generación completo: {g['trabajo']['ejecucion_s']} s ({g['trabajo']['estado']}).",
            f"- Etapas (cálculo repetido en proceso): {json.dumps(g['etapas'], ensure_ascii=False)}.",
            f"- Archivo: {g['resumen']['bytes_sin_comprimir']:,} B sin comprimir, "
            f"{g['resumen']['bytes_comprimidos']:,} B con gzip ({g['resumen']['razon_compresion']:.1%}).",
            f"- Candidatos propuestos: {g['resumen']['candidatos_propuestos']} {json.dumps(g['resumen']['propuestos_por_nivel'])}.",
            f"- Rechazos: {g['resumen']['rechazos_total']} en total ({g['resumen']['rechazos_guardados_como_muestra']} guardados como muestra). "
            f"Por motivo: {json.dumps(g['resumen']['rechazos_por_motivo'], ensure_ascii=False)}.",
            f"- Integridad: {g['resumen']['integridad']}. Huella lógica: `{g['resumen']['huella_logica']}`.",
            "",
        ]
    lineas.append("Memoria: no medida (ver la cabecera de este script).")
    return "\n".join(lineas) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--video", required=True, type=Path, help="Ruta del video. Solo se lee.")
    parser.add_argument("--perfiles", nargs="+", default=["gaming", "automatico"])
    parser.add_argument("--salida", type=Path, default=None, help="Directorio de resultados (por defecto data/mediciones/<fecha>).")
    parser.add_argument("--limite-trabajo-s", type=float, default=4 * 3600)
    args = parser.parse_args()

    video = args.video.resolve()
    if not video.is_file():
        print(f"No existe el video: {video}", file=sys.stderr)
        return 2
    perfiles = cargar_perfiles()
    for perfil in args.perfiles:
        if perfil not in perfiles:
            print(f"Perfil desconocido: {perfil}", file=sys.stderr)
            return 2
    marca = datetime.now().strftime("%Y%m%d-%H%M%S")
    salida = (args.salida or RAIZ / "data" / "mediciones" / marca).resolve()
    if RAIZ not in salida.parents:
        print("La salida debe estar dentro del proyecto.", file=sys.stderr)
        return 2
    salida.mkdir(parents=True, exist_ok=True)
    datos = salida / "datos"
    configuracion = Configuracion(data_dir=datos, iniciar_trabajos=True)
    raiz = RaizDatos(datos)
    t_total = time.perf_counter()
    resultado: dict = {"fecha": datetime.now().isoformat(timespec="seconds"), "analisis": {}, "generaciones": {}}

    aplicacion = crear_aplicacion(configuracion)
    with TestClient(aplicacion, base_url="http://127.0.0.1:8000") as http:
        http.headers[ENCABEZADO_TOKEN] = aplicacion.state.token
        proyecto = http.post(f"{BASE}/proyectos", json={"nombre": "medicion"}).json()["id"]
        inicio = time.perf_counter()
        respuesta = http.post(f"{BASE}/videos", json={"proyecto_id": proyecto, "ruta": str(video)})
        respuesta.raise_for_status()
        info = respuesta.json()
        resultado["video"] = {
            "nombre_archivo": info["nombre_archivo"],
            "duracion_segundos": info["duracion_segundos"],
            "tamano_bytes": info["tamano_bytes"],
            "registro_ffprobe_s": round(time.perf_counter() - inicio, 2),
        }
        video_id = info["id"]

        inicios = http.post(f"{BASE}/videos/{video_id}/analisis").json()
        trabajos = {i["analizador"]: i["trabajo_id"] for i in inicios if i["trabajo_id"] is not None}
        for nombre, trabajo_id in trabajos.items():
            resultado["analisis"][nombre] = _esperar(http, trabajo_id, args.limite_trabajo_s)
            print(f"análisis {nombre}: {resultado['analisis'][nombre]}", flush=True)
        if any(t["estado"] != "completado" for t in resultado["analisis"].values()) or set(trabajos) < {"audio", "video"}:
            print("El análisis no terminó completo; no se generan candidatos.", file=sys.stderr)
            (salida / "resultados.json").write_text(json.dumps(resultado, indent=2, ensure_ascii=False), encoding="utf-8")
            return 1

        for perfil_id in args.perfiles:
            trabajo = http.post(f"{BASE}/videos/{video_id}/generaciones", json={"perfil_id": perfil_id})
            trabajo.raise_for_status()
            tiempos = _esperar(http, trabajo.json()["trabajo_id"], args.limite_trabajo_s)
            lista = http.get(f"{BASE}/videos/{video_id}/generaciones").json()
            generacion_id = max(g["id"] for g in lista if g["perfil_id"] == perfil_id)
            conexion = conectar(configuracion.ruta_base_datos)
            try:
                etapas = _etapas(conexion, video_id, perfiles[perfil_id])
            finally:
                conexion.close()
            resultado["generaciones"][perfil_id] = {
                "trabajo": tiempos,
                "etapas": etapas,
                "resumen": _resumen_generacion(http, raiz, generacion_id),
            }
            print(f"generación {perfil_id}: {resultado['generaciones'][perfil_id]['resumen']}", flush=True)

    resultado["duracion_total_procesamiento_s"] = round(time.perf_counter() - t_total, 1)
    (salida / "resultados.json").write_text(json.dumps(resultado, indent=2, ensure_ascii=False), encoding="utf-8")
    (salida / "resultados.md").write_text(_markdown(resultado), encoding="utf-8")
    print(f"Resultados en {salida}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
