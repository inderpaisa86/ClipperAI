"""Scoring: episodios, características, normalización, pesos, puertas y desglose (D-068, D-069).

Son pruebas sintéticas de reglas. No afirman que el scoring elija clips publicables.
"""

import numpy as np
import pytest

from app.modules.scoring import caracteristicas, normalizacion, puertas, puntuacion
from app.modules.scoring.caracteristicas import SerieVideo
from app.modules.scoring.episodios import TIPO_ESCENA, TIPO_MOVIMIENTO_SOSTENIDO, agrupar_escenas
from app.perfiles.cargador import cargar_perfiles
from app.perfiles.modelo import CARACTERISTICAS, CARACTERISTICAS_SIN_TRANSCRIPCION

GAMING = cargar_perfiles()["gaming"]
AUTOMATICO = cargar_perfiles()["automatico"]


def _serie(n=120, audio=-50.0, mov=0.45, brillo=0.3, silencios=(), escenas=()):
    return SerieVideo(
        duracion_s=n,
        audio_db=np.full(n, float(audio)),
        movimiento=np.full(n, float(mov)),
        brillo=np.full(n, float(brillo)),
        silencios=tuple(silencios),
        escenas_ms=tuple(escenas),
    )


def _car(serie, perfil=GAMING):
    return caracteristicas.calcular(serie, perfil.episodios.max_separacion_s, perfil.episodios.max_duracion_s)


# --- Episodios -------------------------------------------------------------------------------

def test_detecciones_encadenadas_forman_un_episodio_contado_por_su_inicio():
    episodios = agrupar_escenas([10_000, 12_000, 14_000, 16_000], max_separacion_s=4, max_duracion_s=10)
    assert len(episodios) == 1
    assert episodios[0].inicio_s == 10
    assert episodios[0].detecciones == 4
    assert episodios[0].tipo == TIPO_ESCENA


def test_detecciones_separadas_forman_episodios_distintos():
    episodios = agrupar_escenas([0, 5_000], max_separacion_s=4, max_duracion_s=10)
    assert [e.inicio_s for e in episodios] == [0, 5]


def test_cadena_de_mas_de_diez_segundos_es_movimiento_sostenido():
    tiempos = list(range(0, 20_000, 2_000))
    episodios = agrupar_escenas(tiempos, max_separacion_s=4, max_duracion_s=10)
    assert len(episodios) == 1
    assert episodios[0].tipo == TIPO_MOVIMIENTO_SOSTENIDO


def test_el_limite_de_duracion_es_configurable_por_perfil():
    tiempos = list(range(0, 20_000, 2_000))
    episodios = agrupar_escenas(tiempos, max_separacion_s=4, max_duracion_s=30)
    assert episodios[0].tipo == TIPO_ESCENA


def test_un_episodio_de_escena_suma_una_sola_vez_en_la_caracteristica():
    car = _car(_serie(escenas=(10_000, 12_000, 14_000, 16_000)))
    assert car.crudas["episodios_escena"].sum() == 1.0
    assert car.crudas["episodios_escena"][10] == 1.0


def test_movimiento_sostenido_no_suma_en_escena_pero_sigue_contando_como_movimiento():
    tiempos = tuple(range(20_000, 40_000, 2_000))
    car = _car(_serie(mov=0.9, escenas=tiempos))
    assert car.crudas["episodios_escena"].sum() == 0.0
    assert not car.escena_cubierta.any()
    assert car.crudas["movimiento_relativo"].max() >= 0.0  # El movimiento sigue disponible.


# --- Características y normalización ----------------------------------------------------------

def test_sin_transcripcion_las_dos_caracteristicas_quedan_inactivas():
    car = _car(_serie())
    assert set(car.inactivas) == set(CARACTERISTICAS_SIN_TRANSCRIPCION)
    assert not set(car.inactivas) & set(car.crudas)


def test_contraste_de_audio_mide_el_pico_sobre_su_entorno():
    serie = _serie(audio=-50.0)
    serie.audio_db[40:45] = -10.0
    car = _car(serie)
    assert car.crudas["contraste_audio"][42] > 30
    assert car.crudas["contraste_audio"][10] == 0.0


def test_normalizacion_lleva_el_rango_a_cero_y_uno():
    f, normas = normalizacion.normalizar(np.arange(101, dtype=float))
    assert f.min() == 0.0
    assert f.max() == 1.0
    assert normas["degenerada"] is False


def test_serie_constante_es_degenerada_y_vale_cero():
    f, normas = normalizacion.normalizar(np.full(50, 0.3))
    assert normas["degenerada"] is True
    assert f.sum() == 0.0


def test_pesos_efectivos_se_renormalizan_sobre_las_activas():
    pesos = {c: float(getattr(GAMING.pesos, c)) for c in CARACTERISTICAS}
    activas = [c for c in CARACTERISTICAS if c not in CARACTERISTICAS_SIN_TRANSCRIPCION]
    efectivos = puntuacion.pesos_efectivos(pesos, activas)
    assert sum(efectivos.values()) == pytest.approx(1.0)
    assert set(efectivos) == set(activas)


def test_pesos_sin_ninguna_activa_con_peso_positivo_son_error():
    with pytest.raises(ValueError):
        puntuacion.pesos_efectivos({"palabras_clave": 0.0}, ["palabras_clave"])


# --- Puntuación, puertas y desglose ----------------------------------------------------------

def _evaluar_con(serie, perfil=GAMING):
    car = _car(serie, perfil)
    normalizadas = {}
    for clave, valores in car.crudas.items():
        normalizadas[clave] = valores if clave == "episodios_escena" else normalizacion.normalizar(valores)[0]
    activas = [c for c in CARACTERISTICAS if c in normalizadas]
    efectivos = puntuacion.pesos_efectivos({c: float(getattr(perfil.pesos, c)) for c in CARACTERISTICAS}, activas)
    return car, normalizadas, efectivos


def test_el_desglose_suma_exactamente_la_puntuacion_del_intervalo():
    serie = _serie()
    serie.audio_db[40:45] = -10.0
    car, normalizadas, efectivos = _evaluar_con(serie)
    ev = puertas.evaluar(38, 50, car, normalizadas, efectivos, GAMING)
    assert sum(ev.desglose.values()) == pytest.approx(ev.puntuacion)


def test_movimiento_por_si_solo_no_pasa_la_diversidad():
    serie = _serie(audio=-50.0, mov=0.2)
    serie.movimiento[60:70] = 0.95
    car, normalizadas, efectivos = _evaluar_con(serie)
    ev = puertas.evaluar(58, 72, car, normalizadas, efectivos, GAMING)
    assert ev.familias["movimiento"] is True
    assert ev.familias["audio"] is False
    assert puertas.MOTIVO_DIVERSIDAD in ev.motivos_rechazo


def test_audio_y_escena_cumplen_la_diversidad():
    serie = _serie(audio=-50.0, escenas=(42_000,))
    serie.audio_db[40:45] = -10.0
    car, normalizadas, efectivos = _evaluar_con(serie)
    ev = puertas.evaluar(38, 50, car, normalizadas, efectivos, GAMING)
    assert ev.familias["audio"] and ev.familias["escena"]
    assert puertas.MOTIVO_DIVERSIDAD not in ev.motivos_rechazo


def test_la_diversidad_es_configurable_y_no_descarta_para_siempre():
    serie = _serie(audio=-50.0, mov=0.2)
    serie.movimiento[60:70] = 0.95
    flexible = GAMING.model_copy(update={"diversidad": GAMING.diversidad.model_copy(update={"minimo_familias": 1})})
    car, normalizadas, efectivos = _evaluar_con(serie, flexible)
    ev = puertas.evaluar(58, 72, car, normalizadas, efectivos, flexible)
    assert puertas.MOTIVO_DIVERSIDAD not in ev.motivos_rechazo


def test_nivel_de_audio_bajo_el_minimo_se_rechaza():
    serie = _serie(audio=-80.0)
    car, normalizadas, efectivos = _evaluar_con(serie)
    ev = puertas.evaluar(10, 20, car, normalizadas, efectivos, GAMING)
    assert puertas.MOTIVO_NIVEL_AUDIO in ev.motivos_rechazo


def test_el_silencio_no_es_puerta_obligatoria_por_defecto():
    assert GAMING.puertas.fraccion_silencio_maxima is None
    assert AUTOMATICO.puertas.fraccion_silencio_maxima is None
    silencios = tuple((0.0, 10.0) for _ in range(1))
    serie = _serie(silencios=silencios)
    car, normalizadas, efectivos = _evaluar_con(serie)
    ev = puertas.evaluar(0, 20, car, normalizadas, efectivos, GAMING)
    assert puertas.MOTIVO_SILENCIO not in ev.motivos_rechazo


def test_la_puerta_de_silencio_puede_activarse_si_el_perfil_la_define():
    silencios = ((0.0, 10.0),)
    estricto = GAMING.model_copy(update={"puertas": GAMING.puertas.model_copy(update={"fraccion_silencio_maxima": 0.2})})
    serie = _serie(silencios=silencios)
    car, normalizadas, efectivos = _evaluar_con(serie, estricto)
    ev = puertas.evaluar(0, 20, car, normalizadas, efectivos, estricto)
    assert puertas.MOTIVO_SILENCIO in ev.motivos_rechazo


def test_los_perfiles_se_diferencian_en_pesos_y_puertas_documentadas():
    assert GAMING.pesos.movimiento_relativo != AUTOMATICO.pesos.movimiento_relativo
    assert GAMING.puertas.movimiento_relativo_minimo is not None
    assert AUTOMATICO.puertas.movimiento_relativo_minimo is None
    assert "sin calibrar" in GAMING.descripcion.lower()
    assert "limitación conocida" in AUTOMATICO.descripcion.lower()
