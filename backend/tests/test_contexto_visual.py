"""Contexto visual (D-103): reglas, medidas, relación con candidatos, trabajo, persistencia y API.

Todo es SINTÉTICO: muestras inventadas, imágenes generadas con NumPy y un video generado con FFmpeg (negro, un menú
estático y "gameplay" de ruido con una cuadrícula fija en la esquina superior izquierda que hace de HUD). Las
comprobaciones con Warzone y Warzone2 reales están en `validaciones/contexto_visual/`.
"""

import json
import subprocess

import numpy as np
import pytest

from app.db.conexion import conectar, transaccion_inmediata
from app.db.migraciones import aplicar_migraciones
from app.modules.contexto_visual import muestreo, service
from app.modules.contexto_visual.clasificador import clasificar, elegir_zona_hud
from app.modules.contexto_visual.muestreo import Muestras
from app.modules.contexto_visual.parametros import PARAMETROS, UMBRALES, ZONAS_ESQUINA
from app.modules.contexto_visual.relacion import analizar_candidato
from tests.ayudas_scoring import video_con_senales
from tests.conftest import requiere_ffmpeg
from tests.test_paquetes import _ejecutar_pendientes

API = "/api/v1"


def _muestras(tramos: list[tuple[str, int]]) -> Muestras:
    """Muestras de 1 s por tramo: (tipo, segundos). Tipos: gameplay, menu (fijo), menu_animado, negro, resultados."""
    m = Muestras(paso_ms=1000)
    perfiles = {
        "gameplay": dict(brillo=0.4, desviacion=0.2, movimiento=0.5, centro=0.15, hud=0.28),
        "menu": dict(brillo=0.26, desviacion=0.16, movimiento=0.01, centro=0.11, hud=0.07),
        "menu_animado": dict(brillo=0.2, desviacion=0.1, movimiento=0.3, centro=0.1, hud=0.09),
        "negro": dict(brillo=0.0, desviacion=0.01, movimiento=0.0, centro=0.0, hud=0.0),
        "resultados": dict(brillo=0.14, desviacion=0.18, movimiento=0.3, centro=0.08, hud=0.0),
        "podcast": dict(brillo=0.45, desviacion=0.2, movimiento=0.04, centro=0.2, hud=0.25),
    }
    t = 0
    for tipo, segundos in tramos:
        p = perfiles[tipo]
        for _ in range(segundos):
            m.tiempos.append(t)
            m.brillo.append(p["brillo"])
            m.desviacion.append(p["desviacion"])
            m.movimiento.append(p["movimiento"])
            m.centro.append(p["centro"])
            for zona in ZONAS_ESQUINA:
                m.esquinas[zona].append(p["hud"] if zona == "superior_izquierda" else 0.02)
            t += 1000
    return m


def _categorias(resultado) -> list[tuple[int, int, str, str]]:
    return [(i.inicio_ms // 1000, i.fin_ms // 1000, i.categoria, i.confianza) for i in resultado.intervalos]


# --- Clasificador (sintético, sin base) --------------------------------------------------------

def test_clasifica_negro_menu_gameplay_y_resultados_con_limites_exactos():
    m = _muestras([("negro", 3), ("menu", 8), ("gameplay", 30), ("resultados", 5), ("negro", 2), ("gameplay", 20)])
    r = clasificar(m, UMBRALES)
    assert r.tiene_hud and r.zona_hud == "superior_izquierda"
    assert _categorias(r) == [
        (0, 3, "negro", "alta"),
        (3, 11, "menu", "alta"),
        (11, 41, "gameplay", "alta"),
        (41, 46, "resultados", "media"),
        (46, 48, "negro", "alta"),
        (48, 68, "gameplay", "alta"),
    ]
    menu = r.intervalos[1]
    assert any("casi fija" in s for s in menu.senales), "La clasificación cita la señal que la justifica."


def test_menu_animado_sin_minimapa_es_menu_de_confianza_media():
    r = clasificar(_muestras([("gameplay", 30), ("menu_animado", 10), ("gameplay", 30)]), UMBRALES)
    assert (30, 40, "menu", "media") in _categorias(r)


def test_perdida_breve_del_hud_queda_desconocida_y_no_menu():
    r = clasificar(_muestras([("gameplay", 30), ("menu_animado", 2), ("gameplay", 30)]), UMBRALES)
    assert (30, 32, "desconocido", "baja") in _categorias(r)
    assert all(i.incierto for i in r.intervalos if i.categoria == "desconocido")


def test_video_sin_hud_de_juego_no_inventa_menus_ni_gameplay():
    # Un podcast: esquina con bordes (estantería) pero sin movimiento de juego. No debe tomarse por un juego.
    r = clasificar(_muestras([("podcast", 60), ("negro", 2), ("podcast", 30)]), UMBRALES)
    assert not r.tiene_hud
    assert {i.categoria for i in r.intervalos} == {"desconocido", "negro"}


def test_video_vacio_no_falla():
    r = clasificar(Muestras(paso_ms=1000), UMBRALES)
    assert r.intervalos == () and not r.tiene_hud


def test_la_zona_del_hud_se_elige_por_persistencia():
    m = _muestras([("gameplay", 20)])
    m.esquinas["inferior_derecha"] = [0.3] * 20
    m.esquinas["superior_izquierda"] = [0.05] * 20
    zona, fraccion, tiene = elegir_zona_hud(m, UMBRALES)
    assert zona == "inferior_derecha" and fraccion == 1.0 and tiene


# --- Relación con candidatos y sugerencias (sintético) ----------------------------------------

def _relacion(tramos, inicio, fin, protegido, tiene_hud=True):
    r = clasificar(_muestras(tramos), UMBRALES)
    return analizar_candidato(list(r.intervalos), inicio, fin, protegido, protegido, 1000, tiene_hud and r.tiene_hud)


def test_menu_al_inicio_genera_advertencia_y_sugerencia_de_inicio():
    rel = _relacion([("gameplay", 30), ("menu", 8), ("gameplay", 30)], 30_000, 60_000, (45_000, 50_000))
    assert rel["predominante"] == "gameplay"
    assert any("8 s de menú al inicio" in a["texto"] for a in rel["advertencias"])
    [s] = rel["sugerencias"]
    assert s["lado"] == "inicio" and s["inicio_ms"] == 38_000 and s["fin_ms"] == 60_000
    assert s["confianza"] == "alta" and s["tipo"] == "contexto"


def test_resultados_y_negro_al_final_se_sugieren_con_su_confianza():
    rel = _relacion([("gameplay", 30), ("resultados", 5), ("negro", 3), ("gameplay", 10)], 10_000, 38_000, (15_000, 20_000))
    assert any(a["id"] == "final_no_gameplay" and "resultados o repetición final" in a["texto"] for a in rel["advertencias"])
    [s] = rel["sugerencias"]
    assert s["lado"] == "fin" and s["fin_ms"] == 30_000
    assert s["confianza"] == "baja", "Puede ser la repetición de la baja final: nunca se propone con más confianza."
    assert "repetición de la baja final" in s["motivo"]


def test_no_se_sugiere_cortar_dentro_de_la_zona_protegida():
    # La zona protegida empieza 1 s después del inicio: un recorte parcial quitaría menos de 2 s y no se propone.
    rel = _relacion([("gameplay", 30), ("menu", 8), ("gameplay", 30)], 30_000, 60_000, (31_000, 50_000))
    assert rel["sugerencias"] == []
    assert any("segundos clave" in m for m in rel["sin_sugerencia"])


def test_si_los_segundos_clave_caen_en_el_menu_el_recorte_es_parcial_y_los_conserva():
    rel = _relacion([("gameplay", 30), ("menu", 14), ("gameplay", 30)], 30_000, 60_000, (39_000, 50_000))
    [s] = rel["sugerencias"]
    assert s["parcial"] is True and s["inicio_ms"] == 39_000 and s["ahorro_ms"] == 9_000
    assert "segundos clave" in s["motivo"]


def test_tramo_desconocido_no_se_recorta():
    rel = _relacion([("gameplay", 30), ("menu_animado", 2), ("gameplay", 30)], 30_000, 50_000, (40_000, 45_000))
    assert rel["sugerencias"] == []
    assert rel["sin_sugerencia"] == ["No hay tramos que recortar con evidencia suficiente."]


def test_video_sin_hud_avisa_que_el_contexto_no_es_claro_y_no_sugiere():
    rel = _relacion([("podcast", 60)], 10_000, 40_000, (20_000, 25_000))
    assert rel["sugerencias"] == []
    assert any(a["id"] == "contexto_incierto" for a in rel["advertencias"])


def test_clip_entero_de_menu_avisa_sin_gameplay_y_no_sugiere_vaciarlo():
    rel = _relacion([("gameplay", 10), ("menu", 30), ("gameplay", 10)], 12_000, 38_000, (20_000, 25_000))
    assert any(a["id"] == "sin_gameplay" for a in rel["advertencias"])
    assert rel["sugerencias"] == []


# --- Medidas sobre imágenes generadas ----------------------------------------------------------

def _imagen(hud: bool, valor: int = 90) -> np.ndarray:
    img = np.full((180, 320, 3), valor, dtype=np.uint8)
    if hud:
        for k in range(0, 54, 4):  # Cuadrícula de 4 px en la esquina superior izquierda.
            img[6:60, k, :] = 255
            img[6 + k, 0:54, :] = 255
    return img


def test_la_densidad_de_bordes_detecta_la_cuadricula_del_hud_y_el_negro():
    m = Muestras(paso_ms=1000)
    previa = muestreo.anadir(m, 0, _imagen(True), None, PARAMETROS)
    muestreo.anadir(m, 1000, np.zeros((180, 320, 3), dtype=np.uint8), previa, PARAMETROS)
    assert m.esquinas["superior_izquierda"][0] >= UMBRALES.hud_presente
    assert m.esquinas["inferior_derecha"][0] == 0.0
    assert m.brillo[1] == 0.0 and m.movimiento[1] > 0
    assert Muestras.desde_dict(json.loads(json.dumps(m.a_dict()))).a_dict() == m.a_dict()


# --- Video sintético, trabajo real, persistencia y API -----------------------------------------

def _video_sintetico(destino):
    """3 s negro, 8 s de menú fijo y 20 s de ruido con una cuadrícula fija arriba a la izquierda (HUD)."""
    filtro = (
        "color=c=black:s=640x360:d=3:r=10[a];"
        "color=c=0x404050:s=640x360:d=8:r=10,drawbox=x=220:y=120:w=200:h=40:c=white:t=3[b];"
        "color=c=gray:s=640x360:d=20:r=10,noise=alls=90:allf=t[ruido];"
        "color=c=black:s=110x110:d=20:r=10,drawgrid=w=8:h=8:t=2:c=white[rejilla];"
        "[ruido][rejilla]overlay=x=0:y=14[c];"
        "[a][b][c]concat=n=3:v=1:a=0,format=yuv420p[v]"
    )
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-filter_complex", filtro, "-map", "[v]", "-c:v", "libx264", str(destino)],
        check=True, capture_output=True,
    )
    return destino


@pytest.fixture
def escenario_contexto(configuracion, tmp_path):
    conexion = conectar(configuracion.ruta_base_datos)
    aplicar_migraciones(conexion)
    ruta = _video_sintetico(tmp_path / "contexto.mp4")
    video = video_con_senales(conexion, duracion_s=31)
    conexion.execute(
        "UPDATE videos SET ruta_original = ?, ancho = 640, alto = 360, duracion_segundos = 31 WHERE id = ?", (str(ruta), video)
    )
    conexion.commit()
    with transaccion_inmediata(conexion):
        generacion = conexion.execute(
            "INSERT INTO generaciones (video_id, perfil_id, perfil_version, config_hash, config_json, "
            "algoritmo_version, version_audio, version_video, entradas_digest, caracteristicas_activas_json, "
            "pesos_efectivos_json, normalizacion_json, huella_logica, agregacion_json, rechazos_resumen_json) "
            "VALUES (?, 'gaming', '1.0.0', ?, '{}', '1.0.0', '1.0.0', '1.0.0', ?, '{}', '{}', '{}', ?, '{}', '{}')",
            (video, "0" * 64, "1" * 64, "2" * 64),
        ).lastrowid
        # El candidato empieza en el negro y su evento está en el "gameplay" (segundos 20-22).
        candidato = conexion.execute(
            "INSERT INTO candidatos (generacion_id, video_id, origen, inicio_ms, fin_ms, nucleo_inicio_ms, nucleo_fin_ms, "
            "segundos_evento_json, puntuacion, nivel, razon, desglose_json, familias_json, eventos_json, "
            "advertencias_json, estado_revision) VALUES (?, ?, 'propuesto', 0, 30000, 18000, 25000, '[20, 21, 22]', "
            "70.0, 'alta', 'Prueba.', '{}', '{}', '[]', '[]', 'aceptado')",
            (generacion, video),
        ).lastrowid
    conexion.close()
    return {"video": video, "candidato": candidato, "configuracion": configuracion}


def _fila_candidato(configuracion, candidato_id):
    conexion = conectar(configuracion.ruta_base_datos)
    try:
        return tuple(conexion.execute("SELECT * FROM candidatos WHERE id = ?", (candidato_id,)).fetchone())
    finally:
        conexion.close()


@requiere_ffmpeg
def test_analisis_completo_por_trabajo_persistencia_y_api(cliente, escenario_contexto):
    video, candidato, configuracion = escenario_contexto["video"], escenario_contexto["candidato"], escenario_contexto["configuracion"]
    antes = _fila_candidato(configuracion, candidato)
    assert cliente.get(f"{API}/videos/{video}/contexto-visual").json()["disponible"] is False
    sin = cliente.get(f"{API}/candidatos/{candidato}/contexto-visual").json()
    assert sin["disponible"] is False and sin["ultimo"]["estado"] == "no_analizado"

    pedido = cliente.post(f"{API}/videos/{video}/contexto-visual")
    assert pedido.status_code == 202 and pedido.json()["existente"] is False
    otra = cliente.post(f"{API}/videos/{video}/contexto-visual").json()
    assert otra["existente"] is True and otra["id"] == pedido.json()["id"], "No se crea un segundo análisis activo."
    assert _ejecutar_pendientes(configuracion) == 1

    datos = cliente.get(f"{API}/videos/{video}/contexto-visual").json()
    assert datos["disponible"] and datos["analisis"]["estado"] == "completado"
    assert datos["resumen"]["tiene_hud"] is True and datos["resumen"]["zona_hud"] == "superior_izquierda"
    categorias = [(i["inicio_ms"] // 1000, i["fin_ms"] // 1000, i["categoria"]) for i in datos["intervalos"]]
    assert categorias[0] == (0, 3, "negro")
    assert categorias[1][2] == "menu" and categorias[1][0] == 3 and categorias[1][1] in (11, 12)
    assert categorias[-1][2] == "gameplay" and categorias[-1][1] >= 30
    assert datos["resumen"]["segundos_proceso"] >= 0 and "pico_memoria_python_mb" in datos["resumen"]

    rango = cliente.get(f"{API}/videos/{video}/contexto-visual", params={"inicio_ms": 0, "fin_ms": 2000}).json()
    assert [i["categoria"] for i in rango["intervalos"]] == ["negro"]

    rel = cliente.get(f"{API}/candidatos/{candidato}/contexto-visual").json()
    assert rel["disponible"] and rel["predominante"] == "gameplay"
    assert any(a["id"] == "inicio_no_gameplay" for a in rel["advertencias"])
    [sug] = rel["sugerencias"]
    assert sug["lado"] == "inicio" and 11_000 <= sug["inicio_ms"] <= 12_000 and sug["fin_ms"] == 30_000

    editor = cliente.get(f"{API}/candidatos/{candidato}/sugerencias-recorte").json()
    assert editor["contexto_visual_disponible"] is True
    assert editor["sugerencias"][0]["tipo"] == "contexto"
    assert not any(l["id"] == "menus_por_minimapa" for l in editor["limitaciones"])

    # Nada cambió en el candidato ni en sus ajustes: las sugerencias no se aplican solas.
    assert _fila_candidato(configuracion, candidato) == antes
    assert cliente.get(f"{API}/candidatos/{candidato}/ajuste").json()["historial"] == []

    biblioteca = cliente.get(f"{API}/proyectos/1/biblioteca").json()
    clip = next(c for c in biblioteca["clips"] if c["id"] == candidato)
    assert clip["contexto"]["disponible"] and clip["contexto"]["sugerencias"] == 1


@requiere_ffmpeg
def test_un_ajuste_manual_cambia_la_relacion_pero_no_se_sobrescribe(cliente, escenario_contexto):
    video, candidato, configuracion = escenario_contexto["video"], escenario_contexto["candidato"], escenario_contexto["configuracion"]
    cliente.post(f"{API}/videos/{video}/contexto-visual")
    _ejecutar_pendientes(configuracion)
    cliente.post(f"{API}/candidatos/{candidato}/ajustes", json={"inicio_ms": 12_000, "fin_ms": 30_000, "numero_esperado": 0})
    rel = cliente.get(f"{API}/candidatos/{candidato}/contexto-visual").json()
    assert rel["inicio_ms"] == 12_000 and rel["sugerencias"] == []
    ajuste = cliente.get(f"{API}/candidatos/{candidato}/ajuste").json()
    assert ajuste["inicio_ms"] == 12_000 and len(ajuste["historial"]) == 1


def test_reclasifica_al_leer_si_cambia_la_version_del_clasificador(configuracion, monkeypatch):
    conexion = conectar(configuracion.ruta_base_datos)
    aplicar_migraciones(conexion)
    video = video_con_senales(conexion, duracion_s=30)
    m = _muestras([("negro", 2), ("gameplay", 28)])
    with transaccion_inmediata(conexion):
        conexion.execute(
            "INSERT INTO contextos_visuales (video_id, version_muestreo, version_clasificador, parametros_json, estado, "
            "progreso, muestras, muestras_json, intervalos_json, resumen_json) VALUES (?, '1.0.0', '0.0.1', '{}', "
            "'completado', 100, ?, ?, '[]', '{}')",
            (video, len(m), json.dumps(m.a_dict())),
        )
    service._cache.clear()
    datos = service.de_video(conexion, video)
    assert [i["categoria"] for i in datos["intervalos"]] == ["negro", "gameplay"], "Se reclasificó con las medidas guardadas."
    conexion.close()


def test_errores_de_la_api(cliente):
    assert cliente.get(f"{API}/videos/999999/contexto-visual").status_code == 404
    assert cliente.post(f"{API}/videos/999999/contexto-visual").status_code == 404
    assert cliente.get(f"{API}/candidatos/999999/contexto-visual").status_code == 404
    assert cliente.get(f"{API}/videos/1/contexto-visual", headers={"X-ClipperAI-Token": ""}).status_code == 401
