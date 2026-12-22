"""Flujo de producción (D-105): estado por video, siguiente acción y procesamiento completo sin duplicados.

Todo SINTÉTICO: videos de prueba generados con FFmpeg y candidatos insertados en la base. Las comprobaciones con
Warzone y Warzone2 reales están en `validaciones/flujo_produccion/`.
"""

from pathlib import Path

import pytest

from app.core.configuracion import Configuracion
from app.db.conexion import conectar
from app.modules.produccion import service
from tests.ayudas import crear_proyecto, importar_video
from tests.conftest import requiere_ffmpeg
from tests.test_paquetes import _ejecutar_pendientes, escenario  # noqa: F401  (el fixture se usa por nombre)

API = "/api/v1"


@pytest.fixture
def configuracion(tmp_path: Path) -> Configuracion:
    # Sin modelo de Whisper a propósito, aunque el equipo tenga uno configurado en el entorno.
    return Configuracion(data_dir=tmp_path / "datos", iniciar_trabajos=False, modelos_whisper_dir=tmp_path / "sin_modelos")


def _trabajos(configuracion) -> list[tuple]:
    conexion = conectar(configuracion.ruta_base_datos)
    try:
        return [tuple(f) for f in conexion.execute("SELECT id, tipo, estado FROM trabajos ORDER BY id")]
    finally:
        conexion.close()


def _estado_video(cliente, proyecto: int, video: int) -> dict:
    respuesta = cliente.get(f"{API}/proyectos/{proyecto}/produccion", params={"video_id": video})
    assert respuesta.status_code == 200, respuesta.text
    return respuesta.json()["videos"][0]


def _etapas(estado: dict) -> dict[str, str]:
    return {e["id"]: e["estado"] for e in estado["etapas"]}


# --- Procesamiento completo con la cola real ------------------------------------------------------------------------

@requiere_ffmpeg
def test_procesar_encola_en_orden_no_duplica_y_termina_en_segundo_plano(cliente, configuracion, generar_video):
    proyecto = crear_proyecto(cliente)
    video = importar_video(cliente, proyecto, generar_video("flujo.mp4", audio=True, segundos=6)).json()["id"]
    estado = _estado_video(cliente, proyecto, video)
    assert [e["id"] for e in estado["etapas"]] == [
        "importado", "audio", "video", "contexto_visual", "transcripcion", "seleccion",
        "revision", "edicion", "contenido", "exportacion",
    ]
    assert estado["siguiente_accion"]["codigo"] == "procesar"

    primera = cliente.post(f"{API}/videos/{video}/produccion", json={"perfil_id": "gaming"})
    assert primera.status_code == 202, primera.text
    pasos = {p["paso"]: p for p in primera.json()["pasos"]}
    assert {k: pasos[k]["accion"] for k in ("audio", "video", "candidatos", "contexto_visual")} == dict.fromkeys(
        ("audio", "video", "candidatos", "contexto_visual"), "iniciado"
    )
    assert pasos["transcripcion"]["accion"] == "error" and pasos["transcripcion"]["detalle"]
    # La generación queda detrás de los dos análisis en la cola, que corre por orden de id.
    assert pasos["candidatos"]["trabajo_id"] > max(pasos["audio"]["trabajo_id"], pasos["video"]["trabajo_id"])

    en_cola = _estado_video(cliente, proyecto, video)
    assert _etapas(en_cola)["seleccion"] == "en_progreso" and "seleccion" in en_cola["en_curso"]
    assert en_cola["siguiente_accion"]["codigo"] == "esperar_candidatos"
    # Nada corre todavía (el worker está apagado en las pruebas): cada etapa dice que espera su turno.
    assert all(e["detalle"].startswith("En cola") for e in en_cola["etapas"] if e["estado"] == "en_progreso")
    # La bandera `en_cola` dice lo mismo sin depender del texto: solo las etapas en progreso que esperan su turno.
    assert all(e["en_cola"] for e in en_cola["etapas"] if e["estado"] == "en_progreso")
    assert not any(e["en_cola"] for e in en_cola["etapas"] if e["estado"] != "en_progreso")

    antes = _trabajos(configuracion)
    segunda = {p["paso"]: p for p in cliente.post(f"{API}/videos/{video}/produccion", json={"perfil_id": "gaming"}).json()["pasos"]}
    assert all(segunda[k]["accion"] == "en_curso" for k in ("audio", "video", "candidatos", "contexto_visual"))
    assert segunda["candidatos"]["trabajo_id"] == pasos["candidatos"]["trabajo_id"]
    # La generación individual tampoco duplica el trabajo en cola del mismo perfil.
    individual = cliente.post(f"{API}/videos/{video}/generaciones", json={"perfil_id": "gaming"})
    assert individual.status_code == 202 and individual.json()["trabajo_id"] == pasos["candidatos"]["trabajo_id"]
    assert _trabajos(configuracion) == antes

    assert _ejecutar_pendientes(configuracion) == 4
    final = _estado_video(cliente, proyecto, video)
    etapas = _etapas(final)
    assert etapas["audio"] == etapas["video"] == etapas["contexto_visual"] == etapas["seleccion"] == "completado"
    assert etapas["transcripcion"] == "no_iniciado"
    assert final["en_curso"] == []
    assert all(e["fecha"] for e in final["etapas"] if e["estado"] == "completado")

    tercera = {p["paso"]: p["accion"] for p in cliente.post(f"{API}/videos/{video}/produccion", json={"perfil_id": "gaming"}).json()["pasos"]}
    assert tercera == {
        "audio": "sin_cambios", "video": "sin_cambios", "candidatos": "sin_cambios",
        "contexto_visual": "sin_cambios", "transcripcion": "error",
    }
    assert len(_trabajos(configuracion)) == 4, "Lo ya hecho no se vuelve a encolar."


@requiere_ffmpeg
def test_pasos_opcionales_se_pueden_omitir(cliente, configuracion, generar_video):
    proyecto = crear_proyecto(cliente)
    video = importar_video(cliente, proyecto, generar_video("omitir.mp4", audio=True, segundos=3)).json()["id"]
    cuerpo = {"perfil_id": "gaming", "contexto_visual": False, "transcripcion": False}
    pasos = {p["paso"]: p["accion"] for p in cliente.post(f"{API}/videos/{video}/produccion", json=cuerpo).json()["pasos"]}
    assert pasos["contexto_visual"] == pasos["transcripcion"] == "omitido"
    assert {t[1] for t in _trabajos(configuracion)} == {"analisis_audio", "analisis_video", "generar_candidatos"}


@requiere_ffmpeg
def test_errores_de_la_peticion_no_encolan_nada(cliente, configuracion, generar_video):
    proyecto = crear_proyecto(cliente)
    ruta = generar_video("borrado.mp4", audio=True, segundos=2)
    video = importar_video(cliente, proyecto, ruta).json()["id"]
    assert cliente.post(f"{API}/videos/{video}/produccion", json={"perfil_id": "no_existe"}).status_code == 422
    assert cliente.post(f"{API}/videos/{video}/produccion", json={"perfil_id": "Mal-Id"}).status_code == 422
    ruta.unlink()
    respuesta = cliente.post(f"{API}/videos/{video}/produccion", json={"perfil_id": "gaming"})
    assert respuesta.status_code == 409
    assert _trabajos(configuracion) == []
    estado = _estado_video(cliente, proyecto, video)
    assert estado["siguiente_accion"]["codigo"] == "archivo_no_disponible"
    assert _etapas(estado)["importado"] == "atencion"
    assert cliente.get(f"{API}/proyectos/{proyecto}/produccion", params={"video_id": 999}).status_code == 422
    assert cliente.get(f"{API}/proyectos/999999/produccion").status_code == 404


# --- Estado con revisión, contenido y exportaciones (escenario de paquetes) ------------------------------------------

@requiere_ffmpeg
def test_estado_refleja_cada_etapa_sin_modificar_datos(cliente, escenario):
    conexion = conectar(escenario["configuracion"].ruta_base_datos)
    antes = [tuple(f) for f in conexion.execute("SELECT * FROM candidatos ORDER BY id")]
    proyecto = conexion.execute("SELECT proyecto_id FROM videos WHERE id = ?", (escenario["video"],)).fetchone()[0]
    datos = cliente.get(f"{API}/proyectos/{proyecto}/produccion").json()
    estado = datos["videos"][0]
    etapas = _etapas(estado)
    # A, B y D aceptados; C descartado. A con texto; A y B exportados; D con la exportación en cola.
    seleccion = cliente.get(f"{API}/proyectos/{proyecto}/seleccion", params={"video_id": escenario["video"]}).json()
    assert estado["conteos"] == {
        "detectados": 4, "recomendados": len(seleccion["seleccion"]), "recomendados_pendientes": 0, "pendientes": 0,
        "aceptados": 3, "descartados": 1, "editados": 0, "contenido_preparado": 1, "exportados": 2, "en_paquete": 0,
    }
    assert etapas["revision"] == "completado"
    assert etapas["edicion"] == "no_iniciado"
    assert etapas["contenido"] == "en_progreso"
    assert etapas["exportacion"] == "en_progreso"
    # La exportación en cola de D es un trabajo; la preparación de textos a medias no lo es.
    assert estado["en_curso"] == ["exportacion"]
    accion = estado["siguiente_accion"]
    assert accion["codigo"] == "preparar_contenido" and accion["destino"] == "editor"
    assert accion["candidato_id"] == escenario["b"]["id"] and accion["generacion_id"] == escenario["generacion"]
    assert datos["totales"]["aceptados"] == 3
    biblioteca = cliente.get(f"{API}/proyectos/{proyecto}/biblioteca").json()["indicadores"]
    assert biblioteca["exportados"] == estado["conteos"]["exportados"], "Las cifras coinciden con la biblioteca."
    assert [tuple(f) for f in conexion.execute("SELECT * FROM candidatos ORDER BY id")] == antes
    conexion.close()


@requiere_ffmpeg
def test_generacion_fallida_se_muestra_sin_ocultar_los_clips_existentes(cliente, escenario):
    conexion = conectar(escenario["configuracion"].ruta_base_datos)
    proyecto = conexion.execute("SELECT proyecto_id FROM videos WHERE id = ?", (escenario["video"],)).fetchone()[0]
    conexion.execute(
        "INSERT INTO trabajos (tipo, estado, payload_json, error) VALUES ('generar_candidatos', 'fallido', ?, ?)",
        (f'{{"video_id": {escenario["video"]}, "perfil_id": "gaming"}}', "El análisis de audio no está completo."),
    )
    conexion.commit()
    conexion.close()
    estado = _estado_video(cliente, proyecto, escenario["video"])
    seleccion = next(e for e in estado["etapas"] if e["id"] == "seleccion")
    assert seleccion["estado"] == "error" and "audio" in seleccion["detalle"] and seleccion["resultado"] is True
    assert estado["conteos"]["detectados"] == 4
    assert estado["siguiente_accion"]["codigo"] == "preparar_contenido"


# --- Siguiente acción (función pura) -----------------------------------------------------------------------------------

def _etapas_base(**estados) -> dict[str, dict]:
    base = dict(audio="completado", video="completado", seleccion="completado", contexto_visual="completado",
                transcripcion="completado")
    base.update(estados)
    return {k: {"estado": v} for k, v in base.items()}


def _clip(cid, revision="pendiente", contenido="no_iniciado", exportacion="no_disponible", paquete="no_disponible"):
    return {"id": cid, "generacion_id": 1, "estado_revision": revision, "contenido": {"estado": contenido},
            "exportacion": {"estado": exportacion}, "paquete": {"estado": paquete}}


def _conteos(clips, recomendados_pendientes=0):
    return {"recomendados_pendientes": recomendados_pendientes,
            "pendientes": sum(1 for c in clips if c["estado_revision"] == "pendiente")}


@pytest.mark.parametrize(
    ("etapas", "clips", "pendientes_rec", "codigo", "destino"),
    [
        (_etapas_base(audio="no_iniciado"), [], 0, "procesar", "procesar"),
        (_etapas_base(video="error"), [], 0, "reintentar_analisis", "procesar"),
        (_etapas_base(audio="en_progreso", seleccion="en_progreso"), [], 0, "esperar_candidatos", None),
        (_etapas_base(seleccion="no_iniciado"), [], 0, "generar_candidatos", "procesar"),
        (_etapas_base(seleccion="error"), [], 0, "reintentar_candidatos", "procesar"),
        (_etapas_base(), [], 0, "sin_candidatos", "procesar"),
        (_etapas_base(contexto_visual="en_progreso"), [_clip(1)], 1, "revisar_recomendados", "seleccion"),
        (_etapas_base(), [_clip(1)], 0, "revisar_candidatos", "revision"),
        (_etapas_base(), [_clip(1, "descartado")], 0, "sin_aceptados", "revision"),
        (_etapas_base(), [_clip(1, "aceptado", "completado", "no_iniciado")], 0, "exportar", "exportacion"),
        (_etapas_base(), [_clip(1, "aceptado", "completado", "en_progreso")], 0, "esperar_exportacion", "exportacion"),
        (_etapas_base(), [_clip(1, "aceptado", "completado", "completado", "no_iniciado")], 0, "crear_paquete", "exportacion"),
        (_etapas_base(), [_clip(1, "aceptado", "completado", "completado", "completado")], 0, "listo", "biblioteca"),
    ],
)
def test_siguiente_accion_sigue_el_orden_del_flujo(etapas, clips, pendientes_rec, codigo, destino):
    accion = service.siguiente_accion(True, etapas, clips, _conteos(clips, pendientes_rec))
    assert (accion["codigo"], accion["destino"]) == (codigo, destino)
    assert accion["texto"]


def test_con_clips_aceptados_se_sigue_con_ellos_aunque_queden_recomendados_pendientes():
    hecho = _clip(1, "aceptado", "completado", "completado", "completado")
    sin_exportar = [_clip(1, "aceptado", "completado", "no_iniciado"), _clip(2)]
    assert service.siguiente_accion(True, _etapas_base(), sin_exportar, _conteos(sin_exportar, 1))["codigo"] == "exportar"
    final = service.siguiente_accion(True, _etapas_base(), [hecho, _clip(2)], _conteos([hecho, _clip(2)], 1))
    assert final["codigo"] == "listo" and "Queda 1 recomendado sin revisar" in final["texto"]
    assert final["destino"] == "seleccion"


def test_contenido_va_antes_que_la_exportacion_y_apunta_al_clip():
    clips = [_clip(1, "aceptado", "completado", "completado", "completado"), _clip(2, "aceptado", "atencion")]
    accion = service.siguiente_accion(True, _etapas_base(), clips, _conteos(clips))
    assert accion["codigo"] == "preparar_contenido" and accion["candidato_id"] == 2


def test_sin_archivo_original_lo_dice_antes_que_nada():
    accion = service.siguiente_accion(False, _etapas_base(audio="no_iniciado"), [], _conteos([]))
    assert accion["codigo"] == "archivo_no_disponible" and accion["destino"] is None
