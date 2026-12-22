"""Ajustes de límites, sugerencias de recorte y su integración con exportación, SRT, ZIP y contenido (D-095 a D-098).

Las pruebas de exportación ejecutan FFmpeg y FFprobe de verdad sobre un video sintético de 40 s con audio.
"""

import hashlib
import io
import sqlite3
import zipfile

import pytest

from app.core.rutas import RaizDatos
from app.db.conexion import conectar, transaccion_inmediata
from app.db.migraciones import aplicar_migraciones
from app.jobs import service as trabajos
from app.jobs.ejecutar import ejecutar
from app.modules.ajustes import service as ajustes
from app.modules.ajustes import sugerencias
from app.modules.ajustes.sugerencias import Muestra
from app.modules.candidates import revision, service
from app.modules.contenido import service as contenido
from app.modules.videos.ffprobe import leer_metadatos
from tests import ayudas_transcripcion
from tests.ayudas_scoring import video_con_senales
from tests.conftest import requiere_ffmpeg

API = "/api/v1"
DURACION_VIDEO_S = 40
INICIO_MS, FIN_MS = 5_000, 35_000
NUCLEO = (10_000, 30_000)


def _ejecutar_pendientes(configuracion) -> int:
    conexion = conectar(configuracion.ruta_base_datos)
    try:
        ejecutados = 0
        while True:
            token = f"tok-ajustes-{ejecutados}-{trabajos.ahora_iso()}"
            trabajo = trabajos.reclamar_siguiente(conexion, token)
            if trabajo is None:
                return ejecutados
            ejecutar(trabajo, token, configuracion.ruta_base_datos, configuracion.data_dir, 5.0)
            ejecutados += 1
    finally:
        conexion.close()


@pytest.fixture
def escenario(configuracion, generar_video):
    """Video real de 40 s con un candidato aceptado [5 s, 35 s] y silencio de 31 s a 35 s."""
    conexion = conectar(configuracion.ruta_base_datos)
    aplicar_migraciones(conexion)
    real = generar_video("fuente.mp4", audio=True, segundos=DURACION_VIDEO_S)
    video = video_con_senales(conexion, duracion_s=DURACION_VIDEO_S, silencios=((31.0, 35.0),))
    conexion.execute(
        "UPDATE videos SET ruta_original = ?, ancho = 320, alto = 240, fps = 25.0 WHERE id = ?", (str(real), video)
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
        conexion.execute(
            "INSERT INTO candidatos (generacion_id, video_id, origen, inicio_ms, fin_ms, nucleo_inicio_ms, "
            "nucleo_fin_ms, segundos_evento_json, puntuacion, nivel, razon, desglose_json, familias_json, "
            "eventos_json, advertencias_json, estado_revision) "
            "VALUES (?, ?, 'propuesto', ?, ?, ?, ?, '[12, 13, 14, 15, 16]', 80.0, 'alta', 'Pico de audio.', "
            "'{}', '{}', '[]', '[]', 'pendiente')",
            (generacion, video, INICIO_MS, FIN_MS, *NUCLEO),
        )
    candidato = service.candidatos(conexion, generacion, "propuesto")[0]
    revision.revisar(conexion, candidato["id"], "aceptado", "pendiente", None)
    ayudas_transcripcion.insertar(
        conexion,
        video,
        0,
        DURACION_VIDEO_S * 1000,
        segmentos=(
            (6_000, 8_000, "primera frase"),
            (12_000, 14_000, "frase central"),
            (30_000, 32_000, "frase final"),
        ),
    )
    conexion.close()
    return {
        "video": video,
        "candidato": candidato,
        "configuracion": configuracion,
        "raiz": RaizDatos(configuracion.data_dir),
    }


def _conexion(escenario) -> sqlite3.Connection:
    return conectar(escenario["configuracion"].ruta_base_datos)


# --- Migración -------------------------------------------------------------------------------------------------


def test_migracion_conserva_datos_previos_y_crea_la_tabla(tmp_path):
    base = tmp_path / "base.db"
    conexion = conectar(base)
    aplicar_migraciones(conexion, hasta=13)
    proyecto = conexion.execute("INSERT INTO proyectos (nombre) VALUES ('previo')").lastrowid
    conexion.commit()
    assert conexion.execute("PRAGMA user_version").fetchone()[0] == 13
    assert aplicar_migraciones(conexion) == 15
    assert conexion.execute("SELECT nombre FROM proyectos WHERE id = ?", (proyecto,)).fetchone()[0] == "previo"
    assert conexion.execute("PRAGMA foreign_key_check").fetchall() == []
    assert conexion.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    columnas = {f["name"] for f in conexion.execute("PRAGMA table_info(ajustes_clip)")}
    assert {"candidato_id", "numero", "origen", "inicio_ms", "fin_ms", "detalle", "creado"} <= columnas
    conexion.close()


def test_el_indice_de_exportaciones_incluye_los_limites(tmp_path):
    conexion = conectar(tmp_path / "base.db")
    aplicar_migraciones(conexion)
    definicion = conexion.execute(
        "SELECT sql FROM sqlite_master WHERE name = 'idx_exportaciones_activa'"
    ).fetchone()[0]
    assert "inicio_ms" in definicion and "fin_ms" in definicion
    conexion.close()


def test_un_ajuste_no_se_modifica_ni_con_limites_invalidos(configuracion, escenario):
    conexion = _conexion(escenario)
    candidato = escenario["candidato"]["id"]
    ajustes.guardar(conexion, candidato, 8_000, 30_000, "manual", None, None)
    with pytest.raises(sqlite3.DatabaseError, match="no se modifica"):
        conexion.execute("UPDATE ajustes_clip SET inicio_ms = 1 WHERE candidato_id = ?", (candidato,))
    with pytest.raises(sqlite3.IntegrityError):
        conexion.execute(
            "INSERT INTO ajustes_clip (candidato_id, numero, origen, inicio_ms, fin_ms) VALUES (?, 99, 'manual', 9, 9)",
            (candidato,),
        )
    with pytest.raises(sqlite3.DatabaseError, match="sobrepasan"):
        conexion.execute(
            "INSERT INTO ajustes_clip (candidato_id, numero, origen, inicio_ms, fin_ms) VALUES (?, 99, 'manual', 0, 90000)",
            (candidato,),
        )
    conexion.close()


# --- Historial y restauración ------------------------------------------------------------------------------------


def test_los_ajustes_conservan_los_originales_y_el_historial(configuracion, escenario):
    conexion = _conexion(escenario)
    candidato = escenario["candidato"]["id"]
    inicial = ajustes.obtener(conexion, candidato)
    assert inicial["editado"] is False and (inicial["inicio_ms"], inicial["fin_ms"]) == (INICIO_MS, FIN_MS)

    primero = ajustes.guardar(conexion, candidato, 8_000, 30_000, "manual", None, 0)
    segundo = ajustes.guardar(conexion, candidato, 9_000, 28_000, "sugerencia", "silencio_fin", 1)
    assert (segundo["inicio_ms"], segundo["fin_ms"], segundo["numero"], segundo["editado"]) == (9_000, 28_000, 2, True)
    assert [h["numero"] for h in segundo["historial"]] == [2, 1]
    assert segundo["original"] == {"inicio_ms": INICIO_MS, "fin_ms": FIN_MS, "duracion_ms": FIN_MS - INICIO_MS}
    assert primero["numero"] == 1
    fila = conexion.execute("SELECT inicio_ms, fin_ms FROM candidatos WHERE id = ?", (candidato,)).fetchone()
    assert (fila[0], fila[1]) == (INICIO_MS, FIN_MS), "Los límites originales no deben cambiar."

    restaurado = ajustes.restaurar(conexion, candidato, 2)
    assert restaurado["editado"] is False and restaurado["numero"] == 3
    assert (restaurado["inicio_ms"], restaurado["fin_ms"]) == (INICIO_MS, FIN_MS)
    assert restaurado["historial"][0]["origen"] == "restaurado"
    assert len(restaurado["historial"]) == 3, "Restaurar añade una fila: no borra el historial."
    # Restaurar de nuevo no añade nada.
    assert ajustes.restaurar(conexion, candidato, None)["numero"] == 3
    conexion.close()


def test_guardar_los_mismos_limites_no_añade_fila_y_valida_el_numero_esperado(configuracion, escenario):
    conexion = _conexion(escenario)
    candidato = escenario["candidato"]["id"]
    ajustes.guardar(conexion, candidato, 8_000, 30_000, "manual", None, 0)
    assert ajustes.guardar(conexion, candidato, 8_000, 30_000, "manual", None, 1)["numero"] == 1
    with pytest.raises(Exception, match="cambió desde que lo vio"):
        ajustes.guardar(conexion, candidato, 9_000, 30_000, "manual", None, 0)
    conexion.close()


@pytest.mark.parametrize(
    ("inicio", "fin", "mensaje"),
    [
        (10_000, 10_000, "anterior al final"),
        (20_000, 10_000, "anterior al final"),
        (10_000, 10_500, "al menos"),
        (-1, 10_000, "negativo"),
        (0, 99_000, "sobrepasa"),
    ],
)
def test_limites_invalidos_se_rechazan(configuracion, escenario, inicio, fin, mensaje):
    conexion = _conexion(escenario)
    with pytest.raises(Exception, match=mensaje):
        ajustes.guardar(conexion, escenario["candidato"]["id"], inicio, fin, "manual", None, None)
    assert ajustes.obtener(conexion, escenario["candidato"]["id"])["historial"] == []
    conexion.close()


def test_los_rechazados_no_se_ajustan(configuracion, escenario):
    conexion = _conexion(escenario)
    conexion.execute("UPDATE candidatos SET origen = 'rechazado', motivo_rechazo = 'x', nivel = NULL")
    conexion.commit()
    with pytest.raises(Exception, match="propuestos"):
        ajustes.guardar(conexion, escenario["candidato"]["id"], 8_000, 30_000, "manual", None, None)
    conexion.close()


# --- Endpoints -------------------------------------------------------------------------------------------------


def test_endpoints_de_ajuste_restauracion_y_lista_de_candidatos(cliente, escenario):
    candidato = escenario["candidato"]["id"]
    assert cliente.get(f"{API}/candidatos/{candidato}/ajuste").json()["editado"] is False

    creado = cliente.post(
        f"{API}/candidatos/{candidato}/ajustes", json={"inicio_ms": 8_000, "fin_ms": 30_000, "numero_esperado": 0}
    )
    assert creado.status_code == 201, creado.text
    assert creado.json()["duracion_ms"] == 22_000

    assert cliente.post(f"{API}/candidatos/{candidato}/ajustes", json={"inicio_ms": 9, "fin_ms": 9}).status_code == 422
    assert (
        cliente.post(
            f"{API}/candidatos/{candidato}/ajustes", json={"inicio_ms": 9_000, "fin_ms": 30_000, "numero_esperado": 0}
        ).status_code
        == 409
    )
    assert cliente.get(f"{API}/candidatos/999/ajuste").status_code == 404

    generacion = escenario["candidato"]["generacion_id"]
    lista = cliente.get(f"{API}/generaciones/{generacion}/candidatos").json()
    assert lista[0]["limites"]["inicio_ms"] == 8_000 and lista[0]["limites"]["editado"] is True
    assert lista[0]["inicio_ms"] == INICIO_MS, "El candidato conserva sus límites originales."

    restaurado = cliente.post(f"{API}/candidatos/{candidato}/ajustes/restaurar")
    assert restaurado.status_code == 201 and restaurado.json()["editado"] is False


def test_endpoint_de_sugerencias_devuelve_silencio_final_y_las_limitaciones(cliente, escenario):
    respuesta = cliente.get(f"{API}/candidatos/{escenario['candidato']['id']}/sugerencias-recorte")
    assert respuesta.status_code == 200, respuesta.text
    cuerpo = respuesta.json()
    assert cuerpo["limitaciones"][0]["id"] == "menus_por_minimapa"
    # Segundos clave 12 a 16 con un segundo de margen: la zona protegida es más estrecha que el núcleo.
    assert cuerpo["zona_protegida"] == {"inicio_ms": 11_000, "fin_ms": 18_000}
    assert cuerpo["nucleo"] == {"inicio_ms": NUCLEO[0], "fin_ms": NUCLEO[1]}
    silencio = [s for s in cuerpo["sugerencias"] if s["tipo"] == "silencio" and s["lado"] == "fin"]
    assert silencio, cuerpo
    assert silencio[0]["fin_ms"] == 31_500 and silencio[0]["inicio_ms"] == INICIO_MS
    assert silencio[0]["ahorro_ms"] == FIN_MS - 31_500
    assert silencio[0]["entra_en_nucleo"] is False
    # Las sugerencias no cambian nada por sí solas.
    assert cliente.get(f"{API}/candidatos/{escenario['candidato']['id']}/ajuste").json()["historial"] == []


# --- Sugerencias (función pura) -----------------------------------------------------------------------------------


def _brillo(desde_s: int, hasta_s: int, valor: float) -> list[Muestra]:
    return [Muestra(s * 1000, s * 1000, valor) for s in range(desde_s, hasta_s)]


def _movimiento(desde_s: int, hasta_s: int, valor: float) -> list[Muestra]:
    return [Muestra((s - 1) * 1000, s * 1000, valor) for s in range(desde_s + 1, hasta_s + 1)]


def test_pantalla_negra_al_final_se_sugiere_y_respeta_la_zona_protegida():
    brillo = _brillo(0, 20, 0.5) + _brillo(20, 30, 0.01)
    lista = sugerencias.calcular(0, 30_000, (5_000, 18_000), brillo, [], [], [], 1_000)
    negro = [s for s in lista if s["tipo"] == "negro" and s["lado"] == "fin"]
    assert negro and negro[0]["fin_ms"] == 20_000 and negro[0]["inicio_ms"] == 0
    # Si el evento llega hasta dentro del tramo negro, no se propone ningún corte.
    assert sugerencias.calcular(0, 30_000, (5_000, 25_000), brillo, [], [], [], 1_000) == []


def test_tramo_inicial_casi_estatico_y_negro_inicial():
    movimiento = _movimiento(0, 8, 0.002) + _movimiento(8, 30, 0.4)
    lista = sugerencias.calcular(0, 30_000, (10_000, 25_000), _brillo(0, 30, 0.5), movimiento, [], [], 1_000)
    estatico = [s for s in lista if s["tipo"] == "estatico" and s["lado"] == "inicio"]
    assert estatico and estatico[0]["inicio_ms"] == 7_000 and estatico[0]["fin_ms"] == 30_000
    assert "casi no tienen movimiento" in estatico[0]["motivo"]
    negro = sugerencias.calcular(0, 30_000, (10_000, 25_000), _brillo(0, 4, 0.0) + _brillo(4, 30, 0.5), [], [], [], 1_000)
    assert negro[0]["tipo"] == "negro" and negro[0]["inicio_ms"] >= 3_000


def test_menu_inicial_con_poco_movimiento_como_en_warzone2():
    """Un menú de 9 s con movimiento entre 0 y 0,055 y silencio, antes de que empiece la acción."""
    movimiento = [Muestra(i * 1000, (i + 1) * 1000, v) for i, v in enumerate((0.055, 0.041, 0.028, 0.013, 0.0, 0.006, 0.022, 0.039, 0.05))]
    movimiento += _movimiento(9, 31, 0.4)
    silencios = [Muestra(0, 9_200, 0.9)]
    lista = sugerencias.calcular(0, 31_000, (9_000, 25_000), _brillo(0, 31, 0.3), movimiento, silencios, [], 1_000)
    assert [(s["tipo"], s["lado"], s["inicio_ms"]) for s in lista] == [("estatico", "inicio", 8_000)]


def test_no_hay_sugerencias_sin_senales_ni_si_el_clip_quedaria_demasiado_corto():
    assert sugerencias.calcular(0, 30_000, (10_000, 25_000), [], [], [], [], 1_000) == []
    brillo = _brillo(0, 2, 0.5) + _brillo(2, 30, 0.0)
    assert sugerencias.calcular(0, 30_000, (0, 1_500), brillo, [], [], [], 5_000) == []


def test_dos_sugerencias_del_mismo_extremo_en_el_mismo_punto_se_unifican():
    brillo = _brillo(0, 20, 0.5) + _brillo(20, 30, 0.0)
    movimiento = _movimiento(0, 20, 0.4) + _movimiento(20, 30, 0.0)
    lista = sugerencias.calcular(0, 30_000, (5_000, 18_000), brillo, movimiento, [], [], 1_000)
    assert [s["tipo"] for s in lista if s["lado"] == "fin"] == ["negro"]


# --- Exportación, SRT y ZIP con límites ajustados ----------------------------------------------------------------


def _exportar(cliente, escenario, formato: str, esperado_existente: bool | None = None) -> dict:
    respuesta = cliente.post(f"{API}/candidatos/{escenario['candidato']['id']}/exportaciones", json={"formato": formato})
    assert respuesta.status_code == 202, respuesta.text
    cuerpo = respuesta.json()
    if esperado_existente is not None:
        assert cuerpo["existente"] is esperado_existente
    return cuerpo


def _ajustar(cliente, escenario, inicio_ms: int, fin_ms: int) -> dict:
    respuesta = cliente.post(
        f"{API}/candidatos/{escenario['candidato']['id']}/ajustes", json={"inicio_ms": inicio_ms, "fin_ms": fin_ms}
    )
    assert respuesta.status_code == 201, respuesta.text
    return respuesta.json()


@requiere_ffmpeg
def test_exportar_con_limites_ajustados_conserva_la_exportacion_anterior(cliente, escenario, tmp_path):
    configuracion = escenario["configuracion"]
    original = _exportar(cliente, escenario, "original", esperado_existente=False)
    assert _ejecutar_pendientes(configuracion) == 1
    assert cliente.get(f"{API}/exportaciones/{original['id']}").json()["duracion_ms"] == pytest.approx(30_000, abs=250)

    # Pedir lo mismo sin cambiar los límites devuelve la exportación completada.
    assert _exportar(cliente, escenario, "original", esperado_existente=True)["id"] == original["id"]
    assert _ejecutar_pendientes(configuracion) == 0

    _ajustar(cliente, escenario, 10_000, 20_000)
    ajustada = _exportar(cliente, escenario, "original", esperado_existente=False)
    assert ajustada["id"] != original["id"]
    assert (ajustada["inicio_ms"], ajustada["fin_ms"]) == (10_000, 20_000)
    assert _ejecutar_pendientes(configuracion) == 1
    assert _exportar(cliente, escenario, "original", esperado_existente=True)["id"] == ajustada["id"]

    vertical = _exportar(cliente, escenario, "vertical_9_16", esperado_existente=False)
    assert _ejecutar_pendientes(configuracion) == 1

    descargas = {}
    for nombre, exportacion in (("original", original), ("ajustada", ajustada), ("vertical", vertical)):
        fila = cliente.get(f"{API}/exportaciones/{exportacion['id']}").json()
        assert fila["estado"] == "completado", fila["error"]
        respuesta = cliente.get(f"{API}/exportaciones/{exportacion['id']}/archivo")
        assert respuesta.status_code == 200
        assert hashlib.sha256(respuesta.content).hexdigest() == fila["archivo_sha256"]
        destino = tmp_path / f"{nombre}.mp4"
        destino.write_bytes(respuesta.content)
        descargas[nombre] = (fila, leer_metadatos(destino, None, "windows", destino.stat().st_size))

    assert descargas["original"][1].duracion_segundos == pytest.approx(30.0, abs=0.3)
    assert descargas["ajustada"][1].duracion_segundos == pytest.approx(10.0, abs=0.3)
    assert descargas["vertical"][1].duracion_segundos == pytest.approx(10.0, abs=0.3)
    assert (descargas["vertical"][1].ancho, descargas["vertical"][1].alto) == (1080, 1920)
    assert all(meta.codec_audio for _, meta in descargas.values()), "Todas las exportaciones conservan el audio."
    assert descargas["original"][0]["archivo_sha256"] != descargas["ajustada"][0]["archivo_sha256"]

    # Restaurar vuelve a los límites originales: se reutiliza la exportación original ya hecha.
    cliente.post(f"{API}/candidatos/{escenario['candidato']['id']}/ajustes/restaurar")
    assert _exportar(cliente, escenario, "original", esperado_existente=True)["id"] == original["id"]


@requiere_ffmpeg
def test_zip_usa_los_limites_vigentes_con_subtitulos_sincronizados(cliente, escenario):
    configuracion = escenario["configuracion"]
    _exportar(cliente, escenario, "original")
    _ejecutar_pendientes(configuracion)
    _ajustar(cliente, escenario, 10_000, 20_000)

    previa = cliente.post(f"{API}/videos/{escenario['video']}/paquetes/previa", json={"candidato_ids": None}).json()
    assert previa["clips"] == 0
    assert "otros límites" in previa["omitidos"][0]["motivo"]

    _exportar(cliente, escenario, "original")
    _ejecutar_pendientes(configuracion)
    paquete = cliente.post(f"{API}/videos/{escenario['video']}/paquetes", json={"candidato_ids": None})
    assert paquete.status_code == 202, paquete.text
    _ejecutar_pendientes(configuracion)
    fila = cliente.get(f"{API}/paquetes/{paquete.json()['id']}").json()
    assert fila["estado"] == "completado", fila["error"]

    with zipfile.ZipFile(io.BytesIO(cliente.get(f"{API}/paquetes/{fila['id']}/archivo").content)) as zf:
        nombres = zf.namelist()
        assert "clips/clip_1_original.mp4" in nombres or "clips/clip_01_original.mp4" in nombres
        srt = zf.read([n for n in nombres if n.endswith(".srt")][0]).decode("utf-8")
        assert "frase central" in srt and "primera frase" not in srt and "frase final" not in srt
        assert "00:00:02,000" in srt, "La frase de 12 s debe empezar en 2 s del clip que arranca en 10 s."
        mp4 = zf.read([n for n in nombres if n.endswith("_original.mp4")][0])
    exportada = [e for e in cliente.get(f"{API}/videos/{escenario['video']}/exportaciones").json() if e["inicio_ms"] == 10_000][0]
    assert hashlib.sha256(mp4).hexdigest() == exportada["archivo_sha256"]
    assert exportada["duracion_ms"] == pytest.approx(10_000, abs=250)


# --- Contenido por plataforma -------------------------------------------------------------------------------------


def test_contenido_por_plataforma_se_deriva_se_edita_y_conserva_el_historial(configuracion, escenario):
    conexion = _conexion(escenario)
    candidato = escenario["candidato"]["id"]
    contenido.editar(
        conexion,
        candidato,
        contenido.EdicionTexto(
            titulo="Un título de prueba para el clip",
            descripcion="Descripción más larga del clip.",
            copy_social="Texto corto para redes.",
            hashtags=["uno", "dos", "tres", "cuatro", "cinco", "seis"],
        ),
    )
    primero = contenido.historial(conexion, candidato)
    assert primero["plataformas"]["derivado"] is True
    textos = primero["plataformas"]["textos"]
    assert textos["tiktok"]["texto"] == "Texto corto para redes." and len(textos["tiktok"]["hashtags"]) == 5
    assert textos["youtube_shorts"]["titulo"] == "Un título de prueba para el clip"
    assert len(textos["youtube_shorts"]["hashtags"]) == 3

    contenido.editar(
        conexion,
        candidato,
        contenido.EdicionTexto(
            titulo="Un título de prueba para el clip",
            descripcion=None,
            copy_social=None,
            hashtags=["uno"],
            plataformas={"tiktok": {"titulo": None, "texto": "Texto propio de TikTok", "hashtags": ["tt"]}},
        ),
    )
    segundo = contenido.historial(conexion, candidato)
    assert segundo["plataformas"]["derivado"] is False
    assert segundo["plataformas"]["textos"]["tiktok"]["texto"] == "Texto propio de TikTok"
    assert segundo["plataformas"]["textos"]["tiktok"]["hashtags"] == ["#tt"]
    assert len(segundo["versiones"]) == 2, "Cada edición añade una versión: no se reescribe ninguna."

    # Una edición sin `plataformas` conserva las de la versión anterior.
    contenido.editar(
        conexion, candidato, contenido.EdicionTexto("Otro título", None, None, ["uno"])
    )
    assert contenido.historial(conexion, candidato)["plataformas"]["textos"]["tiktok"]["texto"] == "Texto propio de TikTok"

    with pytest.raises(Exception, match="no usa título propio"):
        contenido.editar(
            conexion, candidato,
            contenido.EdicionTexto("T", None, None, [], plataformas={"tiktok": {"titulo": "x", "texto": None}}),
        )
    with pytest.raises(Exception, match="supera"):
        contenido.editar(
            conexion, candidato,
            contenido.EdicionTexto("T", None, None, [], plataformas={"tiktok": {"texto": "x" * 301}}),
        )
    with pytest.raises(Exception, match="no existe"):
        contenido.editar(
            conexion, candidato, contenido.EdicionTexto("T", None, None, [], plataformas={"otra": {"texto": "x"}})
        )
    conexion.close()


def test_ajustar_los_limites_marca_el_contenido_como_desactualizado(configuracion, escenario):
    conexion = _conexion(escenario)
    candidato = escenario["candidato"]["id"]
    contenido.generar(conexion, candidato)
    assert contenido.historial(conexion, candidato)["desactualizado"] is False
    ajustes.guardar(conexion, candidato, 12_000, 20_000, "manual", None, None)
    assert contenido.historial(conexion, candidato)["desactualizado"] is True
    conexion.close()


def test_el_texto_por_plataforma_no_inventa_contenido():
    vigente = {"titulo": "Título", "descripcion": None, "copy_social": None, "hashtags": []}
    derivado = contenido.textos_derivados(vigente)
    assert derivado["tiktok"]["texto"] == "Título"
    assert derivado["youtube_shorts"]["texto"] is None
    assert derivado["instagram_reels"]["texto"] == "Título"
    largo = contenido._recortar("palabra " * 100, 30)
    assert largo is not None and len(largo) <= 30 and not largo.endswith(" ")
