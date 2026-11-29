"""Reanálisis y trazabilidad (D-065, D-066): comparación de parámetros e implementación en `_iniciar_uno`.

Usa el mismo camino que producción: el lanzador crea un trabajo y reserva el análisis dentro de su transacción.
"""

import hashlib

from app.composicion import registrar
from app.core.huella import huella_de_directorios
from app.core.rutas import RaizDatos
from app.db.conexion import conectar, transaccion_inmediata
from app.db.migraciones import aplicar_migraciones
from app.jobs import service as trabajos
from app.modules.analisis import repository as repo_analisis
from app.modules.analisis import service as analisis
from app.modules.analisis.service import _iniciar_uno, canonico_y_hash
from app.modules.candidates import service as candidatos
from app.perfiles.cargador import cargar_perfiles
from tests.ayudas_scoring import IMPLEMENTACION, PARAMETROS, VERSION, video_con_senales

registrar()
GAMING = cargar_perfiles()["gaming"]


def _lanzador(parametros, implementacion):
    def lanzar(conexion, video_id):
        return trabajos.crear(
            conexion,
            "diagnostico_espera",
            {"segundos": 0},
            (),
            al_insertar=lambda c, trabajo_id: analisis.reservar_para_trabajo(
                c, video_id, "audio", VERSION, trabajo_id, parametros=parametros, implementacion=implementacion
            ),
        )

    return lanzar


def _base(tmp_path):
    conexion = conectar(tmp_path / "bd.sqlite")
    aplicar_migraciones(conexion)
    return conexion


def _audio(conexion, video):
    return conexion.execute(
        "SELECT * FROM analisis WHERE video_id = ? AND analizador = 'audio'", (video,)
    ).fetchone()


def _senales_audio(conexion, video):
    return conexion.execute(
        "SELECT COUNT(*) FROM senales WHERE analisis_id = ?", (_audio(conexion, video)["id"],)
    ).fetchone()[0]


def test_misma_configuracion_no_reanaliza(tmp_path):
    conexion = _base(tmp_path)
    video = video_con_senales(conexion)
    resultado = _iniciar_uno(
        conexion, video, "audio", _lanzador(PARAMETROS, IMPLEMENTACION), lambda: (PARAMETROS, IMPLEMENTACION)
    )
    assert resultado.accion == "sin_cambios"
    assert _senales_audio(conexion, video) > 0


def test_un_cambio_de_parametros_se_detecta_y_reanaliza(tmp_path):
    conexion = _base(tmp_path)
    video = video_con_senales(conexion)
    nuevos = {**PARAMETROS, "ventana_ms": 400}
    resultado = _iniciar_uno(
        conexion, video, "audio", _lanzador(nuevos, IMPLEMENTACION), lambda: (nuevos, IMPLEMENTACION)
    )
    assert resultado.accion == "iniciado"
    assert "parametros" in resultado.detalle
    assert _audio(conexion, video)["parametros_hash"] == canonico_y_hash(nuevos)[1]


def test_el_resultado_anterior_queda_en_el_historial_sin_sus_senales(tmp_path):
    conexion = _base(tmp_path)
    video = video_con_senales(conexion)
    anterior_hash = canonico_y_hash(PARAMETROS)[1]
    nuevos = {**PARAMETROS, "ventana_ms": 400}
    _iniciar_uno(conexion, video, "audio", _lanzador(nuevos, IMPLEMENTACION), lambda: (nuevos, IMPLEMENTACION))

    historial = conexion.execute(
        "SELECT parametros_hash, implementacion_sha256, estado_final, motivo_reemplazo "
        "FROM analisis_ejecuciones WHERE analisis_id = ?",
        (_audio(conexion, video)["id"],),
    ).fetchall()
    assert len(historial) == 1
    assert historial[0]["parametros_hash"] == anterior_hash
    assert historial[0]["implementacion_sha256"] == IMPLEMENTACION
    assert historial[0]["estado_final"] == "completado"
    assert historial[0]["motivo_reemplazo"] == "parametros"
    assert _senales_audio(conexion, video) == 0


def test_un_cambio_de_implementacion_se_detecta_aunque_los_parametros_sean_iguales(tmp_path):
    conexion = _base(tmp_path)
    video = video_con_senales(conexion)
    otra = hashlib.sha256(b"codigo-modificado").hexdigest()
    resultado = _iniciar_uno(
        conexion, video, "audio", _lanzador(PARAMETROS, otra), lambda: (PARAMETROS, otra)
    )
    assert resultado.accion == "iniciado"
    assert "implementacion" in resultado.detalle
    assert "parametros" not in resultado.detalle


def test_un_registro_anterior_sin_trazabilidad_no_se_invalida(tmp_path):
    conexion = _base(tmp_path)
    video = video_con_senales(conexion)
    conexion.execute(
        "UPDATE analisis SET parametros_hash = NULL, implementacion_sha256 = NULL WHERE video_id = ?", (video,)
    )
    conexion.commit()
    resultado = _iniciar_uno(
        conexion, video, "audio", _lanzador(PARAMETROS, IMPLEMENTACION), lambda: (PARAMETROS, IMPLEMENTACION)
    )
    assert resultado.accion == "sin_cambios"
    assert "sin trazabilidad" in resultado.detalle
    assert _senales_audio(conexion, video) > 0


def test_sin_configuracion_a_comparar_se_mantiene_el_comportamiento_anterior(tmp_path):
    conexion = _base(tmp_path)
    video = video_con_senales(conexion)
    resultado = _iniciar_uno(conexion, video, "audio", _lanzador(PARAMETROS, IMPLEMENTACION), None)
    assert resultado.accion == "sin_cambios"


def test_reanalizar_no_borra_las_generaciones_anteriores(tmp_path):
    conexion = _base(tmp_path)
    video = video_con_senales(conexion, escenas_ms=(42_000,), rafagas_db=((40.0, 45.0, -10.0),))
    raiz = RaizDatos(tmp_path)
    calculo = candidatos.calcular(conexion, video, GAMING)
    with transaccion_inmediata(conexion):
        generacion = candidatos.persistir(conexion, raiz, video, None, calculo)
    antes = candidatos.detalle(conexion, raiz, generacion)

    nuevos = {**PARAMETROS, "ventana_ms": 400}
    _iniciar_uno(conexion, video, "audio", _lanzador(nuevos, IMPLEMENTACION), lambda: (nuevos, IMPLEMENTACION))

    despues = candidatos.detalle(conexion, raiz, generacion)
    assert despues["integridad"] == "ok"
    assert despues["archivo_sha256"] == antes["archivo_sha256"]
    assert despues["entradas_vigentes"] is None  # El análisis está en curso: no hay entradas completas que comparar.

    # Cuando el análisis termina con señales nuevas, la generación anterior deja de coincidir.
    audio = _audio(conexion, video)["id"]
    repo_analisis.insertar_senales(conexion, [(audio, "energia_audio", 999_999, 1_000_199, 0.5, 1.0)])
    analisis.completar_consolidacion(conexion, audio, (), VERSION)
    conexion.commit()
    assert candidatos.detalle(conexion, raiz, generacion)["entradas_vigentes"] is False
    assert conexion.execute("SELECT COUNT(*) FROM generaciones WHERE id = ?", (generacion,)).fetchone()[0] == 1


def test_la_huella_es_estable_y_cambia_con_el_contenido(tmp_path):
    carpeta = tmp_path / "paquete_a"
    carpeta.mkdir()
    (carpeta / "modulo.py").write_text("x = 1\n", encoding="utf-8")
    primera = huella_de_directorios((str(carpeta),))
    assert primera == huella_de_directorios((str(carpeta),))

    otra = tmp_path / "paquete_b"
    otra.mkdir()
    (otra / "modulo.py").write_text("x = 2\n", encoding="utf-8")
    assert huella_de_directorios((str(otra),)) != primera
    assert len(primera) == 64


def test_la_huella_ignora_las_cachés_de_python(tmp_path):
    carpeta = tmp_path / "paquete_c"
    (carpeta / "__pycache__").mkdir(parents=True)
    (carpeta / "modulo.py").write_text("y = 1\n", encoding="utf-8")
    base = huella_de_directorios((str(carpeta),))
    (carpeta / "__pycache__" / "modulo.cpython-312.pyc").write_bytes(b"cambio")
    assert huella_de_directorios((str(carpeta),)) == base


def test_las_configuraciones_vigentes_de_los_analizadores_incluyen_huella(tmp_path):
    from app.composicion import configuraciones

    for nombre, configuracion in configuraciones().items():
        parametros, huella = configuracion()
        assert isinstance(parametros, dict) and parametros, nombre
        assert len(huella) == 64, nombre
