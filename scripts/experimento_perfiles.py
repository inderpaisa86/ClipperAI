r"""Compara variantes experimentales de un perfil contra las etiquetas humanas (línea base = perfil actual).

Uso, desde la raíz del repositorio:

    backend\.venv\Scripts\python.exe scripts\experimento_perfiles.py

No modifica ningún perfil ni ninguna base de datos: abre la base de la validación en solo lectura, llama al motor
actual (`candidates.service.calcular`, que no escribe) con perfiles armados en memoria y compara los candidatos
resultantes con las etiquetas de la evaluación humana. Escribe sus resultados en una carpeta nueva de
`data/experimentos/` (no sobrescribe).

Limitaciones que el informe repite siempre:
- Las etiquetas cubren solo 30 fragmentos (muestra estratificada). Un candidato nuevo que no cae en uno de ellos
  queda "sin etiqueta": no se sabe si es bueno.
- Una sola persona etiquetó los 30 fragmentos (E1).
"""

import argparse
import csv
import json
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "backend"))

from app.modules.candidates import service as candidatos  # noqa: E402
from app.perfiles.cargador import cargar_perfiles  # noqa: E402
from app.perfiles.modelo import Perfil  # noqa: E402

EVALUACION = RAIZ / "data" / "auditoria_calidad_warzone" / "evaluacion_humana"
ETIQUETAS_E1 = EVALUACION / "respuestas" / "trabajo" / "evaluacion_E1_JuanJo_2026-12-14.csv"
METADATOS = EVALUACION / "muestra_metadatos.csv"
BASE_DATOS = RAIZ / "data" / "validacion_publicacion" / "clipperai.db"
SALIDA = RAIZ / "data" / "experimentos"
FRACCION_MINIMA = 0.5  # una propuesta "cae" en un fragmento si solapa al menos esta fracción del más corto

# Cada variante cambia solo lo indicado. Rutas con punto: sección.campo del perfil.
VARIANTES: dict[str, dict[str, object]] = {
    "base": {},
    "cupo_20": {"maximo_candidatos": 20},
    "sin_movimiento": {"pesos.movimiento_relativo": 0.0, "puertas.movimiento_relativo_minimo": None},
    "diversidad_1": {"diversidad.minimo_familias": 1},
    "umbral_38": {"umbral_minimo": 38.0},
    "cupo_20+diversidad_1": {"maximo_candidatos": 20, "diversidad.minimo_familias": 1},
    "sin_movimiento+cupo_20": {"pesos.movimiento_relativo": 0.0, "puertas.movimiento_relativo_minimo": None,
                               "maximo_candidatos": 20},
    "sin_movimiento+cupo_20+diversidad_1": {"pesos.movimiento_relativo": 0.0,
                                            "puertas.movimiento_relativo_minimo": None,
                                            "maximo_candidatos": 20, "diversidad.minimo_familias": 1},
    # Controles de escala: quitar el movimiento sube toda la puntuación (los pesos se renormalizan), lo que afloja
    # el umbral sin decirlo. Estas dos variantes bajan el umbral a 30 en ambos casos para comparar en igualdad.
    "umbral_30+cupo_20+diversidad_1": {"umbral_minimo": 30.0, "maximo_candidatos": 20,
                                       "diversidad.minimo_familias": 1},
    "sin_movimiento+umbral_30+cupo_20+diversidad_1": {"pesos.movimiento_relativo": 0.0,
                                                      "puertas.movimiento_relativo_minimo": None,
                                                      "umbral_minimo": 30.0, "maximo_candidatos": 20,
                                                      "diversidad.minimo_familias": 1},
}


def variante_de(base: Perfil, cambios: dict[str, object], nombre: str) -> Perfil:
    datos = base.model_dump(mode="json")
    for ruta, valor in cambios.items():
        destino = datos
        *padres, hoja = ruta.split(".")
        for parte in padres:
            destino = destino[parte]
        destino[hoja] = valor
    datos["id"] = base.id  # el id no se usa aquí; se conserva para pasar la validación del modelo
    return Perfil.model_validate(datos)


def leer(ruta: Path) -> list[dict]:
    with open(ruta, newline="", encoding="utf-8-sig") as fh:
        return list(csv.DictReader(fh))


def cargar_fragmentos() -> list[dict]:
    meta = {m["muestra_id"]: m for m in leer(METADATOS)}
    fragmentos = []
    for fila in leer(ETIQUETAS_E1):
        m = meta[fila["fragmento_id"]]
        fragmentos.append({"id": fila["fragmento_id"], "etiqueta": fila["etiqueta_humana"],
                           "inicio": int(m["inicio_s"]), "fin": int(m["fin_s"]),
                           "estado_original": m["estado_original"], "candidato_id": m["candidato_id"]})
    return fragmentos


def fragmento_de(inicio: int, fin: int, fragmentos: list[dict]) -> dict | None:
    mejor, mejor_solape = None, 0
    for f in fragmentos:
        solape = min(fin, f["fin"]) - max(inicio, f["inicio"])
        if solape >= FRACCION_MINIMA * min(fin - inicio, f["fin"] - f["inicio"]) and solape > mejor_solape:
            mejor, mejor_solape = f, solape
    return mejor


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--perfil", default="gaming")
    parser.add_argument("--video-id", type=int, default=1)
    argumentos = parser.parse_args()

    perfil_base = cargar_perfiles()[argumentos.perfil]
    fragmentos = cargar_fragmentos()
    conexion = sqlite3.connect(f"file:{BASE_DATOS.as_posix()}?mode=ro&immutable=1", uri=True)
    conexion.row_factory = sqlite3.Row

    # Línea base de referencia: los propuestos que quedaron guardados en la base.
    guardados = {(r["inicio_ms"] // 1000, r["fin_ms"] // 1000) for r in conexion.execute(
        "select inicio_ms, fin_ms from candidatos where origen = 'propuesto'")}

    etiquetas = ("Interesante", "Ambiguo", "No interesante", "No evaluable")
    totales = {e: sum(1 for f in fragmentos if f["etiqueta"] == e) for e in etiquetas}
    SALIDA.mkdir(parents=True, exist_ok=True)
    carpeta = SALIDA / f"perfiles_{datetime.now():%Y%m%d_%H%M%S}"
    carpeta.mkdir()

    lineas = [f"# Experimento de perfiles ({argumentos.perfil} {perfil_base.version})", "",
              f"Fecha: {datetime.now():%Y-%m-%d %H:%M}. Etiquetas: E1 (30 fragmentos). Fragmentos: "
              + ", ".join(f"{e} {n}" for e, n in totales.items()) + ".", ""]
    tabla = ["| Variante | Propuestos | Con etiqueta | Interesante | Ambiguo | No interesante | No evaluable | Sin etiqueta | Interesantes cubiertos (de %d) | No interesantes incluidos (de %d) | Mejores 5 por puntuación (Int/Amb/No/NE/s.e.) | Mejores 10 (Int/Amb/No/NE/s.e.) |"
             % (totales["Interesante"], totales["No interesante"]),
             "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    detalle = []
    reproduce_base = None
    corridas = [(n, variante_de(perfil_base, c, n)) for n, c in VARIANTES.items()]
    # Perfiles experimentales ya guardados como archivo: deben dar el mismo resultado que su variante en memoria.
    corridas += [(f"archivo:{pid}", p) for pid, p in cargar_perfiles().items() if pid not in (argumentos.perfil, "automatico")]
    for nombre, perfil in corridas:
        calculo = candidatos.calcular(conexion, argumentos.video_id, perfil)
        filas = []
        for c in calculo.propuestos:
            e = c.evaluacion
            f = fragmento_de(e.inicio_s, e.fin_s, fragmentos)
            filas.append({"variante": nombre, "inicio_s": e.inicio_s, "fin_s": e.fin_s,
                          "puntuacion": round(e.puntuacion, 2), "nivel": c.nivel,
                          "fragmento": f["id"] if f else "", "etiqueta_E1": f["etiqueta"] if f else "sin etiqueta"})
        if nombre == "base":
            reproduce_base = {(r["inicio_s"], r["fin_s"]) for r in filas} == guardados
        con = [r for r in filas if r["fragmento"]]
        cuenta = {e: sum(1 for r in con if r["etiqueta_E1"] == e) for e in etiquetas}
        cubiertos = {r["fragmento"] for r in con}
        inte = sum(1 for f in fragmentos if f["id"] in cubiertos and f["etiqueta"] == "Interesante")
        noin = sum(1 for f in fragmentos if f["id"] in cubiertos and f["etiqueta"] == "No interesante")
        mejores = sorted(filas, key=lambda r: -r["puntuacion"])

        def tope(n: int) -> str:
            g = mejores[:n]
            c = [sum(1 for r in g if r["etiqueta_E1"] == e) for e in etiquetas]
            return f"{c[0]}/{c[1]}/{c[2]}/{c[3]}/{sum(1 for r in g if not r['fragmento'])}"

        tabla.append(f"| {nombre} | {len(filas)} | {len(con)} | {cuenta['Interesante']} | {cuenta['Ambiguo']} | "
                     f"{cuenta['No interesante']} | {cuenta['No evaluable']} | {len(filas) - len(con)} | {inte} | {noin} | "
                     f"{tope(5)} | {tope(10)} |")
        detalle.append((nombre, filas))
        with open(carpeta / f"propuestas_{nombre.replace('+', '_')}.csv", "w", newline="", encoding="utf-8-sig") as fh:
            w = csv.DictWriter(fh, fieldnames=["variante", "inicio_s", "fin_s", "puntuacion", "nivel", "fragmento", "etiqueta_E1"])
            w.writeheader()
            w.writerows(filas)

    lineas += [f"La variante `base` reproduce los 10 propuestos guardados en la base: **{reproduce_base}**.", ""]
    lineas += tabla + ["",
        "Lectura: *Con etiqueta* son propuestas que caen en uno de los 30 fragmentos. *Sin etiqueta* son propuestas "
        "nuevas que nadie ha visto: no se puede decir si son buenas ni malas. *Cubiertos* cuenta fragmentos "
        "etiquetados que quedan dentro de alguna propuesta.", ""]
    for nombre, filas in detalle:
        lineas.append(f"## {nombre}")
        lineas.append("")
        lineas.append("| Inicio | Fin | Puntuación | Nivel | Fragmento | Etiqueta E1 |")
        lineas.append("|---|---|---|---|---|---|")
        for r in sorted(filas, key=lambda r: r["inicio_s"]):
            lineas.append(f"| {r['inicio_s'] // 60}:{r['inicio_s'] % 60:02d} | {r['fin_s'] // 60}:{r['fin_s'] % 60:02d} | "
                          f"{r['puntuacion']} | {r['nivel']} | {r['fragmento'] or '-'} | {r['etiqueta_E1']} |")
        lineas.append("")
    (carpeta / "resultados.md").write_text("\n".join(lineas) + "\n", encoding="utf-8")
    (carpeta / "variantes.json").write_text(json.dumps(VARIANTES, indent=2, ensure_ascii=False), encoding="utf-8")
    print("\n".join(lineas[:4 + len(tabla) + 4]))
    print(f"\nResultados en {carpeta}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
