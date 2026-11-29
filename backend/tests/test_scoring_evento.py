"""Puntuación del evento (D-072): los cinco mejores segundos del núcleo, núcleos disjuntos y contexto sin efecto.

Son pruebas sintéticas de reglas. No dicen nada sobre la calidad editorial de los clips ni calibran el umbral.
"""

import numpy as np
import pytest

from app.modules.candidates import generador, service
from app.modules.scoring import puertas, puntuacion
from tests.test_scoring import AUTOMATICO, GAMING, _car, _evaluar_con, _serie


# --- Los cinco segundos -----------------------------------------------------------------------

def test_se_eligen_los_cinco_segundos_mas_altos_del_nucleo_en_orden_cronologico():
    curva = np.array([1.0, 9.0, 3.0, 8.0, 2.0, 7.0, 6.0, 5.0, 4.0, 0.0])
    assert puntuacion.segundos_del_evento(curva, 0, 10) == (1, 3, 5, 6, 7)


def test_en_un_empate_gana_el_segundo_mas_temprano():
    curva = np.array([5.0, 5.0, 5.0, 5.0, 5.0, 5.0, 5.0])
    assert puntuacion.segundos_del_evento(curva, 0, 7) == (0, 1, 2, 3, 4)


def test_solo_cuentan_los_segundos_dentro_del_nucleo():
    curva = np.array([100.0, 100.0, 1.0, 2.0, 3.0, 4.0, 5.0, 100.0])
    assert puntuacion.segundos_del_evento(curva, 2, 7) == (2, 3, 4, 5, 6)


def test_la_puntuacion_es_la_media_de_esos_cinco_segundos():
    curva = np.array([10.0, 20.0, 30.0, 40.0, 50.0, 0.0])
    segundos = puntuacion.segundos_del_evento(curva, 0, 6)
    assert puntuacion.puntuacion_evento(curva, segundos) == pytest.approx(30.0)


def test_un_nucleo_de_menos_de_cinco_segundos_divide_siempre_entre_cinco():
    curva = np.array([60.0, 60.0, 0.0, 0.0, 0.0, 0.0])
    segundos = puntuacion.segundos_del_evento(curva, 0, 2)
    assert segundos == (0, 1)
    assert puntuacion.puntuacion_evento(curva, segundos) == pytest.approx(24.0)


def test_un_nucleo_vacio_o_fuera_de_la_curva_es_un_error():
    with pytest.raises(ValueError):
        puntuacion.segundos_del_evento(np.zeros(5), 3, 3)
    with pytest.raises(ValueError):
        puntuacion.segundos_del_evento(np.zeros(5), 2, 9)


def test_el_desglose_del_evento_suma_exactamente_su_puntuacion():
    serie = _serie()
    serie.audio_db[40:43] = -10.0
    car, normalizadas, efectivos = _evaluar_con(serie)
    curva = puntuacion.puntuacion_por_segundo(normalizadas, efectivos)
    ev = puertas.evaluar(35, 55, car, normalizadas, efectivos, GAMING, (39, 45), curva)
    assert sum(ev.desglose.values()) == pytest.approx(ev.puntuacion)
    assert set(ev.segundos_evento) <= set(range(39, 45))


def test_un_nucleo_corto_se_marca_en_la_evaluacion():
    serie = _serie()
    serie.audio_db[40:42] = -10.0
    car, normalizadas, efectivos = _evaluar_con(serie)
    ev = puertas.evaluar(35, 55, car, normalizadas, efectivos, GAMING, (40, 43))
    assert ev.nucleo_corto is True
    largo = puertas.evaluar(35, 55, car, normalizadas, efectivos, GAMING, (40, 46))
    assert largo.nucleo_corto is False


# --- Núcleos disjuntos ------------------------------------------------------------------------

def _curva_con_picos(n, picos):
    curva = np.zeros(n)
    for centro, valor, ancho in picos:
        for i in range(max(0, centro - ancho), min(n, centro + ancho + 1)):
            curva[i] = max(curva[i], valor - abs(i - centro) * (valor / (ancho + 1)))
    return curva


def test_los_nucleos_de_picos_vecinos_nunca_comparten_un_segundo():
    # Dos picos de la misma altura unidos por una meseta alta: sin el valle, ambos núcleos serían el mismo tramo.
    curva = _curva_con_picos(120, ((40, 90, 4), (55, 90, 4)))
    curva[44:52] = 80.0
    elegidos = generador.picos(curva, puntuacion.PISO_PICOS)
    assert len(elegidos) == 2
    limites = generador.limites_de_nucleos(curva, elegidos)
    nucleos = [set(range(*generador.nucleo_de(curva, p, *limites[p]))) for p in elegidos]
    assert nucleos[0].isdisjoint(nucleos[1])
    for pico, nucleo in zip(elegidos, nucleos):
        assert pico in nucleo


def test_un_pico_aislado_conserva_su_nucleo_completo():
    curva = _curva_con_picos(200, ((100, 90, 8),))
    elegidos = generador.picos(curva, puntuacion.PISO_PICOS)
    limites = generador.limites_de_nucleos(curva, elegidos)
    assert limites[100] == (0, 200)
    a, b = generador.nucleo_de(curva, 100, *limites[100])
    assert all(curva[i] >= 45 for i in range(a, b))
    assert curva[a - 1] < 45 and curva[b] < 45


def test_los_cinco_segundos_de_un_evento_no_salen_del_pico_vecino():
    curva = np.zeros(80)
    curva[18:23] = 50.0  # Evento A.
    curva[28:33] = 100.0  # Evento B, más fuerte, a 10 s.
    elegidos = generador.picos(curva, puntuacion.PISO_PICOS)
    limites = generador.limites_de_nucleos(curva, elegidos)
    for pico in elegidos:
        a, b = generador.nucleo_de(curva, pico, *limites[pico])
        segundos = puntuacion.segundos_del_evento(curva, a, b)
        assert all(a <= s < b for s in segundos)
    pico_a = min(elegidos)
    a, b = generador.nucleo_de(curva, pico_a, *limites[pico_a])
    assert puntuacion.puntuacion_evento(curva, puntuacion.segundos_del_evento(curva, a, b)) == pytest.approx(50.0)


# --- Evento y duración del clip -----------------------------------------------------------------

def _evaluacion_con_perfil(perfil):
    serie = _serie(escenas=(42_000,))
    serie.audio_db[40:46] = -10.0
    car = _car(serie, perfil)
    from app.modules.scoring import normalizacion
    from app.perfiles.modelo import CARACTERISTICAS

    normalizadas = {
        c: v if c == "episodios_escena" else normalizacion.normalizar(v)[0] for c, v in car.crudas.items()
    }
    efectivos = puntuacion.pesos_efectivos(
        {c: float(getattr(perfil.pesos, c)) for c in CARACTERISTICAS}, [c for c in CARACTERISTICAS if c in normalizadas]
    )
    suave = puntuacion.suavizar(puntuacion.puntuacion_por_segundo(normalizadas, efectivos))
    curva = puntuacion.puntuacion_por_segundo(normalizadas, efectivos)
    return car, normalizadas, efectivos, suave, curva


def test_el_contexto_y_la_duracion_del_perfil_no_cambian_la_puntuacion_del_evento():
    corto = GAMING.model_copy(update={
        "contexto": GAMING.contexto.model_copy(update={"antes_s": 0, "despues_s": 0}),
        "duracion_clip": GAMING.duracion_clip.model_copy(update={"minima_s": 6, "objetivo_s": 8, "maxima_s": 10}),
    })
    largo = GAMING.model_copy(update={
        "contexto": GAMING.contexto.model_copy(update={"antes_s": 15, "despues_s": 15}),
        "duracion_clip": GAMING.duracion_clip.model_copy(update={"minima_s": 30, "objetivo_s": 45, "maxima_s": 60}),
    })
    car, normalizadas, efectivos, suave, curva = _evaluacion_con_perfil(GAMING)
    puntuaciones = []
    for perfil in (corto, largo):
        propuestos, rechazados = generador.generar(
            suave,
            lambda a, b, n, p=perfil: puertas.evaluar(a, b, car, normalizadas, efectivos, p, n, curva),
            car.silencio_cobertura >= 0.5,
            perfil.model_copy(update={"umbral_minimo": 0}),
        )
        assert propuestos or rechazados
        todos = [c.evaluacion for c in propuestos] + [r.evaluacion for r in rechazados if r.evaluacion]
        puntuaciones.append(max(e.puntuacion for e in todos))
        assert max(e.fin_s - e.inicio_s for e in todos) >= perfil.duracion_clip.minima_s
    assert puntuaciones[0] == pytest.approx(puntuaciones[1])


def test_un_evento_corto_e_intenso_supera_el_umbral_aunque_su_intervalo_sea_largo():
    car, normalizadas, efectivos, suave, curva = _evaluacion_con_perfil(AUTOMATICO)
    perfil = AUTOMATICO.model_copy(update={"umbral_minimo": 40})
    propuestos, rechazados = generador.generar(
        suave,
        lambda a, b, n: puertas.evaluar(a, b, car, normalizadas, efectivos, perfil, n, curva),
        car.silencio_cobertura >= 0.5,
        perfil,
    )
    ev = next(c.evaluacion for c in propuestos)
    assert ev.puntuacion >= 40
    media_intervalo = float(curva[ev.inicio_s : ev.fin_s].mean())
    assert media_intervalo < ev.puntuacion  # La media del intervalo habría diluido el evento.


def test_los_picos_ya_no_se_filtran_por_el_umbral_de_la_curva_suavizada():
    # Un pico suavizado bajo (20) con 5 segundos brutos altos dentro de su núcleo debe llegar a evaluarse.
    curva_suave = np.zeros(100)
    curva_suave[50] = 20.0
    propuestos, rechazados = generador.generar(
        curva_suave,
        lambda a, b, n: puertas.Evaluacion(
            a, b, 55.0, {"contraste_audio": 55.0}, {"audio": True}, (), -10.0, 0.0, (), n[0], n[1], (50,)
        ),
        np.zeros(100, dtype=bool),
        GAMING,
    )
    assert len(propuestos) == 1 and rechazados == []


def test_el_servicio_guarda_la_agregacion_y_la_version_del_algoritmo():
    assert service.AGREGACION["k"] == 5
    assert puntuacion.ALGORITMO_VERSION == "1.1.0"
