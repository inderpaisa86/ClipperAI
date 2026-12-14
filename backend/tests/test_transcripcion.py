"""Transcripción local (D-084): modelo no disponible, intervalos, persistencia, SRT, desfases de tiempo y limpieza.

El motor real no se ejecuta aquí. Un adaptador falso con la misma forma de `transcribir` devuelve segmentos fijos, así
la prueba comprueba la tarea completa (cola, audio por FFmpeg, persistencia y SRT) sin depender del modelo.
La medición con el modelo real está en docs/planificacion/informe_transcripcion_local.md.
"""

import hashlib
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.configuracion import Configuracion
from app.db.conexion import conectar, transaccion_inmediata
from app.db.migraciones import aplicar_migraciones
from app.jobs import service as trabajos
from app.jobs.ejecutar import ejecutar
from app.main import ENCABEZADO_TOKEN, crear_aplicacion
from app.modules.transcripcion import tarea
from app.modules.transcripcion.adaptador import ResultadoTranscripcion, SegmentoBruto
from app.modules.transcripcion.modelos import modelo_disponible
from tests.ayudas_scoring import video_con_senales
from tests.conftest import requiere_ffmpeg

API = "/api/v1"
pytestmark = requiere_ffmpeg


def _modelo_falso(directorio: Path, nombre: str = "base") -> None:
    carpeta = directorio / nombre
    carpeta.mkdir(parents=True, exist_ok=True)
    for archivo in ("model.bin", "config.json", "tokenizer.json"):
        (carpeta / archivo).write_bytes(b"falso")


class AdaptadorFalso:
    """Imita AdaptadorFasterWhisper. Los segmentos se fijan por prueba."""

    segmentos: list[SegmentoBruto] = []

    def __init__(self, ruta_modelo: Path, hilos: int) -> None:
        self.ruta = ruta_modelo

    def transcribir(self, audio, progreso, cancelado):
        progreso(50)
        cancelado()
        return ResultadoTranscripcion(idioma="es", probabilidad_idioma=0.97, segmentos=list(type(self).segmentos))


def _ejecutar_pendientes(configuracion) -> int:
    conexion = conectar(configuracion.ruta_base_datos)
    try:
        ejecutados = 0
        while True:
            token = f"tok-transcripcion-{ejecutados}-{trabajos.ahora_iso()}"
            trabajo = trabajos.reclamar_siguiente(conexion, token)
            if trabajo is None:
                return ejecutados
            ejecutar(trabajo, token, configuracion.ruta_base_datos, configuracion.data_dir, 5.0)
            ejecutados += 1
    finally:
        conexion.close()


@pytest.fixture
def entorno(tmp_path, generar_video, monkeypatch):
    """Video real con audio, modelo falso en un directorio propio y un cliente con esa configuración."""
    modelos = tmp_path / "modelos"
    _modelo_falso(modelos, "base")
    monkeypatch.setenv("CLIPPERAI_MODELOS_WHISPER_DIR", str(modelos))
    monkeypatch.setattr(tarea, "AdaptadorFasterWhisper", AdaptadorFalso)
    configuracion = Configuracion(data_dir=tmp_path / "datos", iniciar_trabajos=False, modelos_whisper_dir=modelos)
    aplicacion = crear_aplicacion(configuracion)
    fuente = generar_video("fuente.mp4", audio=True, segundos=25)
    conexion = conectar(configuracion.ruta_base_datos)
    aplicar_migraciones(conexion)
    video = video_con_senales(conexion, duracion_s=25)
    conexion.execute("UPDATE videos SET ruta_original = ? WHERE id = ?", (str(fuente), video))
    conexion.commit()
    conexion.close()
    with TestClient(aplicacion, base_url="http://127.0.0.1:8000") as cliente:
        cliente.headers[ENCABEZADO_TOKEN] = aplicacion.state.token
        yield {"cliente": cliente, "video": video, "configuracion": configuracion, "modelos": modelos}


def _solicitar(entorno, cuerpo=None):
    return entorno["cliente"].post(f"{API}/videos/{entorno['video']}/transcripciones", json=cuerpo or {})


# --- Modelo disponible y no disponible ------------------------------------------------------------


def test_el_estado_del_modelo_indica_si_esta_descargado(entorno):
    estado = entorno["cliente"].get(f"{API}/transcripcion/modelo").json()
    assert estado == {"modelo": "base", "disponible": True, "mensaje": None}


def test_sin_modelo_la_solicitud_se_rechaza_con_instruccion_y_no_crea_trabajo(tmp_path, generar_video, monkeypatch):
    vacio = tmp_path / "vacio"
    vacio.mkdir()
    monkeypatch.setenv("CLIPPERAI_MODELOS_WHISPER_DIR", str(vacio))
    configuracion = Configuracion(data_dir=tmp_path / "datos", iniciar_trabajos=False, modelos_whisper_dir=vacio)
    aplicacion = crear_aplicacion(configuracion)
    conexion = conectar(configuracion.ruta_base_datos)
    aplicar_migraciones(conexion)
    video = video_con_senales(conexion, duracion_s=25)
    conexion.close()
    with TestClient(aplicacion, base_url="http://127.0.0.1:8000") as cliente:
        cliente.headers[ENCABEZADO_TOKEN] = aplicacion.state.token
        estado = cliente.get(f"{API}/transcripcion/modelo").json()
        respuesta = cliente.post(f"{API}/videos/{video}/transcripciones", json={})
    assert estado["disponible"] is False
    assert "modelos" in estado["mensaje"] and "base" in estado["mensaje"]
    assert respuesta.status_code == 503
    assert "no está descargado" in respuesta.json()["detalle"]
    assert modelo_disponible(vacio, "base") is False


# --- Intervalos -----------------------------------------------------------------------------------


def test_un_intervalo_fuera_de_la_duracion_o_invertido_responde_422(entorno):
    assert _solicitar(entorno, {"inicio_ms": 5000, "fin_ms": 5000}).status_code == 422
    assert _solicitar(entorno, {"inicio_ms": 0, "fin_ms": 26_000}).status_code == 422


# --- Tarea completa --------------------------------------------------------------------------------


def test_transcribe_persiste_segmentos_con_tiempos_del_video_y_genera_srt(entorno, monkeypatch):
    AdaptadorFalso.segmentos = [
        SegmentoBruto(0, 2000, "Hola a todos."),
        SegmentoBruto(2500, 4500, "Vamos allá."),
    ]
    cliente = entorno["cliente"]
    respuesta = _solicitar(entorno, {"inicio_ms": 10_000, "fin_ms": 20_000})
    assert respuesta.status_code == 202
    transcripcion = respuesta.json()
    assert _ejecutar_pendientes(entorno["configuracion"]) == 1

    fila = cliente.get(f"{API}/transcripciones/{transcripcion['id']}").json()
    assert fila["estado"] == "completado", fila["error"]
    assert fila["idioma"] == "es" and fila["segmentos"] == 2
    assert fila["resumen"]["motor"].startswith("faster-whisper")

    segmentos = cliente.get(f"{API}/transcripciones/{transcripcion['id']}/segmentos").json()
    assert [(s["inicio_ms"], s["fin_ms"]) for s in segmentos] == [(10_000, 12_000), (12_500, 14_500)]

    srt_respuesta = cliente.get(f"{API}/transcripciones/{transcripcion['id']}/srt")
    assert srt_respuesta.status_code == 200
    assert srt_respuesta.headers["content-type"].startswith("application/x-subrip")
    texto = srt_respuesta.content.decode("utf-8")
    assert texto.startswith("1\n00:00:10,000 --> 00:00:12,000\nHola a todos.\n")
    assert "00:00:12,500 --> 00:00:14,500\nVamos allá." in texto
    assert hashlib.sha256(srt_respuesta.content).hexdigest() == fila["srt_sha256"]


def test_los_segmentos_se_recuperan_por_intervalo_para_un_candidato(entorno):
    AdaptadorFalso.segmentos = [
        SegmentoBruto(0, 2000, "Primero."),
        SegmentoBruto(4000, 6000, "Segundo."),
        SegmentoBruto(9000, 11000, "Tercero."),
    ]
    transcripcion = _solicitar(entorno, {"inicio_ms": 0, "fin_ms": 12_000}).json()
    _ejecutar_pendientes(entorno["configuracion"])
    texto = entorno["cliente"].get(
        f"{API}/transcripciones/{transcripcion['id']}/segmentos", params={"inicio_ms": 3000, "fin_ms": 7000}
    ).json()
    assert [s["texto"] for s in texto] == ["Segundo."]


def test_sin_voz_la_transcripcion_falla_y_no_deja_srt_vacio(entorno):
    AdaptadorFalso.segmentos = []
    transcripcion = _solicitar(entorno, {"inicio_ms": 0, "fin_ms": 5000}).json()
    _ejecutar_pendientes(entorno["configuracion"])
    fila = entorno["cliente"].get(f"{API}/transcripciones/{transcripcion['id']}").json()
    assert fila["estado"] == "fallido"
    assert "No se detectó voz" in fila["error"]
    assert fila["srt_disponible"] is False
    assert entorno["cliente"].get(f"{API}/transcripciones/{transcripcion['id']}/srt").status_code == 409


def test_pedir_otra_transcripcion_con_una_activa_devuelve_la_existente(entorno):
    AdaptadorFalso.segmentos = [SegmentoBruto(0, 1000, "Uno.")]
    primera = _solicitar(entorno, {"inicio_ms": 0, "fin_ms": 5000}).json()
    segunda = _solicitar(entorno, {"inicio_ms": 0, "fin_ms": 5000}).json()
    assert segunda["id"] == primera["id"] and segunda["existente"] is True
    _ejecutar_pendientes(entorno["configuracion"])


def test_eliminar_el_video_borra_su_srt(entorno):
    AdaptadorFalso.segmentos = [SegmentoBruto(0, 1000, "Uno.")]
    transcripcion = _solicitar(entorno, {"inicio_ms": 0, "fin_ms": 5000}).json()
    _ejecutar_pendientes(entorno["configuracion"])
    ruta = entorno["configuracion"].data_dir / "transcripciones" / str(entorno["video"]) / f"{transcripcion['id']}.srt"
    assert ruta.is_file()
    assert entorno["cliente"].delete(f"{API}/videos/{entorno['video']}").status_code == 204
    assert not ruta.exists()


def test_transcripcion_desconocida_responde_404(entorno):
    assert entorno["cliente"].get(f"{API}/transcripciones/999999").status_code == 404
    assert entorno["cliente"].get(f"{API}/transcripciones/999999/srt").status_code == 404


def test_la_tarea_guarda_la_confianza_de_segmentos_y_palabras(entorno):
    from app.modules.transcripcion.adaptador import PalabraBruta

    AdaptadorFalso.segmentos = [
        SegmentoBruto(
            0,
            2000,
            "Hola a todos.",
            palabras=(PalabraBruta(0, 800, "Hola", 0.9), PalabraBruta(900, 1200, "a", 0.5), PalabraBruta(1300, 2000, "todos.", 0.7)),
            avg_logprob=-0.45,
            no_speech_prob=0.08,
        ),
        SegmentoBruto(2500, 4500, "Vamos allá."),
    ]
    transcripcion = _solicitar(entorno, {"inicio_ms": 10_000, "fin_ms": 20_000}).json()
    _ejecutar_pendientes(entorno["configuracion"])

    conexion = conectar(entorno["configuracion"].ruta_base_datos)
    try:
        segmentos = conexion.execute(
            "SELECT texto, inicio_ms, avg_logprob, no_speech_prob FROM segmentos_transcripcion "
            "WHERE transcripcion_id = ? ORDER BY indice",
            (transcripcion["id"],),
        ).fetchall()
        palabras = conexion.execute(
            "SELECT texto, probabilidad FROM palabras_transcripcion WHERE transcripcion_id = ? ORDER BY indice",
            (transcripcion["id"],),
        ).fetchall()
    finally:
        conexion.close()
    assert [tuple(s) for s in segmentos] == [
        ("Hola a todos.", 10_000, -0.45, 0.08),
        ("Vamos allá.", 12_500, None, None),
    ]
    assert [tuple(p) for p in palabras] == [("Hola", 0.9), ("a", 0.5), ("todos.", 0.7)]
