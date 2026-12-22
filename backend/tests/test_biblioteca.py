"""Biblioteca de clips (D-102): estados reales, indicadores, filtros, orden, paginación y errores.

Usa el escenario de `test_paquetes`: A aceptado con original y vertical y texto editado a mano, B aceptado solo con
original y sin texto, C exportado y después descartado, D aceptado con la exportación en cola. Se añade E pendiente.
"""

from app.db.conexion import conectar, transaccion_inmediata
from tests import ayudas_transcripcion
from tests.test_paquetes import (  # noqa: F401  (los fixtures se usan por nombre)
    API,
    _crear_y_ejecutar,
    escenario,
    pytestmark,
)


def _biblioteca(cliente, proyecto_id: int = 1, **parametros) -> dict:
    respuesta = cliente.get(f"{API}/proyectos/{proyecto_id}/biblioteca", params=parametros)
    assert respuesta.status_code == 200, respuesta.text
    return respuesta.json()


def _por_id(datos: dict) -> dict[int, dict]:
    return {c["id"]: c for c in datos["clips"]}


def _proyecto(escenario) -> int:
    conexion = conectar(escenario["configuracion"].ruta_base_datos)
    try:
        return conexion.execute("SELECT proyecto_id FROM videos WHERE id = ?", (escenario["video"],)).fetchone()[0]
    finally:
        conexion.close()


def _agregar_pendiente(escenario) -> int:
    conexion = conectar(escenario["configuracion"].ruta_base_datos)
    try:
        with transaccion_inmediata(conexion):
            cursor = conexion.execute(
                "INSERT INTO candidatos (generacion_id, video_id, origen, inicio_ms, fin_ms, nucleo_inicio_ms, "
                "nucleo_fin_ms, segundos_evento_json, puntuacion, nivel, razon, desglose_json, familias_json, "
                "eventos_json, advertencias_json, estado_revision) VALUES (?, ?, 'propuesto', 500000, 512000, 502000, "
                "510000, '[]', 95.0, 'alta', 'Pico.', '{}', '{}', '[]', '[]', 'pendiente')",
                (escenario["generacion"], escenario["video"]),
            )
        return int(cursor.lastrowid)
    finally:
        conexion.close()


def test_estados_de_cada_clip_salen_de_los_datos_reales(cliente, escenario):
    e = _agregar_pendiente(escenario)
    clips = _por_id(_biblioteca(cliente, _proyecto(escenario), tamano=100))
    a, b, c, d = (clips[escenario[k]["id"]] for k in "abcd")

    assert a["estado_revision"] == "aceptado"
    assert a["exportacion"]["estado"] == "completado"
    assert a["exportacion"]["formatos"] == {"original": "listo", "vertical_9_16": "listo"}
    assert a["contenido"]["estado"] == "completado" and a["contenido"]["origen"] == "manual"
    assert a["edicion"]["estado"] == "no_iniciado"
    assert a["subtitulos"]["estado"] == "no_disponible"
    assert a["paquete"]["estado"] == "no_iniciado", "Todavía no se creó ningún ZIP."

    assert b["exportacion"]["formatos"]["vertical_9_16"] == "sin_exportar"
    assert b["contenido"]["estado"] == "no_iniciado", "Sin versión guardada no hay contenido preparado."

    assert c["estado_revision"] == "descartado"
    assert c["exportacion"]["estado"] == "no_disponible", "Un descartado no cuenta como exportado aunque tenga MP4."
    assert d["exportacion"]["estado"] == "en_progreso"
    assert clips[e]["estado_revision"] == "pendiente" and clips[e]["paquete"]["estado"] == "no_disponible"


def test_indicadores_cuentan_cada_candidato_una_vez(cliente, escenario):
    _agregar_pendiente(escenario)
    datos = _biblioteca(cliente, _proyecto(escenario))
    por_recomendacion = datos["indicadores"].pop("por_recomendacion")  # D-104: una categoría por candidato.
    assert sum(por_recomendacion.values()) == 5
    assert datos["indicadores"] == {
        "total": 5,
        "pendientes": 1,
        "aceptados": 3,
        "descartados": 1,
        "editados": 0,
        "exportados": 2,
        "contenido_preparado": 1,
        "con_subtitulos": 0,
        "con_paquete": 0,
        "requieren_atencion": 0,
    }
    assert datos["indicadores"]["total"] == datos["total"] == len(datos["clips"])


def test_editar_limites_pide_exportar_de_nuevo_y_no_cuenta_como_exportado(cliente, escenario):
    a = escenario["a"]
    proyecto = _proyecto(escenario)
    assert cliente.post(f"{API}/candidatos/{a['id']}/ajustes", json={"inicio_ms": 61_000, "fin_ms": 88_000}).status_code == 201
    clip = _por_id(_biblioteca(cliente, proyecto))[a["id"]]
    assert clip["edicion"] == {"estado": "completado", "ajustes": 1}
    assert clip["limites"]["inicio_ms"] == 61_000 and clip["limites"]["duracion_ms"] == 27_000
    assert clip["exportacion"]["estado"] == "atencion"
    assert "otros límites" in clip["exportacion"]["detalle"]
    indicadores = _biblioteca(cliente, proyecto)["indicadores"]
    assert indicadores["exportados"] == 1 and indicadores["editados"] == 1 and indicadores["requieren_atencion"] == 1


def test_paquete_disponible_solo_con_los_limites_vigentes(cliente, escenario):
    proyecto = _proyecto(escenario)
    fila = _crear_y_ejecutar(cliente, escenario)
    assert fila["estado"] == "completado", fila["error"]
    clips = _por_id(_biblioteca(cliente, proyecto))
    a, b, d = (clips[escenario[k]["id"]] for k in "abd")
    assert a["paquete"] == {"estado": "completado", "paquete_id": fila["id"], "creado": fila["creado"], "detalle": None}
    assert b["paquete"]["estado"] == "completado"
    assert d["paquete"]["estado"] == "no_iniciado", "D no estaba exportado: no entró en el ZIP."

    cliente.post(f"{API}/candidatos/{escenario['a']['id']}/ajustes", json={"inicio_ms": 62_000, "fin_ms": 88_000})
    a2 = _por_id(_biblioteca(cliente, proyecto))[escenario["a"]["id"]]
    assert a2["paquete"]["estado"] == "atencion" and a2["paquete"]["paquete_id"] == fila["id"]


def test_subtitulos_disponibles_con_transcripcion_completa(cliente, escenario):
    conexion = conectar(escenario["configuracion"].ruta_base_datos)
    try:
        ayudas_transcripcion.insertar(conexion, escenario["video"], 0, 600_000, palabras=((61_000, 61_500, "hola"),))
    finally:
        conexion.close()
    clips = _por_id(_biblioteca(cliente, _proyecto(escenario)))
    assert clips[escenario["a"]["id"]]["subtitulos"]["estado"] == "completado"
    assert clips[escenario["b"]["id"]]["subtitulos"]["estado"] == "no_disponible"
    assert "no tiene palabras" in clips[escenario["b"]["id"]]["subtitulos"]["detalle"]


def test_filtros_se_combinan(cliente, escenario):
    proyecto = _proyecto(escenario)
    _agregar_pendiente(escenario)
    assert {c["id"] for c in _biblioteca(cliente, proyecto, revision="aceptado")["clips"]} == {
        escenario[k]["id"] for k in "abd"
    }
    exportados = _biblioteca(cliente, proyecto, exportado="true")
    assert {c["id"] for c in exportados["clips"]} == {escenario["a"]["id"], escenario["b"]["id"]}
    combinados = _biblioteca(cliente, proyecto, exportado="true", contenido="true")
    assert [c["id"] for c in combinados["clips"]] == [escenario["a"]["id"]]
    assert combinados["indicadores"]["total"] == 5, "Los indicadores son del proyecto, no del filtro."
    assert _biblioteca(cliente, proyecto, revision="descartado", exportado="true")["clips"] == []
    assert [c["id"] for c in _biblioteca(cliente, proyecto, buscar=str(escenario["a"]["id"]))["clips"]][0] == escenario["a"]["id"]
    assert _biblioteca(cliente, proyecto, video_id=escenario["video"])["total"] == 5
    assert _biblioteca(cliente, proyecto, perfil="gaming")["total"] == 5
    assert _biblioteca(cliente, proyecto, perfil="otro")["total"] == 0


def test_orden_y_paginacion(cliente, escenario):
    proyecto = _proyecto(escenario)
    e = _agregar_pendiente(escenario)
    por_puntuacion = _biblioteca(cliente, proyecto, orden="puntuacion", direccion="desc")["clips"]
    assert por_puntuacion[0]["id"] == e, "E tiene la puntuación más alta (95)."
    por_estado = _biblioteca(cliente, proyecto, orden="estado")["clips"]
    assert por_estado[0]["estado_revision"] == "pendiente" and por_estado[-1]["estado_revision"] == "descartado"
    ids = [c["id"] for c in _biblioteca(cliente, proyecto, orden="id")["clips"]]
    assert ids == sorted(ids)
    duraciones = [c["limites"]["duracion_ms"] for c in _biblioteca(cliente, proyecto, orden="duracion")["clips"]]
    assert duraciones == sorted(duraciones)

    pagina1 = _biblioteca(cliente, proyecto, tamano=2, pagina=1)
    pagina3 = _biblioteca(cliente, proyecto, tamano=2, pagina=3)
    assert pagina1["paginas"] == 3 and pagina1["total"] == 5
    assert len(pagina1["clips"]) == 2 and len(pagina3["clips"]) == 1
    assert {c["id"] for c in pagina1["clips"]}.isdisjoint({c["id"] for c in pagina3["clips"]})


def test_fecha_de_modificacion_refleja_la_ultima_accion(cliente, escenario):
    proyecto = _proyecto(escenario)
    antes = _por_id(_biblioteca(cliente, proyecto))[escenario["b"]["id"]]["modificado"]
    cliente.post(
        f"{API}/candidatos/{escenario['b']['id']}/contenido/ediciones", json={"titulo": "Nuevo", "hashtags": []}
    )
    despues = _por_id(_biblioteca(cliente, proyecto))[escenario["b"]["id"]]["modificado"]
    assert despues > antes


def test_errores(cliente, escenario):
    proyecto = _proyecto(escenario)
    assert cliente.get(f"{API}/proyectos/999999/biblioteca").status_code == 404
    assert cliente.get(f"{API}/proyectos/{proyecto}/biblioteca", params={"orden": "nada"}).status_code == 422
    assert cliente.get(f"{API}/proyectos/{proyecto}/biblioteca", params={"tamano": 101}).status_code == 422
    assert cliente.get(f"{API}/proyectos/{proyecto}/biblioteca", params={"buscar": "a;b"}).status_code == 422
    sin_token = cliente.get(f"{API}/proyectos/{proyecto}/biblioteca", headers={"X-ClipperAI-Token": ""})
    assert sin_token.status_code == 401


def test_la_biblioteca_no_escribe_en_la_base(cliente, escenario):
    ruta = escenario["configuracion"].ruta_base_datos
    conexion = conectar(ruta)
    try:
        contar = lambda: conexion.execute("SELECT total_changes()").fetchone()[0]  # noqa: E731
        tablas = ("revisiones", "ajustes_clip", "contenidos_clip", "exportaciones", "paquetes", "trabajos")
        antes = {t: conexion.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in tablas}
        _biblioteca(cliente, _proyecto(escenario))
        despues = {t: conexion.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in tablas}
        assert antes == despues
        assert contar() == 0
    finally:
        conexion.close()
