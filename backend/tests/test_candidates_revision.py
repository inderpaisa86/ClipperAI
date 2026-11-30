"""Revisión humana de candidatos (D-077): decisiones, historial, conflictos y persistencia."""

import sqlite3

import pytest

from app.core.rutas import RaizDatos
from app.db.conexion import conectar, transaccion_inmediata
from app.db.migraciones import aplicar_migraciones
from app.modules.candidates import service
from app.modules.videos import service as videos
from app.perfiles.cargador import cargar_perfiles
from tests.ayudas_scoring import video_con_senales

GAMING = cargar_perfiles()["gaming"]
API = "/api/v1"


def _generacion(configuracion, perfil=GAMING):
    """Crea un video con señales sintéticas y una generación persistida. Devuelve (video, generacion, propuesto_id)."""
    conexion = conectar(configuracion.ruta_base_datos)
    try:
        video = video_con_senales(
            conexion,
            rafagas_db=((40.0, 45.0, -10.0), (90.0, 92.0, -12.0)),
            movimiento_alto=(60, 75),
            escenas_ms=(42_000, 91_000),
        )
        calculo = service.calcular(conexion, video, perfil)
        with transaccion_inmediata(conexion):
            generacion = service.persistir(conexion, RaizDatos(configuracion.data_dir), video, None, calculo)
        propuestos = service.candidatos(conexion, generacion, "propuesto")
        return video, generacion, propuestos
    finally:
        conexion.close()


def _revisar(cliente, candidato, decision, esperado="pendiente", comentario=None):
    cuerpo = {"decision": decision, "estado_esperado": esperado}
    if comentario is not None:
        cuerpo["comentario"] = comentario
    return cliente.post(f"{API}/candidatos/{candidato}/revisiones", json=cuerpo)


def test_un_candidato_propuesto_empieza_pendiente_y_la_generacion_resume_la_revision(cliente, configuracion):
    _, generacion, propuestos = _generacion(configuracion)
    assert propuestos and all(c["estado_revision"] == "pendiente" for c in propuestos)
    resumen = cliente.get(f"{API}/generaciones/{generacion}").json()
    assert resumen["revision"] == {"pendiente": len(propuestos), "aceptado": 0, "descartado": 0}


def test_aceptar_y_descartar_actualizan_el_estado_y_el_resumen(cliente, configuracion):
    _, generacion, propuestos = _generacion(configuracion)
    primero = propuestos[0]["id"]
    respuesta = _revisar(cliente, primero, "aceptado", comentario="  Buen momento  ")
    assert respuesta.status_code == 201
    cuerpo = respuesta.json()
    assert cuerpo["candidato"]["estado_revision"] == "aceptado"
    assert cuerpo["candidato"]["generacion_id"] == generacion
    assert cuerpo["revision"]["comentario"] == "Buen momento"
    assert cuerpo["revision"]["estado_anterior"] == "pendiente"

    lista = cliente.get(f"{API}/generaciones/{generacion}/candidatos?origen=propuesto").json()
    assert {c["id"]: c["estado_revision"] for c in lista}[primero] == "aceptado"
    assert cliente.get(f"{API}/generaciones/{generacion}").json()["revision"]["aceptado"] == 1


def test_el_comentario_es_opcional_y_vacio_se_guarda_como_nulo(cliente, configuracion):
    _, _, propuestos = _generacion(configuracion)
    respuesta = _revisar(cliente, propuestos[0]["id"], "descartado", comentario="   ")
    assert respuesta.status_code == 201
    assert respuesta.json()["revision"]["comentario"] is None


def test_el_historial_conserva_cada_cambio_en_orden_y_encadenado(cliente, configuracion):
    _, _, propuestos = _generacion(configuracion)
    candidato = propuestos[0]["id"]
    assert _revisar(cliente, candidato, "aceptado", "pendiente").status_code == 201
    assert _revisar(cliente, candidato, "descartado", "aceptado", "Me lo pensé mejor").status_code == 201
    assert _revisar(cliente, candidato, "pendiente", "descartado").status_code == 201

    historial = cliente.get(f"{API}/candidatos/{candidato}/revisiones").json()
    assert [(h["estado_anterior"], h["decision"]) for h in historial] == [
        ("pendiente", "aceptado"), ("aceptado", "descartado"), ("descartado", "pendiente"),
    ]
    assert historial[1]["comentario"] == "Me lo pensé mejor"
    assert [h["id"] for h in historial] == sorted(h["id"] for h in historial)


def test_repetir_la_misma_decision_es_un_conflicto_y_no_duplica_el_historial(cliente, configuracion):
    _, _, propuestos = _generacion(configuracion)
    candidato = propuestos[0]["id"]
    assert _revisar(cliente, candidato, "aceptado").status_code == 201
    # Doble clic: la segunda petición todavía creía que estaba pendiente.
    assert _revisar(cliente, candidato, "aceptado", "pendiente").status_code == 409
    # Misma decisión con el estado correcto.
    assert _revisar(cliente, candidato, "aceptado", "aceptado").status_code == 409
    assert len(cliente.get(f"{API}/candidatos/{candidato}/revisiones").json()) == 1


def test_una_decision_basada_en_un_estado_viejo_se_rechaza(cliente, configuracion):
    _, _, propuestos = _generacion(configuracion)
    candidato = propuestos[0]["id"]
    assert _revisar(cliente, candidato, "descartado").status_code == 201  # Otra pestaña.
    respuesta = _revisar(cliente, candidato, "aceptado", "pendiente")
    assert respuesta.status_code == 409
    assert "descartado" in respuesta.json()["detalle"]
    estado = {c["id"]: c["estado_revision"] for c in cliente.get(f"{API}/generaciones/{propuestos[0]['generacion_id']}/candidatos").json()}
    assert estado[candidato] == "descartado"


def test_un_candidato_inexistente_es_404_en_decision_e_historial(cliente):
    assert _revisar(cliente, 999999, "aceptado").status_code == 404
    assert cliente.get(f"{API}/candidatos/999999/revisiones").status_code == 404


def test_los_rechazos_no_se_pueden_revisar(cliente, configuracion):
    _, generacion, _ = _generacion(configuracion)
    rechazados = cliente.get(f"{API}/generaciones/{generacion}/candidatos?origen=rechazado").json()
    assert rechazados, "La prueba necesita al menos un rechazo guardado."
    respuesta = _revisar(cliente, rechazados[0]["id"], "aceptado")
    assert respuesta.status_code == 409
    assert cliente.get(f"{API}/candidatos/{rechazados[0]['id']}/revisiones").json() == []


def test_datos_invalidos_se_rechazan_con_422(cliente, configuracion):
    _, _, propuestos = _generacion(configuracion)
    candidato = propuestos[0]["id"]
    assert cliente.post(f"{API}/candidatos/{candidato}/revisiones", json={"decision": "quizas", "estado_esperado": "pendiente"}).status_code == 422
    assert cliente.post(f"{API}/candidatos/{candidato}/revisiones", json={"decision": "aceptado"}).status_code == 422
    assert _revisar(cliente, candidato, "aceptado", comentario="x" * 501).status_code == 422
    assert cliente.post(f"{API}/candidatos/0/revisiones", json={"decision": "aceptado", "estado_esperado": "pendiente"}).status_code == 422
    assert cliente.get(f"{API}/candidatos/{candidato}/revisiones").json() == []


def test_la_decision_persiste_despues_de_reiniciar(configuracion, tmp_path):
    from fastapi.testclient import TestClient

    from app.main import ENCABEZADO_TOKEN, crear_aplicacion

    def abrir():
        aplicacion = crear_aplicacion(configuracion)
        cliente = TestClient(aplicacion, base_url="http://127.0.0.1:8000")
        return aplicacion, cliente

    aplicacion, primero = abrir()
    with primero as http:
        http.headers[ENCABEZADO_TOKEN] = aplicacion.state.token
        _, generacion, propuestos = _generacion(configuracion)
        assert _revisar(http, propuestos[0]["id"], "aceptado", comentario="Se queda").status_code == 201

    aplicacion, segundo = abrir()
    with segundo as http:
        http.headers[ENCABEZADO_TOKEN] = aplicacion.state.token
        lista = http.get(f"{API}/generaciones/{generacion}/candidatos?origen=propuesto").json()
        assert {c["id"]: c["estado_revision"] for c in lista}[propuestos[0]["id"]] == "aceptado"
        historial = http.get(f"{API}/candidatos/{propuestos[0]['id']}/revisiones").json()
        assert [(h["decision"], h["comentario"]) for h in historial] == [("aceptado", "Se queda")]


def test_la_revision_no_toca_la_generacion_ni_sus_hashes(cliente, configuracion):
    _, generacion, propuestos = _generacion(configuracion)
    antes = cliente.get(f"{API}/generaciones/{generacion}").json()
    _revisar(cliente, propuestos[0]["id"], "aceptado")
    despues = cliente.get(f"{API}/generaciones/{generacion}").json()
    for clave in ("huella_logica", "archivo_sha256", "integridad", "entradas_digest", "config_hash", "rechazos"):
        assert antes[clave] == despues[clave]
    assert despues["integridad"] == "ok"


def test_el_historial_no_se_puede_modificar(cliente, configuracion):
    _, _, propuestos = _generacion(configuracion)
    conexion = conectar(configuracion.ruta_base_datos)
    try:
        from app.modules.candidates import revision

        revision.revisar(conexion, propuestos[0]["id"], "aceptado", "pendiente", None)
        with pytest.raises(sqlite3.DatabaseError):
            conexion.execute("UPDATE revisiones SET decision = 'descartado'")
        with pytest.raises(sqlite3.IntegrityError):
            conexion.execute(
                "INSERT INTO revisiones (candidato_id, decision, estado_anterior) VALUES (?, 'aceptado', 'aceptado')",
                (propuestos[0]["id"],),
            )
    finally:
        conexion.close()


def test_eliminar_el_video_borra_sus_revisiones_con_sus_candidatos(cliente, configuracion):
    video, _, propuestos = _generacion(configuracion)
    _revisar(cliente, propuestos[0]["id"], "aceptado")
    conexion = conectar(configuracion.ruta_base_datos)
    try:
        videos.eliminar(conexion, RaizDatos(configuracion.data_dir), video)
        assert conexion.execute("SELECT COUNT(*) FROM revisiones").fetchone()[0] == 0
    finally:
        conexion.close()


def test_la_migracion_0008_conserva_las_generaciones_existentes(tmp_path):
    conexion = conectar(tmp_path / "v7.sqlite")
    assert aplicar_migraciones(conexion, hasta=7) == 7
    video = video_con_senales(conexion)
    calculo = service.calcular(conexion, video, GAMING)
    with transaccion_inmediata(conexion):
        generacion = service.persistir(conexion, RaizDatos(tmp_path), video, None, calculo)
    antes = service.candidatos(conexion, generacion, None)
    assert aplicar_migraciones(conexion) == 11
    assert service.candidatos(conexion, generacion, None) == antes
    assert conexion.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
