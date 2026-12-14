"""API de perfiles y generaciones. Los trabajos no se ejecutan aquí: el worker está desactivado en el cliente."""

from app.db.conexion import conectar
from tests.ayudas import crear_proyecto, insertar_video_directo
from tests.ayudas_scoring import video_con_senales


def test_los_perfiles_se_listan_con_su_hash_y_sus_familias(cliente):
    respuesta = cliente.get("/api/v1/perfiles")
    assert respuesta.status_code == 200
    perfiles = {p["id"]: p for p in respuesta.json()}
    assert set(perfiles) == {"automatico", "gaming", "gaming_exp1"}
    assert len(perfiles["gaming"]["config_hash"]) == 64
    assert perfiles["gaming"]["familias_activas"] == ["audio", "movimiento", "escena"]


def test_pedir_generacion_sin_analisis_completos_es_conflicto(cliente, configuracion):
    proyecto = crear_proyecto(cliente)
    conexion = conectar(configuracion.ruta_base_datos)
    video = insertar_video_directo(conexion, proyecto, "sin-analisis.mp4")
    conexion.close()
    respuesta = cliente.post(f"/api/v1/videos/{video}/generaciones", json={"perfil_id": "gaming"})
    assert respuesta.status_code == 409


def test_pedir_un_perfil_que_no_existe_es_no_encontrado(cliente, configuracion):
    conexion = conectar(configuracion.ruta_base_datos)
    video = video_con_senales(conexion)
    conexion.close()
    respuesta = cliente.post(f"/api/v1/videos/{video}/generaciones", json={"perfil_id": "no_existe"})
    assert respuesta.status_code == 404


def test_un_perfil_con_formato_invalido_se_rechaza_antes(cliente):
    respuesta = cliente.post("/api/v1/videos/1/generaciones", json={"perfil_id": "Con Espacios"})
    assert respuesta.status_code == 422


def test_pedir_generacion_encola_un_trabajo(cliente, configuracion):
    conexion = conectar(configuracion.ruta_base_datos)
    video = video_con_senales(conexion)
    conexion.close()
    respuesta = cliente.post(f"/api/v1/videos/{video}/generaciones", json={"perfil_id": "gaming"})
    assert respuesta.status_code == 202
    assert respuesta.json()["trabajo_id"] > 0


def test_una_generacion_inexistente_no_se_encuentra(cliente):
    assert cliente.get("/api/v1/generaciones/999999").status_code == 404
    assert cliente.get("/api/v1/generaciones/999999/candidatos").status_code == 404


def test_la_lista_de_generaciones_de_un_video_sin_generaciones_viene_vacia(cliente, configuracion):
    conexion = conectar(configuracion.ruta_base_datos)
    video = video_con_senales(conexion)
    conexion.close()
    assert cliente.get(f"/api/v1/videos/{video}/generaciones").json() == []
