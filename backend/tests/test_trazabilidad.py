"""Trazabilidad de ejecuciones (D-063) y significado nominal de `confianza` (D-064)."""

import hashlib
import json
from dataclasses import asdict

from app.db.conexion import conectar, transaccion_inmediata
from app.db.migraciones import aplicar_migraciones
from app.modules.analisis import service as analisis
from app.modules.audio import service as servicio_audio
from app.modules.audio.senales import (
    PuntoEnergia,
    consolidar,
    consolidar_con_metricas,
    senales_de_cambio,
    umbral_adaptativo,
)
from app.modules.vision.parametros import PARAMETROS_POR_DEFECTO
from tests.ayudas import insertar_video_directo


def _base_en_version_5(ruta):
    conexion = conectar(ruta)
    assert aplicar_migraciones(conexion, hasta=5) == 5
    return conexion


def _proyecto_y_video(conexion) -> int:
    proyecto = conexion.execute("INSERT INTO proyectos (nombre) VALUES ('p')").lastrowid
    conexion.commit()
    return insertar_video_directo(conexion, proyecto, "a.mp4")


def _columnas(conexion) -> set[str]:
    return {fila["name"] for fila in conexion.execute("PRAGMA table_info(analisis)")}


def test_migracion_0006_añade_columnas_y_conserva_analisis_existentes(tmp_path):
    conexion = _base_en_version_5(tmp_path / "v5.db")
    try:
        video = _proyecto_y_video(conexion)
        conexion.execute(
            "INSERT INTO analisis (video_id, analizador, version_analizador, estado) "
            "VALUES (?, 'audio', '1.0.0', 'completado')",
            (video,),
        )
        conexion.execute(
            "INSERT INTO senales (analisis_id, tipo, inicio_ms, fin_ms, valor, confianza) "
            "VALUES (1, 'silencio', 0, 1000, 0.4, 1.0)"
        )
        conexion.commit()

        assert aplicar_migraciones(conexion) == 11

        assert {"parametros_json", "parametros_hash", "metricas_json"} <= _columnas(conexion)
        fila = conexion.execute(
            "SELECT estado, version_analizador, parametros_json, parametros_hash, metricas_json "
            "FROM analisis WHERE id = 1"
        ).fetchone()
        assert tuple(fila) == ("completado", "1.0.0", None, None, None)
        assert conexion.execute("SELECT COUNT(*) FROM senales").fetchone()[0] == 1
        assert conexion.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert conexion.execute("PRAGMA foreign_key_check").fetchall() == []
    finally:
        conexion.close()


def test_migracion_0006_es_idempotente(tmp_path):
    conexion = conectar(tmp_path / "nueva.db")
    try:
        assert aplicar_migraciones(conexion) == 11
        assert aplicar_migraciones(conexion) == 11
    finally:
        conexion.close()


def test_la_base_rechaza_json_invalido_en_parametros(tmp_path):
    import sqlite3

    conexion = conectar(tmp_path / "nueva.db")
    try:
        aplicar_migraciones(conexion)
        video = _proyecto_y_video(conexion)
        analisis_id = conexion.execute(
            "INSERT INTO analisis (video_id, analizador, version_analizador, estado) "
            "VALUES (?, 'audio', '1', 'pendiente')",
            (video,),
        ).lastrowid
        try:
            conexion.execute("UPDATE analisis SET parametros_json = 'no es json' WHERE id = ?", (analisis_id,))
        except sqlite3.IntegrityError:
            return
        raise AssertionError("La base aceptó un JSON inválido.")
    finally:
        conexion.close()


def test_reservar_guarda_parametros_canonicos_y_su_huella(tmp_path):
    conexion = conectar(tmp_path / "nueva.db")
    try:
        aplicar_migraciones(conexion)
        video = _proyecto_y_video(conexion)
        parametros = {"b": 2, "a": {"z": 1.5, "y": "ok"}}

        with transaccion_inmediata(conexion):
            analisis_id = analisis.reservar_para_trabajo(conexion, video, "audio", "1", None, parametros=parametros)

        fila = conexion.execute(
            "SELECT parametros_json, parametros_hash FROM analisis WHERE id = ?", (analisis_id,)
        ).fetchone()
        texto_esperado = '{"a":{"y":"ok","z":1.5},"b":2}'
        assert fila["parametros_json"] == texto_esperado
        assert json.loads(fila["parametros_json"]) == parametros
        assert fila["parametros_hash"] == hashlib.sha256(texto_esperado.encode("utf-8")).hexdigest()
    finally:
        conexion.close()


def test_reservar_sin_parametros_deja_la_trazabilidad_vacia(tmp_path):
    conexion = conectar(tmp_path / "nueva.db")
    try:
        aplicar_migraciones(conexion)
        video = _proyecto_y_video(conexion)
        with transaccion_inmediata(conexion):
            analisis_id = analisis.reservar_para_trabajo(conexion, video, "audio", "1", None)
        fila = conexion.execute(
            "SELECT parametros_json, parametros_hash FROM analisis WHERE id = ?", (analisis_id,)
        ).fetchone()
        assert tuple(fila) == (None, None)
    finally:
        conexion.close()


def test_nueva_ejecucion_reemplaza_parametros_y_borra_metricas(tmp_path):
    conexion = conectar(tmp_path / "nueva.db")
    try:
        aplicar_migraciones(conexion)
        video = _proyecto_y_video(conexion)
        with transaccion_inmediata(conexion):
            analisis_id = analisis.reservar_para_trabajo(conexion, video, "audio", "1", None, parametros={"v": 1})
            analisis.completar_consolidacion(conexion, analisis_id, (), "1", metricas={"umbral_silencio_db": -40.0})
        with transaccion_inmediata(conexion):
            analisis.reservar_para_trabajo(conexion, video, "audio", "1", None, parametros={"v": 2})
        fila = conexion.execute(
            "SELECT parametros_json, metricas_json FROM analisis WHERE id = ?", (analisis_id,)
        ).fetchone()
        assert json.loads(fila["parametros_json"]) == {"v": 2}
        assert fila["metricas_json"] is None
    finally:
        conexion.close()


def test_completar_consolidacion_guarda_el_umbral_de_silencio(tmp_path):
    conexion = conectar(tmp_path / "nueva.db")
    try:
        aplicar_migraciones(conexion)
        video = _proyecto_y_video(conexion)
        with transaccion_inmediata(conexion):
            analisis_id = analisis.reservar_para_trabajo(conexion, video, "audio", "1", None)
        puntos = [PuntoEnergia(inicio_ms=i * 200, fin_ms=(i + 1) * 200, nivel_db=-48.0) for i in range(300)]
        senales, metricas = consolidar_con_metricas(puntos)
        with transaccion_inmediata(conexion):
            analisis.completar_consolidacion(conexion, analisis_id, senales, "1", metricas=metricas)

        fila = conexion.execute(
            "SELECT estado, metricas_json FROM analisis WHERE id = ?", (analisis_id,)
        ).fetchone()
        assert fila["estado"] == "completado"  # completar_consolidacion cierra el análisis en la misma transacción.
        assert json.loads(fila["metricas_json"]) == {"umbral_silencio_db": round(umbral_adaptativo([-48.0] * 300), 3)}
    finally:
        conexion.close()


def test_el_umbral_de_silencio_de_las_metricas_coincide_con_el_usado_en_las_senales():
    puntos = [PuntoEnergia(inicio_ms=i * 200, fin_ms=(i + 1) * 200, nivel_db=-60.0 + (i % 7)) for i in range(400)]
    senales, metricas = consolidar_con_metricas(puntos)
    assert senales == consolidar(puntos)
    assert metricas["umbral_silencio_db"] == round(umbral_adaptativo([p.nivel_db for p in puntos]), 3)


def test_parametros_de_audio_publican_las_constantes_del_analizador():
    parametros = servicio_audio.parametros_analisis()
    assert parametros["duracion_segmento_ms"] == servicio_audio.DURACION_SEGMENTO_MS
    assert parametros["umbral_minimo_db"] == -55.0
    assert parametros["umbral_maximo_db"] == -35.0
    json.dumps(parametros)  # Debe ser serializable sin conversiones.


def test_parametros_visuales_son_serializables_y_completos():
    parametros = asdict(PARAMETROS_POR_DEFECTO)
    texto = json.dumps(parametros, sort_keys=True)
    assert json.loads(texto)["umbral_fraccion_escena"] == 0.35
    assert "confianza_cambio_escena" in parametros


def test_confianza_es_constante_aunque_cambie_la_intensidad_de_la_senal():
    # Un corte fuerte y uno débil reciben la misma confianza: el valor es nominal, no una probabilidad.
    fuerte = [PuntoEnergia(inicio_ms=0, fin_ms=200, nivel_db=-20.0), PuntoEnergia(inicio_ms=200, fin_ms=400, nivel_db=-5.0)]
    debil = [PuntoEnergia(inicio_ms=0, fin_ms=200, nivel_db=-20.0), PuntoEnergia(inicio_ms=200, fin_ms=400, nivel_db=-8.0)]
    cambio_fuerte = senales_de_cambio(fuerte)
    cambio_debil = senales_de_cambio(debil)
    assert cambio_fuerte and cambio_debil
    assert cambio_fuerte[0].valor > cambio_debil[0].valor
    assert {s.confianza for s in cambio_fuerte + cambio_debil} == {1.0}
