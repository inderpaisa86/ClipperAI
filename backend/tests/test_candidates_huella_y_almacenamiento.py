"""Huella lógica (D-073), archivo comprimido sin pérdida (D-074) y limpieza de archivos de scoring (D-075)."""

import os
import sqlite3
import subprocess
import sys
import zlib
from pathlib import Path

import numpy as np
import pytest

from app.core.rutas import RaizDatos
from app.db.conexion import conectar, transaccion_inmediata
from app.db.migraciones import aplicar_migraciones
from app.modules.candidates import almacenamiento, huella_logica, service
from app.modules.videos import service as videos
from app.perfiles.cargador import cargar_perfiles
from app.perfiles.modelo import canonico
from tests.ayudas_scoring import video_con_senales

GAMING = cargar_perfiles()["gaming"]
AUTOMATICO = cargar_perfiles()["automatico"]
HACE_DOS_HORAS = 7200


def _base(tmp_path):
    conexion = conectar(tmp_path / "bd.sqlite")
    aplicar_migraciones(conexion)
    return conexion


def _video(conexion):
    return video_con_senales(
        conexion,
        rafagas_db=((40.0, 45.0, -10.0), (90.0, 92.0, -12.0)),
        movimiento_alto=(60, 75),
        escenas_ms=(42_000, 91_000),
    )


def _generar(conexion, raiz, video, perfil=GAMING):
    calculo = service.calcular(conexion, video, perfil)
    with transaccion_inmediata(conexion):
        return service.persistir(conexion, raiz, video, None, calculo)


def _envejecer(ruta: Path, segundos: int = HACE_DOS_HORAS) -> None:
    antes = ruta.stat().st_mtime - segundos
    os.utime(ruta, (antes, antes))


# --- Huella lógica ----------------------------------------------------------------------------

def test_dos_generaciones_con_las_mismas_entradas_comparten_huella_logica_pero_no_el_archivo(tmp_path):
    conexion = _base(tmp_path)
    video = _video(conexion)
    raiz = RaizDatos(tmp_path)
    primera = service.detalle(conexion, raiz, _generar(conexion, raiz, video))
    segunda = service.detalle(conexion, raiz, _generar(conexion, raiz, video))

    assert primera["id"] != segunda["id"]
    assert len(primera["huella_logica"]) == 64
    assert primera["huella_logica"] == segunda["huella_logica"]
    assert primera["archivo_sha256"] != segunda["archivo_sha256"]  # El archivo lleva id y fecha.


def test_otro_perfil_da_otra_huella_logica(tmp_path):
    conexion = _base(tmp_path)
    video = _video(conexion)
    raiz = RaizDatos(tmp_path)
    gaming = service.detalle(conexion, raiz, _generar(conexion, raiz, video, GAMING))
    automatico = service.detalle(conexion, raiz, _generar(conexion, raiz, video, AUTOMATICO))
    assert gaming["huella_logica"] != automatico["huella_logica"]


def test_un_cambio_en_la_configuracion_del_perfil_cambia_la_huella_logica(tmp_path):
    conexion = _base(tmp_path)
    video = _video(conexion)
    raiz = RaizDatos(tmp_path)
    base = service.detalle(conexion, raiz, _generar(conexion, raiz, video, GAMING))
    otro = service.detalle(conexion, raiz, _generar(conexion, raiz, video, GAMING.model_copy(update={"umbral_minimo": 41})))
    assert base["huella_logica"] != otro["huella_logica"]


def test_la_huella_logica_no_depende_del_video_ni_de_los_identificadores(tmp_path):
    """Dos videos con las mismas señales dan el mismo contenido lógico aunque cambien los ids de análisis."""
    conexion = _base(tmp_path)
    raiz = RaizDatos(tmp_path)
    huellas = []
    for _ in range(2):
        video = _video(conexion)
        huellas.append(service.detalle(conexion, raiz, _generar(conexion, raiz, video))["huella_logica"])
    assert huellas[0] == huellas[1]


def test_el_redondeo_a_seis_decimales_absorbe_diferencias_minimas():
    base = {"a": [0.1234564, 1.0, -0.0], "b": {"x": np.float64(2.5000001)}}
    casi = {"a": [0.1234561, 1.0, 0.0], "b": {"x": 2.5}}
    assert huella_logica.calcular(base) == huella_logica.calcular(casi)
    distinto = {"a": [0.123457, 1.0, 0.0], "b": {"x": 2.5}}
    assert huella_logica.calcular(distinto) != huella_logica.calcular(casi)


def test_la_huella_ignora_el_orden_de_las_claves_y_normaliza_los_no_finitos():
    assert huella_logica.calcular({"a": 1, "b": 2}) == huella_logica.calcular({"b": 2, "a": 1})
    assert huella_logica.redondear(float("nan")) is None
    assert huella_logica.redondear(np.array([0.5, 1.0000001])) == [0.5, 1.0]
    with pytest.raises(TypeError):
        huella_logica.redondear(object())


def test_el_orden_de_los_candidatos_no_cambia_la_huella():
    def candidato(inicio):
        return {"origen": "propuesto", "inicio_ms": inicio, "fin_ms": inicio + 1000, "nucleo_inicio_ms": inicio, "nucleo_fin_ms": inicio + 500}

    def contenido(candidatos):
        return huella_logica.contenido_logico(
            algoritmo_version="1", agregacion={}, perfil={}, entradas_digest="x", pesos_efectivos={},
            normalizacion={}, duracion_s=1, puntuacion_bruta=[], puntuacion_suavizada=[], candidatos=candidatos, rechazos={},
        )

    assert huella_logica.calcular(contenido([candidato(0), candidato(5000)])) == huella_logica.calcular(
        contenido([candidato(5000), candidato(0)])
    )


# --- Archivo comprimido -----------------------------------------------------------------------

def test_el_archivo_comprimido_se_recupera_exactamente_y_su_hash_es_el_de_los_bytes_almacenados(tmp_path):
    conexion = _base(tmp_path)
    video = _video(conexion)
    raiz = RaizDatos(tmp_path)
    calculo = service.calcular(conexion, video, GAMING)
    with transaccion_inmediata(conexion):
        generacion = service.persistir(conexion, raiz, video, None, calculo)
    detalle = service.detalle(conexion, raiz, generacion)
    almacenado = raiz.resolver(detalle["archivo_relativo"]).read_bytes()

    assert almacenado[:2] == b"\x1f\x8b"
    assert almacenamiento.sha256(almacenado) == detalle["archivo_sha256"]
    original = almacenamiento.descomprimir(almacenado)
    esperado = canonico(service._documento(generacion, video, _creado(conexion, generacion), calculo)).encode("utf-8")
    assert original == esperado
    assert len(almacenado) < len(original)
    assert almacenamiento.comprimir(original) == almacenado  # Determinista: no lleva fecha ni nombre.


def _creado(conexion, generacion):
    return conexion.execute("SELECT creado FROM generaciones WHERE id = ?", (generacion,)).fetchone()["creado"]


def test_la_compresion_conserva_todas_las_senales_originales(tmp_path):
    conexion = _base(tmp_path)
    video = _video(conexion)
    raiz = RaizDatos(tmp_path)
    calculo = service.calcular(conexion, video, GAMING)
    with transaccion_inmediata(conexion):
        generacion = service.persistir(conexion, raiz, video, None, calculo)
    documento = almacenamiento.leer_documento(raiz, service.detalle(conexion, raiz, generacion)["archivo_relativo"])
    assert documento["senales_originales"]["audio"] == [list(f) for f in calculo.entradas["audio"]["senales"]]
    assert documento["senales_originales"]["video"] == [list(f) for f in calculo.entradas["video"]["senales"]]
    assert len(documento["puntuacion_bruta"]) == calculo.n
    assert documento["agregacion"] == service.AGREGACION


def test_un_archivo_comprimido_corrupto_se_detecta(tmp_path):
    conexion = _base(tmp_path)
    video = _video(conexion)
    raiz = RaizDatos(tmp_path)
    generacion = _generar(conexion, raiz, video)
    ruta = raiz.resolver(service.detalle(conexion, raiz, generacion)["archivo_relativo"])
    datos = bytearray(ruta.read_bytes())
    datos[len(datos) // 2] ^= 0xFF
    ruta.write_bytes(bytes(datos))
    assert service.detalle(conexion, raiz, generacion)["integridad"] == "alterado"
    with pytest.raises((OSError, EOFError, zlib.error)):
        almacenamiento.leer_documento(raiz, service.detalle(conexion, raiz, generacion)["archivo_relativo"])


def test_los_candidatos_guardan_su_nucleo_y_los_cinco_segundos(tmp_path):
    conexion = _base(tmp_path)
    video = _video(conexion)
    raiz = RaizDatos(tmp_path)
    generacion = _generar(conexion, raiz, video)
    candidatos = service.candidatos(conexion, generacion, None)
    assert candidatos
    for c in candidatos:
        assert c["nucleo_inicio_ms"] < c["nucleo_fin_ms"]
        assert 1 <= len(c["segundos_evento"]) <= 5
        assert all(c["nucleo_inicio_ms"] <= s * 1000 < c["nucleo_fin_ms"] for s in c["segundos_evento"])
        assert ("nucleo_corto" in c["advertencias"]) == ((c["nucleo_fin_ms"] - c["nucleo_inicio_ms"]) < 5000)
        assert sum(c["desglose"].values()) == pytest.approx(c["puntuacion"], abs=1e-4)


def test_la_huella_logica_es_obligatoria_en_la_base(tmp_path):
    conexion = _base(tmp_path)
    video = _video(conexion)
    with pytest.raises(sqlite3.IntegrityError):
        conexion.execute(
            "INSERT INTO generaciones (video_id, perfil_id, perfil_version, config_hash, config_json, algoritmo_version, "
            "version_audio, version_video, entradas_digest, caracteristicas_activas_json, pesos_efectivos_json, "
            "normalizacion_json, agregacion_json, rechazos_resumen_json) VALUES (?, 'p', '1.0.0', ?, '{}', '1', '1', '1', ?, '[]', '{}', '{}', '{}', '{}')",
            (video, "a" * 64, "b" * 64),
        )


# --- Limpieza ---------------------------------------------------------------------------------

def _carpeta(tmp_path, video):
    return tmp_path / "work" / str(video) / "scoring"


def test_borrar_el_video_borra_archivos_y_directorios_de_scoring(tmp_path):
    conexion = _base(tmp_path)
    video = _video(conexion)
    raiz = RaizDatos(tmp_path)
    _generar(conexion, raiz, video)
    _generar(conexion, raiz, video)
    assert len(list(_carpeta(tmp_path, video).iterdir())) == 2

    videos.eliminar(conexion, raiz, video)

    assert not _carpeta(tmp_path, video).exists()
    assert not (tmp_path / "work" / str(video)).exists()


def test_un_fallo_al_borrar_deja_el_archivo_y_el_arranque_lo_retira(tmp_path, monkeypatch):
    conexion = _base(tmp_path)
    video = _video(conexion)
    raiz = RaizDatos(tmp_path)
    generacion = _generar(conexion, raiz, video)
    archivo = raiz.resolver(service.detalle(conexion, raiz, generacion)["archivo_relativo"])
    sin_fallo = Path.unlink

    def con_fallo(self, *args, **kwargs):
        if self == archivo:
            raise PermissionError("bloqueado")
        return sin_fallo(self, *args, **kwargs)

    monkeypatch.setattr(Path, "unlink", con_fallo)
    videos.eliminar(conexion, raiz, video)  # No lanza: la base ya está confirmada.
    assert archivo.exists()
    assert conexion.execute("SELECT COUNT(*) FROM generaciones").fetchone()[0] == 0

    monkeypatch.setattr(Path, "unlink", sin_fallo)
    assert service.limpiar_derivados_huerfanos(conexion, raiz) == 1
    assert not archivo.exists()
    assert not _carpeta(tmp_path, video).exists()


def test_un_fallo_parcial_no_impide_borrar_el_resto(tmp_path, monkeypatch):
    conexion = _base(tmp_path)
    video = _video(conexion)
    raiz = RaizDatos(tmp_path)
    primera = _generar(conexion, raiz, video)
    segunda = _generar(conexion, raiz, video)
    ruta_primera = raiz.resolver(service.detalle(conexion, raiz, primera)["archivo_relativo"])
    ruta_segunda = raiz.resolver(service.detalle(conexion, raiz, segunda)["archivo_relativo"])
    sin_fallo = Path.unlink

    def con_fallo(self, *args, **kwargs):
        if self == ruta_primera:
            raise PermissionError("bloqueado")
        return sin_fallo(self, *args, **kwargs)

    monkeypatch.setattr(Path, "unlink", con_fallo)
    assert almacenamiento.borrar_de_video(raiz, video) == (1, 1)
    assert ruta_primera.exists() and not ruta_segunda.exists()


def test_el_arranque_no_toca_archivos_registrados_ni_recientes(tmp_path):
    conexion = _base(tmp_path)
    video = _video(conexion)
    raiz = RaizDatos(tmp_path)
    generacion = _generar(conexion, raiz, video)
    registrado = raiz.resolver(service.detalle(conexion, raiz, generacion)["archivo_relativo"])
    reciente = registrado.with_name("9999.json.gz")
    reciente.write_bytes(b"escritura en curso")
    temporal_reciente = registrado.with_name("9998.json.gz.tmp")
    temporal_reciente.write_bytes(b"parcial")
    _envejecer(registrado)

    assert service.limpiar_derivados_huerfanos(conexion, raiz) == 0
    assert registrado.exists() and reciente.exists() and temporal_reciente.exists()


def test_el_arranque_retira_huerfanos_antiguos_de_un_video_que_existe(tmp_path):
    conexion = _base(tmp_path)
    video = _video(conexion)
    raiz = RaizDatos(tmp_path)
    generacion = _generar(conexion, raiz, video)
    registrado = raiz.resolver(service.detalle(conexion, raiz, generacion)["archivo_relativo"])
    huerfano = registrado.with_name("9999.json.gz")
    temporal = registrado.with_name("9998.json.gz.tmp")
    ajeno = registrado.with_name("notas.txt")
    for ruta in (huerfano, temporal, ajeno):
        ruta.write_bytes(b"x")
        _envejecer(ruta)

    assert service.limpiar_derivados_huerfanos(conexion, raiz) == 2
    assert registrado.exists() and ajeno.exists()
    assert not huerfano.exists() and not temporal.exists()


def test_el_arranque_retira_la_carpeta_de_un_video_que_ya_no_existe(tmp_path):
    conexion = _base(tmp_path)
    raiz = RaizDatos(tmp_path)
    fantasma = tmp_path / "work" / "4242" / "scoring"
    fantasma.mkdir(parents=True)
    (fantasma / "1.json.gz").write_bytes(b"x")  # Reciente: sin video no hay periodo de gracia.
    ajena = tmp_path / "work" / "trabajos" / "scoring"
    ajena.mkdir(parents=True)
    (ajena / "1.json.gz").write_bytes(b"x")

    assert service.limpiar_derivados_huerfanos(conexion, raiz) == 1
    assert not (tmp_path / "work" / "4242").exists()
    assert (ajena / "1.json.gz").exists()


def test_el_borrado_solo_toca_scoring_y_deja_los_fotogramas(tmp_path):
    conexion = _base(tmp_path)
    video = _video(conexion)
    raiz = RaizDatos(tmp_path)
    _generar(conexion, raiz, video)
    fotogramas = tmp_path / "work" / str(video) / "fotogramas"
    fotogramas.mkdir()
    foto = fotogramas / "1000.jpg"
    foto.write_bytes(b"jpg")

    assert almacenamiento.borrar_de_video(raiz, video) == (1, 0)
    assert foto.exists()
    assert not _carpeta(tmp_path, video).exists()


def test_la_limpieza_no_sigue_enlaces_hacia_fuera_de_data(tmp_path):
    conexion = _base(tmp_path)
    video = _video(conexion)
    raiz = RaizDatos(tmp_path / "datos")
    (tmp_path / "datos").mkdir()
    externo = tmp_path / "externo"
    externo.mkdir()
    precioso = externo / "7.json.gz"
    precioso.write_bytes(b"no tocar")
    carpeta = tmp_path / "datos" / "work" / str(video) / "scoring"
    carpeta.parent.mkdir(parents=True)
    if sys.platform == "win32":
        resultado = subprocess.run(
            ["cmd", "/c", "mklink", "/J", str(carpeta), str(externo)], capture_output=True, check=False
        )
        if resultado.returncode != 0:
            pytest.skip("No se pudo crear un junction en este sistema.")
    else:
        os.symlink(externo, carpeta, target_is_directory=True)

    assert almacenamiento.borrar_de_video(raiz, video) == (0, 0)
    assert almacenamiento.barrer_huerfanos(raiz, set(), set(), ahora_s=1e12) == (0, 0)
    assert precioso.read_bytes() == b"no tocar"

def test_el_original_no_se_toca_al_eliminar_un_video_con_generaciones(tmp_path):
    conexion = _base(tmp_path)
    video = _video(conexion)
    raiz = RaizDatos(tmp_path)
    original = tmp_path / "medios" / "original.mp4"
    original.parent.mkdir()
    original.write_bytes(b"contenido original")
    conexion.execute("UPDATE videos SET ruta_original = ? WHERE id = ?", (str(original), video))
    conexion.commit()
    _generar(conexion, raiz, video)

    videos.eliminar(conexion, raiz, video)

    assert original.read_bytes() == b"contenido original"


# --- Rechazos: resumen y muestra (D-076) -----------------------------------------------------

def test_los_rechazos_se_resumen_y_solo_se_guarda_una_muestra_por_motivo(tmp_path):
    from app.modules.candidates import generador
    from app.modules.scoring.puertas import Evaluacion

    conexion = _base(tmp_path)
    video = _video(conexion)
    raiz = RaizDatos(tmp_path)
    calculo = service.calcular(conexion, video, GAMING)

    def evaluacion(inicio, puntuacion):
        return Evaluacion(inicio, inicio + 20, puntuacion, {"contraste_audio": puntuacion}, {"audio": True}, (),
                          -10.0, 0.0, (), inicio + 5, inicio + 10, (inicio + 5,))

    rechazos = [generador.Rechazado(i * 30, i * 30 + 20, "umbral_minimo", evaluacion(i * 30, float(i))) for i in range(1, 21)]
    rechazos.append(generador.Rechazado(700, 720, "diversidad", evaluacion(700, 33.0)))
    calculo = type(calculo)(**{**calculo.__dict__, "rechazados": rechazos, "propuestos": []})
    with transaccion_inmediata(conexion):
        generacion = service.persistir(conexion, raiz, video, None, calculo)

    detalle = service.detalle(conexion, raiz, generacion)
    assert detalle["candidatos_rechazados"] == 21
    assert detalle["candidatos_propuestos"] == 0
    assert detalle["rechazos"]["total"] == 21
    umbral = detalle["rechazos"]["por_motivo"]["umbral_minimo"]
    assert (umbral["cantidad"], umbral["minimo"], umbral["maximo"], umbral["media"]) == (20, 1.0, 20.0, 10.5)
    assert umbral["p50"] == 10.5 and detalle["rechazos"]["por_motivo"]["diversidad"]["cantidad"] == 1
    guardados = service.candidatos(conexion, generacion, "rechazado")
    assert len(guardados) == service.MUESTRA_RECHAZOS_POR_MOTIVO + 1
    assert sorted(c["puntuacion"] for c in guardados if c["motivo_rechazo"] == "umbral_minimo") == [16.0, 17.0, 18.0, 19.0, 20.0]
    assert service.candidatos(conexion, generacion, "propuesto") == []
    assert almacenamiento.leer_documento(raiz, detalle["archivo_relativo"])["rechazos"]["total"] == 21
