"""Persistencia de generaciones: migración 0007, archivo de características, integridad y reproducibilidad."""

import json

import pytest

from app.core.errores import Conflicto, NoEncontrado
from app.core.rutas import RaizDatos
from app.db.conexion import conectar, transaccion_inmediata
from app.db.migraciones import aplicar_migraciones
from app.modules.analisis import repository as repo_analisis
from app.modules.candidates import almacenamiento, service
from app.modules.videos import service as videos
from app.perfiles.cargador import cargar_perfiles
from tests.ayudas import insertar_video_directo
from tests.ayudas_scoring import video_con_senales

GAMING = cargar_perfiles()["gaming"]


def _base(tmp_path, nombre="bd.sqlite"):
    conexion = conectar(tmp_path / nombre)
    aplicar_migraciones(conexion)
    return conexion


def _generar(conexion, raiz, video, perfil=GAMING):
    calculo = service.calcular(conexion, video, perfil)
    with transaccion_inmediata(conexion):
        generacion = service.persistir(conexion, raiz, video, None, calculo)
    return generacion, calculo


def _escena_rica(conexion):
    return video_con_senales(
        conexion,
        rafagas_db=((40.0, 45.0, -10.0), (90.0, 92.0, -12.0)),
        movimiento_alto=(60, 75),
        escenas_ms=(42_000, 91_000),
    )


def test_migracion_0007_conserva_analisis_previos_y_anade_las_tablas(tmp_path):
    conexion = conectar(tmp_path / "v6.sqlite")
    assert aplicar_migraciones(conexion, hasta=6) == 6
    proyecto = conexion.execute("INSERT INTO proyectos (nombre) VALUES ('p')").lastrowid
    video = insertar_video_directo(conexion, proyecto, "v.mp4")
    conexion.execute(
        "INSERT INTO analisis (video_id, analizador, version_analizador, estado) VALUES (?, 'audio', '1.0.0', 'completado')",
        (video,),
    )
    conexion.commit()

    assert aplicar_migraciones(conexion) == 11

    fila = conexion.execute("SELECT estado, implementacion_sha256 FROM analisis WHERE video_id = ?", (video,)).fetchone()
    assert tuple(fila) == ("completado", None)
    tablas = {r[0] for r in conexion.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    assert {"generaciones", "candidatos", "analisis_ejecuciones"} <= tablas
    assert conexion.execute("PRAGMA integrity_check").fetchone()[0] == "ok"


def test_la_generacion_escribe_un_archivo_integro_y_sus_candidatos(tmp_path):
    conexion = _base(tmp_path)
    video = _escena_rica(conexion)
    raiz = RaizDatos(tmp_path)
    generacion, calculo = _generar(conexion, raiz, video)

    detalle = service.detalle(conexion, raiz, generacion)
    assert detalle["integridad"] == "ok"
    assert detalle["entradas_vigentes"] is True
    assert detalle["perfil_version"] == GAMING.version
    assert detalle["algoritmo_version"] == "1.1.0"
    assert detalle["archivo_relativo"] == f"work/{video}/scoring/{generacion}.json.gz"

    documento = almacenamiento.leer_documento(raiz, detalle["archivo_relativo"])
    assert documento["generacion_id"] == generacion
    assert documento["perfil"]["config_hash"] == detalle["config_hash"]
    assert set(documento["pesos_efectivos"]) == {"contraste_audio", "salto_audio", "movimiento_relativo",
                                                 "episodios_escena", "cambio_brillo", "contraste_tras_silencio"}
    assert "senales_originales" in documento and documento["senales_originales"]["audio"]
    assert len(documento["puntuacion_bruta"]) == calculo.n

    total = len(calculo.propuestos) + len(calculo.rechazados)
    listados = service.candidatos(conexion, generacion, None)
    assert len(listados) == total
    for candidato in listados:
        assert candidato["inicio_ms"] < candidato["fin_ms"]
        if candidato["origen"] == "rechazado":
            assert candidato["motivo_rechazo"]
        else:
            assert candidato["nivel"] in {"alta", "media", "baja"}


def test_alterar_el_archivo_se_detecta_por_su_hash(tmp_path):
    conexion = _base(tmp_path)
    video = _escena_rica(conexion)
    raiz = RaizDatos(tmp_path)
    generacion, _ = _generar(conexion, raiz, video)
    ruta = raiz.resolver(service.detalle(conexion, raiz, generacion)["archivo_relativo"])
    ruta.write_bytes(ruta.read_bytes() + b" ")
    assert service.detalle(conexion, raiz, generacion)["integridad"] == "alterado"


def test_un_archivo_ausente_se_marca_como_ausente(tmp_path):
    conexion = _base(tmp_path)
    video = _escena_rica(conexion)
    raiz = RaizDatos(tmp_path)
    generacion, _ = _generar(conexion, raiz, video)
    raiz.resolver(service.detalle(conexion, raiz, generacion)["archivo_relativo"]).unlink()
    assert service.detalle(conexion, raiz, generacion)["integridad"] == "ausente"


def test_las_mismas_entradas_dan_los_mismos_candidatos_y_una_generacion_nueva(tmp_path):
    conexion = _base(tmp_path)
    video = _escena_rica(conexion)
    raiz = RaizDatos(tmp_path)
    primera, _ = _generar(conexion, raiz, video)
    sha_primera = service.detalle(conexion, raiz, primera)["archivo_sha256"]
    segunda, _ = _generar(conexion, raiz, video)

    assert primera != segunda
    assert service.detalle(conexion, raiz, primera)["entradas_digest"] == service.detalle(conexion, raiz, segunda)["entradas_digest"]
    antes = [(c["inicio_ms"], c["fin_ms"], c["puntuacion"]) for c in service.candidatos(conexion, primera, None)]
    despues = [(c["inicio_ms"], c["fin_ms"], c["puntuacion"]) for c in service.candidatos(conexion, segunda, None)]
    assert antes == despues
    assert service.detalle(conexion, raiz, primera)["archivo_sha256"] == sha_primera


def test_una_generacion_no_se_modifica_al_crear_otra(tmp_path):
    conexion = _base(tmp_path)
    video = _escena_rica(conexion)
    raiz = RaizDatos(tmp_path)
    primera, _ = _generar(conexion, raiz, video)
    antes = service.detalle(conexion, raiz, primera)
    _generar(conexion, raiz, video, GAMING.model_copy(update={"umbral_minimo": 45}))
    despues = service.detalle(conexion, raiz, primera)
    assert antes == despues


def test_cambiar_una_senal_de_entrada_se_refleja_como_entradas_no_vigentes(tmp_path):
    conexion = _base(tmp_path)
    video = _escena_rica(conexion)
    raiz = RaizDatos(tmp_path)
    generacion, _ = _generar(conexion, raiz, video)
    audio = conexion.execute(
        "SELECT id FROM analisis WHERE video_id = ? AND analizador = 'audio'", (video,)
    ).fetchone()["id"]
    repo_analisis.insertar_senales(conexion, [(audio, "energia_audio", 999_999, 1_000_199, 0.5, 1.0)])
    conexion.commit()
    assert service.detalle(conexion, raiz, generacion)["entradas_vigentes"] is False


def test_sin_analisis_completos_no_se_crea_la_generacion(tmp_path):
    conexion = _base(tmp_path)
    proyecto = conexion.execute("INSERT INTO proyectos (nombre) VALUES ('p')").lastrowid
    video = insertar_video_directo(conexion, proyecto, "vacio.mp4")
    with pytest.raises(Conflicto):
        service.crear(conexion, video, "gaming", {"gaming": GAMING})


def test_un_perfil_inexistente_no_se_puede_pedir(tmp_path):
    conexion = _base(tmp_path)
    video = _escena_rica(conexion)
    with pytest.raises(NoEncontrado):
        service.crear(conexion, video, "no_existe", {"gaming": GAMING})


def test_borrar_el_video_borra_sus_generaciones_y_su_carpeta_de_archivos(tmp_path):
    conexion = _base(tmp_path)
    video = _escena_rica(conexion)
    raiz = RaizDatos(tmp_path)
    generacion, _ = _generar(conexion, raiz, video)
    ruta = raiz.resolver(service.detalle(conexion, raiz, generacion)["archivo_relativo"])
    assert ruta.exists()

    videos.eliminar(conexion, raiz, video)

    assert not ruta.exists()
    assert conexion.execute("SELECT COUNT(*) FROM generaciones WHERE id = ?", (generacion,)).fetchone()[0] == 0
