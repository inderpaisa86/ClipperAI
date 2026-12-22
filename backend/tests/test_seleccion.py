"""Selector inteligente (D-104): criterios, categorías, diversidad e integración. Todo SINTÉTICO.

Las comprobaciones con Warzone y Warzone2 reales están en `validaciones/seleccion/`.
"""

import pytest

from app.db.conexion import conectar
from app.modules.seleccion import criterios
from app.modules.seleccion.criterios import Entrada, evaluar
from app.modules.seleccion.diversidad import Configuracion, seleccionar
from tests.test_paquetes import (  # noqa: F401  (los fixtures se usan por nombre)
    API,
    escenario,
    pytestmark as requiere_ffmpeg,
)

DESGLOSE_MIXTO = {"contraste_audio": 25.0, "salto_audio": 6.0, "movimiento_relativo": 8.0, "episodios_escena": 2.0}
DESGLOSE_SOLO_AUDIO = {"contraste_audio": 35.0, "salto_audio": 8.0, "movimiento_relativo": 0.2}


def _contexto(gameplay=1.0, menu=0.0, negro=0.0, resultados=0.0, desconocido=0.0, transporte=0.0, duracion=30_000,
              advertencias=(), sugerencias=(), intervalos=None):
    comp = {k: int(v * duracion) for k, v in dict(gameplay=gameplay, menu=menu, negro=negro, resultados=resultados,
                                                     desconocido=desconocido, transporte=transporte).items() if v}
    if intervalos is None:  # Un tramo por categoría, en orden.
        intervalos, t = [], 0
        for k, ms in comp.items():
            intervalos.append({"inicio_ms": t, "fin_ms": t + ms, "categoria": k})
            t += ms
    return {
        "fraccion_gameplay": gameplay, "composicion_ms": comp, "predominante": max(comp, key=comp.get),
        "confianza": "alta", "advertencias": list(advertencias), "sugerencias": list(sugerencias),
        "intervalos": intervalos, "tiene_hud": True,
    }


def _entrada(**cambios) -> Entrada:
    base = dict(
        id=1, puntuacion=50.0, nivel="media", puesto=1, total_generacion=10, desglose=DESGLOSE_MIXTO,
        segundos_evento=[10, 11, 12, 14], inicio_ms=0, fin_ms=30_000, nucleo=(8_000, 18_000), estado_revision="pendiente",
        contexto=_contexto(), tiene_hud=True, transcripcion=None,
    )
    base.update(cambios)
    return Entrada(**base)


# --- Criterios y categorías --------------------------------------------------------------------

def test_gameplay_completo_con_senales_que_coinciden_es_muy_prometedor_y_explica_por_que():
    r = evaluar(_entrada())
    assert r["categoria"] == "muy_prometedor" and r["confianza"] == "alta" and r["version"] == criterios.VERSION
    assert any("100 % del clip es gameplay" in t for t in r["razones"])
    assert any("Coinciden un pico de audio y movimiento" in t for t in r["razones"])
    assert any("se concentra en 5 s" in t for t in r["razones"])
    assert r["advertencias"] == [] and r["indice"] % 5 == 0


def test_volumen_alto_solo_no_cuenta_como_prueba_de_accion():
    r = evaluar(_entrada(desglose=DESGLOSE_SOLO_AUDIO))
    assert not any("Coinciden" in t for t in r["razones"])
    assert any("casi solo del audio" in t for t in r["notas"])
    assert r["indice"] < evaluar(_entrada())["indice"]


def test_clip_casi_todo_menu_es_poco_prometedor():
    r = evaluar(_entrada(contexto=_contexto(gameplay=0.1, menu=0.9)))
    assert r["categoria"] == "poco_prometedor"
    assert any("90 % del clip es menú o pantalla negra" in t for t in r["advertencias"])


def test_menu_y_nucleo_en_menu_no_se_penalizan_dos_veces():
    # 45 % de menú al inicio, con el núcleo dentro del menú: es una sola circunstancia (grupo "gameplay").
    ctx = _contexto(gameplay=0.55, menu=0.45, advertencias=[{"id": "inicio_no_gameplay", "texto": "Contiene 14 s de menú al inicio."}],
                    sugerencias=[{"lado": "inicio"}])
    r = evaluar(_entrada(contexto=ctx, nucleo=(2_000, 10_000)))
    assert r["aportes"]["gameplay"] == -10, "Solo cuenta el negativo más fuerte del grupo."
    assert r["aportes"]["borde_inicio"] == -5, "El borde se arregla con el recorte sugerido: resta menos."
    assert r["categoria"] == "requiere_revision"
    assert "inicio sugerido" in r["siguiente_paso"]


def test_resultados_al_final_con_accion_antes_sigue_siendo_recomendable():
    ctx = _contexto(gameplay=0.8, resultados=0.2, advertencias=[
        {"id": "final_no_gameplay", "texto": "El final incluye resultados o repetición final (6 s)."}], sugerencias=[{"lado": "fin"}])
    r = evaluar(_entrada(contexto=ctx))
    assert r["categoria"] in ("prometedor", "muy_prometedor")
    assert any("la acción anterior se conserva" in t for t in r["notas"])


def test_mucho_tramo_ambiguo_pide_revision_y_no_resta():
    r = evaluar(_entrada(contexto=_contexto(gameplay=0.25, resultados=0.75)))
    assert r["categoria"] == "requiere_revision"
    assert "gameplay" not in r["aportes"] or r["aportes"]["gameplay"] >= 0, "Resultados o repetición no penaliza."
    assert any("repetición de una baja" in t for t in r["falta"])


def test_contexto_desconocido_no_penaliza():
    r = evaluar(_entrada(contexto=_contexto(gameplay=0.3, desconocido=0.7)))
    assert all(v >= 0 for v in r["aportes"].values())
    assert r["categoria"] in ("requiere_revision", "informacion_insuficiente")
    assert r["confianza"] == "baja", "La confianza mide la evidencia, no la calidad."


def test_sin_contexto_visual_es_informacion_insuficiente_y_dice_que_falta():
    r = evaluar(_entrada(contexto=None, tiene_hud=False))
    assert r["categoria"] == "informacion_insuficiente" and r["confianza"] == "baja"
    assert any("Sin análisis de contexto visual" in t for t in r["falta"])
    assert "Analice el contexto visual" in r["siguiente_paso"]


def test_transcripcion_dudosa_no_suma_y_la_fiable_si():
    dudosa = evaluar(_entrada(transcripcion={"disponible": True, "palabras_fiables": 2, "dudosa": True, "repeticiones": True}))
    fiable = evaluar(_entrada(transcripcion={"disponible": True, "palabras_fiables": 12, "dudosa": False, "repeticiones": False}))
    assert "habla" not in dudosa["aportes"]
    assert any("poca confianza y con frases repetidas" in t for t in dudosa["falta"])
    assert fiable["aportes"]["habla"] == 5


def test_descartado_en_revision_es_poco_prometedor():
    r = evaluar(_entrada(estado_revision="descartado"))
    assert r["categoria"] == "poco_prometedor" and "no se incluye en la selección" in r["siguiente_paso"]


def test_la_evaluacion_es_determinista():
    assert evaluar(_entrada()) == evaluar(_entrada())


# --- Diversidad --------------------------------------------------------------------------------

def _clip(cid, inicio_s, fin_s, categoria="muy_prometedor", indice=80, video=1, estado="pendiente", gameplay=0.9):
    return {
        "id": cid, "video_id": video, "puntuacion": 50.0, "estado_revision": estado,
        "limites": {"inicio_ms": inicio_s * 1000, "fin_ms": fin_s * 1000},
        "recomendacion": {"categoria": categoria, "indice": indice, "advertencias": []},
        "contexto": {"fraccion_gameplay": gameplay},
    }


def test_el_mismo_momento_queda_como_alternativa_y_no_se_pierde():
    clips = [_clip(1, 100, 130, indice=90), _clip(2, 102, 128, indice=85), _clip(3, 300, 330, indice=70)]
    r = seleccionar(clips, Configuracion())
    assert [s["id"] for s in r["seleccion"]] == [1, 3]
    assert r["seleccion"][0]["alternativas"][0]["id"] == 2 and r["seleccion"][0]["alternativas"][0]["relacion"] == "mismo_momento"


def test_candidatos_muy_cercanos_no_se_repiten():
    r = seleccionar([_clip(1, 100, 130, indice=90), _clip(2, 140, 160, indice=85)], Configuracion(separacion_ms=20_000))
    assert [s["id"] for s in r["seleccion"]] == [1]
    assert r["seleccion"][0]["alternativas"][0]["relacion"] == "cercano"


def test_no_se_rellena_con_baja_calidad_y_se_avisa():
    clips = [_clip(1, 0, 30), _clip(2, 200, 230, categoria="requiere_revision"), _clip(3, 400, 430, categoria="poco_prometedor"),
             _clip(4, 600, 630, categoria="informacion_insuficiente"), _clip(5, 800, 830, estado="descartado")]
    r = seleccionar(clips, Configuracion())
    assert [s["id"] for s in r["seleccion"]] == [1]
    assert r["para_revisar"] == [2]
    assert "No se completa la lista" in r["aviso"]


def test_respeta_el_maximo_y_reparte_por_el_video():
    # 12 clips separados 35 s: 10 en los primeros 10 minutos y 2 en los siguientes.
    clips = [_clip(i, i * 60, i * 60 + 25, indice=95 - i) for i in range(12)]
    r = seleccionar(clips, Configuracion(maximo=10, maximo_por_tramo=3))
    assert [s["id"] for s in r["seleccion"]] == [0, 1, 2, 10, 11], "Como máximo 3 por cada 10 minutos de video."
    assert r["fuera_por_tramo"] == [3, 4, 5, 6, 7, 8, 9]
    assert len(seleccionar(clips, Configuracion(maximo=4, maximo_por_tramo=3))["seleccion"]) == 4


def test_explica_por_que_un_clip_va_por_encima_del_siguiente():
    r = seleccionar([_clip(1, 0, 30, indice=90, gameplay=0.95), _clip(2, 300, 330, indice=70, gameplay=0.6)], Configuracion())
    texto = r["seleccion"][0]["comparacion"]
    assert "Por encima de #2" in texto and "90 frente a 70" in texto and "95 % frente a 60 %" in texto


def test_configuracion_invalida():
    with pytest.raises(ValueError):
        Configuracion(maximo=0)


# --- Integración (base real de pruebas, sin video ni análisis) ---------------------------------

@requiere_ffmpeg
def test_biblioteca_y_seleccion_no_modifican_datos_y_filtran_por_recomendacion(cliente, escenario):
    conexion = conectar(escenario["configuracion"].ruta_base_datos)
    antes = [tuple(f) for f in conexion.execute("SELECT * FROM candidatos ORDER BY id")]
    proyecto = conexion.execute("SELECT proyecto_id FROM videos WHERE id = ?", (escenario["video"],)).fetchone()[0]
    datos = cliente.get(f"{API}/proyectos/{proyecto}/biblioteca", params={"orden": "recomendacion"}).json()
    assert all("recomendacion" in c and c["recomendacion"]["version"] == criterios.VERSION for c in datos["clips"])
    # Sin análisis de contexto, un pendiente no tiene evidencia suficiente; un aceptado sí (la revisión cuenta).
    categorias = {c["estado_revision"]: c["recomendacion"]["categoria"] for c in datos["clips"]}
    assert categorias["descartado"] == "poco_prometedor"
    assert categorias["aceptado"] in ("prometedor", "requiere_revision")
    assert all(any("Sin análisis de contexto visual" in t for t in c["recomendacion"]["falta"]) for c in datos["clips"])
    filtrado = cliente.get(f"{API}/proyectos/{proyecto}/biblioteca", params={"recomendacion": "poco_prometedor"}).json()
    assert filtrado["clips"] and all(c["recomendacion"]["categoria"] == "poco_prometedor" for c in filtrado["clips"])
    sel = cliente.get(f"{API}/proyectos/{proyecto}/seleccion").json()
    assert sel["candidatos_evaluados"] == datos["indicadores"]["total"]
    assert all(s["clip"]["estado_revision"] != "descartado" for s in sel["seleccion"])
    assert len(sel["seleccion"]) < 5 and sel["aviso"] is not None, "Con pocos candidatos buenos se avisa y no se rellena."
    assert cliente.get(f"{API}/proyectos/{proyecto}/seleccion", params={"maximo": 0}).status_code == 422
    assert cliente.get(f"{API}/proyectos/{proyecto}/biblioteca", params={"recomendacion": "nada"}).status_code == 422
    assert cliente.get(f"{API}/proyectos/999999/seleccion").status_code == 404
    assert [tuple(f) for f in conexion.execute("SELECT * FROM candidatos ORDER BY id")] == antes
    conexion.close()
