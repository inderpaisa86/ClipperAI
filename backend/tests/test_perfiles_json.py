"""Perfiles JSON: validación estricta, carga y hash de configuración (D-067)."""

import json
from pathlib import Path

import pytest

from app.perfiles.cargador import DIRECTORIO_PERFILES, PerfilInvalido, cargar_perfil, cargar_perfiles
from app.perfiles.modelo import hash_configuracion


def _datos(nombre="gaming"):
    return json.loads((DIRECTORIO_PERFILES / f"{nombre}.json").read_text(encoding="utf-8"))


def _escribir(tmp_path: Path, nombre: str, datos: dict) -> Path:
    ruta = tmp_path / f"{nombre}.json"
    ruta.write_text(json.dumps(datos), encoding="utf-8")
    return ruta


def test_los_dos_perfiles_del_bloque_se_cargan_y_validan():
    perfiles = cargar_perfiles()
    assert set(perfiles) == {"automatico", "gaming"}
    assert perfiles["gaming"].familias_activas() == ["audio", "movimiento", "escena"]
    assert perfiles["automatico"].familias_activas() == ["audio", "escena"]


def test_el_hash_es_estable_y_cambia_con_cualquier_valor(tmp_path):
    perfil = cargar_perfil(DIRECTORIO_PERFILES / "gaming.json")
    assert hash_configuracion(perfil) == hash_configuracion(cargar_perfil(DIRECTORIO_PERFILES / "gaming.json"))
    datos = _datos()
    datos["umbral_minimo"] = 41
    cambiado = cargar_perfil(_escribir(tmp_path, "gaming", datos))
    assert hash_configuracion(cambiado) != hash_configuracion(perfil)


def test_el_orden_de_las_claves_no_cambia_el_hash(tmp_path):
    datos = _datos()
    invertido = dict(reversed(list(datos.items())))
    a = cargar_perfil(_escribir(tmp_path, "gaming", datos))
    b = cargar_perfil(_escribir(tmp_path, "gaming", invertido))
    assert hash_configuracion(a) == hash_configuracion(b)


def test_un_campo_desconocido_es_error(tmp_path):
    datos = _datos()
    datos["reglas_de_juego"] = {"x": 1}
    with pytest.raises(PerfilInvalido) as error:
        cargar_perfil(_escribir(tmp_path, "gaming", datos))
    assert "gaming.json" in str(error.value)


def test_un_peso_negativo_es_error(tmp_path):
    datos = _datos()
    datos["pesos"]["salto_audio"] = -0.1
    with pytest.raises(PerfilInvalido):
        cargar_perfil(_escribir(tmp_path, "gaming", datos))


def test_la_suma_de_pesos_cero_es_error(tmp_path):
    datos = _datos()
    datos["pesos"] = {k: 0 for k in datos["pesos"]}
    with pytest.raises(PerfilInvalido):
        cargar_perfil(_escribir(tmp_path, "gaming", datos))


def test_la_duracion_inconsistente_es_error(tmp_path):
    datos = _datos()
    datos["duracion_clip"] = {"minima_s": 50, "objetivo_s": 30, "maxima_s": 45}
    with pytest.raises(PerfilInvalido):
        cargar_perfil(_escribir(tmp_path, "gaming", datos))


def test_el_id_debe_coincidir_con_el_nombre_del_archivo(tmp_path):
    with pytest.raises(PerfilInvalido):
        cargar_perfil(_escribir(tmp_path, "otro", _datos()))


def test_no_se_puede_exigir_mas_familias_de_las_activas(tmp_path):
    datos = _datos("automatico")
    datos["diversidad"] = {"minimo_familias": 3}
    with pytest.raises(PerfilInvalido):
        cargar_perfil(_escribir(tmp_path, "automatico", datos))


def test_el_audio_no_puede_desactivarse(tmp_path):
    datos = _datos()
    datos["puertas"]["contraste_audio_minimo_db"] = None
    with pytest.raises(PerfilInvalido):
        cargar_perfil(_escribir(tmp_path, "gaming", datos))


def test_un_perfil_invalido_impide_cargar_el_directorio(tmp_path):
    _escribir(tmp_path, "gaming", {"schema_version": 2})
    with pytest.raises(PerfilInvalido):
        cargar_perfiles(tmp_path)


def test_el_limite_de_episodios_es_configurable_en_el_json():
    perfil = cargar_perfil(DIRECTORIO_PERFILES / "gaming.json")
    assert perfil.episodios.max_duracion_s == 10
    assert perfil.episodios.max_separacion_s == 4
