"""Exportación de candidatos a MP4 (D-078): recorte exacto, formatos, duplicados, lotes, errores y eliminación.

Estas pruebas ejecutan FFmpeg y FFprobe de verdad, sobre un video sintético de 120 s generado en cada prueba.
Requieren FFmpeg en PATH.
"""

import hashlib

import pytest

from app.core.rutas import RaizDatos
from app.db.conexion import conectar, transaccion_inmediata
from app.db.migraciones import aplicar_migraciones
from app.jobs import service as trabajos
from app.jobs.ejecutar import ejecutar
from app.modules.candidates import revision, service
from app.modules.exportacion import service as exportaciones
from app.modules.videos import service as videos
from app.modules.videos.ffprobe import leer_metadatos
from app.perfiles.cargador import cargar_perfiles
from tests.conftest import requiere_ffmpeg
from tests.ayudas_scoring import video_con_senales

GAMING = cargar_perfiles()["gaming"]
API = "/api/v1"
pytestmark = requiere_ffmpeg


def _ejecutar_pendientes(configuracion) -> int:
    """Ejecuta los trabajos en cola con el mismo camino que el worker. Devuelve cuántos ejecutó."""
    conexion = conectar(configuracion.ruta_base_datos)
    try:
        ejecutados = 0
        while True:
            token = f"tok-prueba-{ejecutados}-{trabajos.ahora_iso()}"
            trabajo = trabajos.reclamar_siguiente(conexion, token)
            if trabajo is None:
                return ejecutados
            ejecutar(trabajo, token, configuracion.ruta_base_datos, configuracion.data_dir, 5.0)
            ejecutados += 1
    finally:
        conexion.close()


@pytest.fixture
def escenario(configuracion, generar_video):
    """Un video real de 120 s con un candidato aceptado y su generación persistida."""
    conexion = conectar(configuracion.ruta_base_datos)
    aplicar_migraciones(conexion)
    real = generar_video("warzone_sintetico.mp4", audio=True, segundos=120)
    video = video_con_senales(
        conexion,
        rafagas_db=((15.0, 18.0, -10.0), (40.0, 45.0, -10.0), (90.0, 92.0, -12.0), (100.0, 104.0, -10.0)),
        movimiento_alto=(60, 75),
        escenas_ms=(16_000, 42_000, 91_000, 101_000),
    )
    # Los metadatos reflejan el archivo real, como lo harían la importación con FFprobe.
    conexion.execute(
        "UPDATE videos SET ruta_original = ?, ancho = 320, alto = 240, fps = 25.0 WHERE id = ?",
        (str(real), video),
    )
    conexion.commit()
    raiz = RaizDatos(configuracion.data_dir)
    calculo = service.calcular(conexion, video, GAMING)
    with transaccion_inmediata(conexion):
        generacion = service.persistir(conexion, raiz, video, None, calculo)
    propuestos = service.candidatos(conexion, generacion, "propuesto")
    assert len(propuestos) >= 1, "El escenario necesita un candidato propuesto."
    primero = propuestos[0]
    revision.revisar(conexion, primero["id"], "aceptado", "pendiente", None)
    rechazados = service.candidatos(conexion, generacion, "rechazado")
    conexion.close()
    return {
        "video": video,
        "generacion": generacion,
        "candidato": primero,
        "otro": rechazados[0] if rechazados else {"id": 0},
        "original": real,
        "configuracion": configuracion,
    }


def _sha256(ruta) -> str:
    return hashlib.sha256(ruta.read_bytes()).hexdigest()


def _meta(ruta, configuracion):
    return leer_metadatos(ruta, None, "windows", ruta.stat().st_size)


# --- Recorte, formatos e integridad -----------------------------------------------------------

def test_el_clip_original_tiene_la_duracion_exacta_del_candidato_y_la_resolucion_de_la_fuente(cliente, escenario):
    cand = escenario["candidato"]
    original = escenario["original"]
    antes = _sha256(original)
    respuesta = cliente.post(f"{API}/candidatos/{cand['id']}/exportaciones", json={"formato": "original"})
    assert respuesta.status_code == 202
    exp = respuesta.json()
    assert exp["existente"] is False and exp["estado"] == "en_cola"

    assert _ejecutar_pendientes(escenario["configuracion"]) == 1
    fila = cliente.get(f"{API}/exportaciones/{exp['id']}").json()
    assert fila["estado"] == "completado", fila["error"]
    assert fila["archivo_disponible"] is True
    assert (fila["ancho"], fila["alto"]) == (320, 240)
    assert fila["fps"] == pytest.approx(25.0, abs=0.05)
    assert abs(fila["duracion_ms"] - (cand["fin_ms"] - cand["inicio_ms"])) <= 250

    relativo = f"exportaciones/{fila['proyecto_id']}/{fila['video_id']}/{fila['generacion_id']}/{cand['id']}-original.mp4"
    salida = escenario["configuracion"].data_dir / relativo
    assert salida.is_file()
    assert _sha256(salida) == fila["archivo_sha256"]
    meta = _meta(salida, escenario["configuracion"])
    assert meta.codec_video == "h264" and meta.codec_audio == "aac", "El clip debe reproducirse con audio y video."
    assert _sha256(original) == antes, "El video original no debe cambiar."


def test_el_formato_vertical_es_9_16_con_la_duracion_del_candidato(cliente, escenario):
    cand = escenario["candidato"]
    exp = cliente.post(f"{API}/candidatos/{cand['id']}/exportaciones", json={"formato": "vertical_9_16"}).json()
    assert _ejecutar_pendientes(escenario["configuracion"]) == 1
    fila = cliente.get(f"{API}/exportaciones/{exp['id']}").json()
    assert fila["estado"] == "completado", fila["error"]
    assert (fila["ancho"], fila["alto"]) == (1080, 1920)
    assert fila["fps"] == pytest.approx(25.0, abs=0.05)
    assert abs(fila["duracion_ms"] - (cand["fin_ms"] - cand["inicio_ms"])) <= 250


def test_original_y_vertical_del_mismo_candidato_son_exportaciones_distintas(cliente, escenario):
    cand = escenario["candidato"]
    a = cliente.post(f"{API}/candidatos/{cand['id']}/exportaciones", json={"formato": "original"}).json()
    b = cliente.post(f"{API}/candidatos/{cand['id']}/exportaciones", json={"formato": "vertical_9_16"}).json()
    assert a["id"] != b["id"]
    assert _ejecutar_pendientes(escenario["configuracion"]) == 2
    assert cliente.get(f"{API}/exportaciones/{a['id']}").json()["estado"] == "completado"
    assert cliente.get(f"{API}/exportaciones/{b['id']}").json()["estado"] == "completado"


# --- Duplicados y lotes -----------------------------------------------------------------------

def test_pedir_otra_vez_devuelve_la_exportacion_existente_sin_crear_trabajo(cliente, escenario):
    cand = escenario["candidato"]
    primera = cliente.post(f"{API}/candidatos/{cand['id']}/exportaciones", json={"formato": "original"}).json()
    segunda = cliente.post(f"{API}/candidatos/{cand['id']}/exportaciones", json={"formato": "original"}).json()
    assert segunda["id"] == primera["id"] and segunda["existente"] is True
    assert _ejecutar_pendientes(escenario["configuracion"]) == 1
    tercera = cliente.post(f"{API}/candidatos/{cand['id']}/exportaciones", json={"formato": "original"}).json()
    assert tercera["id"] == primera["id"] and tercera["estado"] == "completado" and tercera["existente"] is True


def test_el_lote_no_duplica_candidatos_repetidos_y_reusa_los_existentes(cliente, escenario):
    cand = escenario["candidato"]
    respuesta = cliente.post(
        f"{API}/exportaciones/lote", json={"candidato_ids": [cand["id"], cand["id"]], "formato": "original"}
    )
    assert respuesta.status_code == 202
    filas = respuesta.json()
    assert len(filas) == 1 and filas[0]["existente"] is False
    otra_vez = cliente.post(f"{API}/exportaciones/lote", json={"candidato_ids": [cand["id"]], "formato": "original"}).json()
    assert otra_vez[0]["id"] == filas[0]["id"] and otra_vez[0]["existente"] is True
    assert _ejecutar_pendientes(escenario["configuracion"]) == 1

def test_un_lote_con_un_candidato_no_aceptado_no_crea_ninguna_exportacion(cliente, escenario, configuracion):
    cand, otro = escenario["candidato"], escenario["otro"]
    respuesta = cliente.post(
        f"{API}/exportaciones/lote", json={"candidato_ids": [cand["id"], otro["id"]], "formato": "original"}
    )
    assert respuesta.status_code == 409
    assert cliente.get(f"{API}/videos/{escenario['video']}/exportaciones").json() == []


def test_un_candidato_rechazado_no_se_exporta(cliente, escenario):
    rechazados = cliente.get(f"{API}/generaciones/{escenario['generacion']}/candidatos?origen=rechazado").json()
    assert rechazados
    assert cliente.post(f"{API}/candidatos/{rechazados[0]['id']}/exportaciones", json={"formato": "original"}).status_code == 409


def test_formato_no_admitido_y_candidato_inexistente_se_rechazan(cliente, escenario):
    cand = escenario["candidato"]
    assert cliente.post(f"{API}/candidatos/{cand['id']}/exportaciones", json={"formato": "gif"}).status_code == 422
    assert cliente.post(f"{API}/candidatos/999999/exportaciones", json={"formato": "original"}).status_code == 404
    assert cliente.post(f"{API}/exportaciones/lote", json={"candidato_ids": [], "formato": "original"}).status_code == 422


# --- Errores y estados ------------------------------------------------------------------------

def test_un_fallo_se_registra_y_permite_reintentar(cliente, escenario):
    cand = escenario["candidato"]
    original = escenario["original"]
    original.rename(original.with_name("movido.mp4"))
    try:
        exp = cliente.post(f"{API}/candidatos/{cand['id']}/exportaciones", json={"formato": "original"}).json()
        _ejecutar_pendientes(escenario["configuracion"])
        fallida = cliente.get(f"{API}/exportaciones/{exp['id']}").json()
        assert fallida["estado"] == "fallido"
        assert fallida["error"] and fallida["archivo_disponible"] is False
        assert cliente.get(f"{API}/exportaciones/{exp['id']}/archivo").status_code == 409
    finally:
        original.with_name("movido.mp4").rename(original)

    nueva = cliente.post(f"{API}/candidatos/{cand['id']}/exportaciones", json={"formato": "original"}).json()
    assert nueva["id"] != exp["id"] and nueva["existente"] is False
    assert _ejecutar_pendientes(escenario["configuracion"]) == 1
    assert cliente.get(f"{API}/exportaciones/{nueva['id']}").json()["estado"] == "completado"


def test_no_queda_ningun_temporal_tras_un_fallo(cliente, escenario):
    cand = escenario["candidato"]
    original = escenario["original"]
    original.rename(original.with_name("movido2.mp4"))
    try:
        cliente.post(f"{API}/candidatos/{cand['id']}/exportaciones", json={"formato": "vertical_9_16"})
        _ejecutar_pendientes(escenario["configuracion"])
    finally:
        original.with_name("movido2.mp4").rename(original)
    assert list((escenario["configuracion"].data_dir / "exportaciones").rglob("*.tmp")) == []
    assert list((escenario["configuracion"].data_dir / "exportaciones").rglob("*.mp4")) == []


# --- Persistencia, descarga y eliminación -----------------------------------------------------

def test_la_exportacion_persiste_y_se_descarga_como_mp4(cliente, escenario):
    cand = escenario["candidato"]
    exp = cliente.post(f"{API}/candidatos/{cand['id']}/exportaciones", json={"formato": "original"}).json()
    _ejecutar_pendientes(escenario["configuracion"])
    conexion = conectar(escenario["configuracion"].ruta_base_datos)
    try:
        tras_reinicio = exportaciones.obtener(conexion, exp["id"])
    finally:
        conexion.close()
    assert tras_reinicio["estado"] == "completado"
    assert tras_reinicio["candidato_id"] == cand["id"] and tras_reinicio["generacion_id"] == escenario["generacion"]
    assert tras_reinicio["inicio_ms"] == cand["inicio_ms"] and tras_reinicio["fin_ms"] == cand["fin_ms"]

    descarga = cliente.get(f"{API}/exportaciones/{exp['id']}/archivo")
    assert descarga.status_code == 200
    assert descarga.headers["content-type"].startswith("video/mp4")
    assert hashlib.sha256(descarga.content).hexdigest() == tras_reinicio["archivo_sha256"]
    assert descarga.content[4:8] == b"ftyp"


def test_la_lista_del_video_muestra_la_relacion_con_candidato_y_generacion(cliente, escenario):
    cand = escenario["candidato"]
    cliente.post(f"{API}/candidatos/{cand['id']}/exportaciones", json={"formato": "original"})
    listado = cliente.get(f"{API}/videos/{escenario['video']}/exportaciones").json()
    assert len(listado) == 1
    assert listado[0]["candidato_id"] == cand["id"]
    assert listado[0]["generacion_id"] == escenario["generacion"]
    assert listado[0]["video_id"] == escenario["video"]
    assert cliente.get(f"{API}/videos/999999/exportaciones").status_code == 404


def test_eliminar_el_video_borra_sus_clips_y_no_toca_el_original(cliente, escenario):
    cand = escenario["candidato"]
    exp = cliente.post(f"{API}/candidatos/{cand['id']}/exportaciones", json={"formato": "original"}).json()
    _ejecutar_pendientes(escenario["configuracion"])
    fila = cliente.get(f"{API}/exportaciones/{exp['id']}").json()
    clip = escenario["configuracion"].data_dir / (
        f"exportaciones/{fila['proyecto_id']}/{fila['video_id']}/{fila['generacion_id']}/{cand['id']}-original.mp4"
    )
    assert clip.is_file()
    original = escenario["original"]
    antes = _sha256(original)

    assert cliente.delete(f"{API}/videos/{escenario['video']}").status_code == 204
    assert not clip.exists()
    assert original.read_bytes() and _sha256(original) == antes


def test_no_se_puede_eliminar_el_video_con_una_exportacion_en_curso(cliente, escenario):
    cand = escenario["candidato"]
    cliente.post(f"{API}/candidatos/{cand['id']}/exportaciones", json={"formato": "original"})
    respuesta = cliente.delete(f"{API}/videos/{escenario['video']}")
    assert respuesta.status_code == 409
    assert cliente.get(f"{API}/videos/{escenario['video']}").status_code == 200
