"""API de contenido de texto (D-079): historial, generación, edición y errores HTTP."""

from tests.test_contenido import _escenario

API = "/api/v1"


def test_sin_contenido_el_historial_esta_vacio(cliente, configuracion):
    _, candidato = _escenario(configuracion)
    respuesta = cliente.get(f"{API}/candidatos/{candidato}/contenido")
    assert respuesta.status_code == 200
    cuerpo = respuesta.json()
    assert cuerpo["vigente"] is None and cuerpo["versiones"] == []
    assert cuerpo["desactualizado"] is False


def test_generar_responde_201_con_el_texto_y_su_origen(cliente, configuracion):
    _, candidato = _escenario(configuracion)
    respuesta = cliente.post(f"{API}/candidatos/{candidato}/contenido/generaciones")
    assert respuesta.status_code == 201
    cuerpo = respuesta.json()
    assert cuerpo["origen"] == "generado"
    assert cuerpo["fuente"] == "senales"
    assert cuerpo["titulo"].startswith("Fragmento ")
    assert any("No describe lo que ocurre" in aviso for aviso in cuerpo["avisos"])


def test_el_historial_muestra_la_version_vigente(cliente, configuracion):
    _, candidato = _escenario(configuracion)
    generada = cliente.post(f"{API}/candidatos/{candidato}/contenido/generaciones").json()
    cuerpo = cliente.get(f"{API}/candidatos/{candidato}/contenido").json()
    assert cuerpo["vigente"]["id"] == generada["id"]
    assert len(cuerpo["versiones"]) == 1


def test_editar_responde_201_con_origen_manual(cliente, configuracion):
    _, candidato = _escenario(configuracion)
    cliente.post(f"{API}/candidatos/{candidato}/contenido/generaciones")
    respuesta = cliente.post(
        f"{API}/candidatos/{candidato}/contenido/ediciones",
        json={"titulo": "Título propio", "descripcion": "Descripción propia.", "hashtags": ["clip"]},
    )
    assert respuesta.status_code == 201
    cuerpo = respuesta.json()
    assert cuerpo["origen"] == "manual"
    assert cuerpo["numero"] == 2
    assert cuerpo["hashtags"] == ["#clip"]


def test_editar_sin_titulo_responde_422(cliente, configuracion):
    _, candidato = _escenario(configuracion)
    respuesta = cliente.post(f"{API}/candidatos/{candidato}/contenido/ediciones", json={"titulo": "  "})
    assert respuesta.status_code == 422
    assert "título" in respuesta.json()["detalle"]


def test_generar_un_candidato_no_aceptado_responde_409(cliente, configuracion):
    conexion, candidato = _escenario(configuracion, aceptar=False)
    conexion.close()
    respuesta = cliente.post(f"{API}/candidatos/{candidato}/contenido/generaciones")
    assert respuesta.status_code == 409


def test_candidato_inexistente_responde_404(cliente):
    assert cliente.get(f"{API}/candidatos/999999/contenido").status_code == 404


def test_las_rutas_de_contenido_requieren_token(cliente, configuracion):
    _, candidato = _escenario(configuracion)
    sin_token = cliente.get(f"{API}/candidatos/{candidato}/contenido", headers={"X-ClipperAI-Token": ""})
    assert sin_token.status_code == 401
