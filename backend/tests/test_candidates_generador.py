"""Generador de candidatos: picos, expansión, redundancia, límites y rechazos registrados (sección 8.2).

La evaluación de cada intervalo se sustituye por una función de prueba. Estas pruebas no dicen nada sobre
la calidad editorial de los clips.
"""

import numpy as np

from app.modules.candidates import generador
from app.modules.scoring.puertas import MOTIVO_DIVERSIDAD, Evaluacion
from app.perfiles.cargador import cargar_perfiles

GAMING = cargar_perfiles()["gaming"]


def _curva(n=240, picos=()):
    """Curva con picos triangulares: cada pico es (centro, valor, ancho)."""
    curva = np.zeros(n)
    for centro, valor, ancho in picos:
        for i in range(max(0, centro - ancho), min(n, centro + ancho + 1)):
            curva[i] = max(curva[i], valor - abs(i - centro) * (valor / (ancho + 1)))
    return curva


def _evaluacion(inicio, fin, puntuacion=60.0, motivos=()):
    return Evaluacion(
        inicio_s=inicio,
        fin_s=fin,
        puntuacion=puntuacion,
        desglose={"contraste_audio": puntuacion},
        familias={"audio": True, "escena": True},
        motivos_rechazo=tuple(motivos),
        nivel_audio_max_db=-10.0,
        silencio_fraccion=0.0,
        escenas_inicio_s=(),
        nucleo_inicio_s=inicio,
        nucleo_fin_s=fin,
        segundos_evento=tuple(range(inicio, min(fin, inicio + 5))),
    )


def _sin_pausas(n):
    return np.zeros(n, dtype=bool)


def test_picos_separados_menos_de_diez_segundos_se_reducen_al_mayor():
    curva = _curva(picos=((20, 80, 3), (25, 70, 3), (60, 60, 3)))
    assert generador.picos(curva, umbral=40) == [20, 60]


def test_una_curva_plana_no_genera_candidatos():
    propuestos, rechazados = generador.generar(
        np.zeros(240), lambda a, b, n: _evaluacion(a, b), _sin_pausas(240), GAMING
    )
    assert propuestos == [] and rechazados == []


def test_la_expansion_respeta_la_duracion_del_perfil():
    curva = _curva(n=400, picos=((200, 90, 80),))
    inicio, fin = generador.expandir(curva, 200, GAMING)
    assert 15 <= fin - inicio <= 45
    assert 0 <= inicio < fin <= 400


def test_la_expansion_no_sale_del_video_en_los_extremos():
    curva = _curva(n=60, picos=((2, 90, 2),))
    inicio, fin = generador.expandir(curva, 2, GAMING)
    assert inicio >= 0 and fin <= 60 and fin > inicio


def test_un_rechazo_por_diversidad_queda_registrado_y_no_se_descarta_del_todo():
    curva = _curva(picos=((60, 80, 4), (150, 70, 4)))

    def evaluar(a, b, n):
        return _evaluacion(a, b, motivos=(MOTIVO_DIVERSIDAD,))

    propuestos, rechazados = generador.generar(curva, evaluar, _sin_pausas(240), GAMING)
    assert propuestos == []
    assert len(rechazados) == 2
    assert all(r.motivo == MOTIVO_DIVERSIDAD for r in rechazados)


def test_intervalos_muy_solapados_se_marcan_como_redundantes():
    curva = _curva(picos=((60, 90, 6), (72, 88, 6)))
    propuestos, rechazados = generador.generar(
        curva, lambda a, b, n: _evaluacion(a, b), _sin_pausas(240), GAMING
    )
    assert len(propuestos) == 1
    assert any(r.motivo in (generador.MOTIVO_REDUNDANTE, generador.MOTIVO_SEPARACION) for r in rechazados)


def test_el_maximo_de_candidatos_se_respeta_y_el_resto_queda_registrado():
    perfil = GAMING.model_copy(update={"maximo_candidatos": 1})
    curva = _curva(n=400, picos=((50, 90, 3), (150, 85, 3), (260, 80, 3)))
    propuestos, rechazados = generador.generar(
        curva, lambda a, b, n: _evaluacion(a, b, puntuacion=70.0), _sin_pausas(400), perfil
    )
    assert len(propuestos) == 1
    assert any(r.motivo == generador.MOTIVO_LIMITE for r in rechazados)


def test_un_pico_bajo_el_umbral_minimo_del_perfil_se_rechaza_por_puntuacion():
    curva = _curva(picos=((60, 90, 3),))

    propuestos, rechazados = generador.generar(
        curva, lambda a, b, n: _evaluacion(a, b, puntuacion=10.0), _sin_pausas(240), GAMING
    )
    assert propuestos == []
    assert [r.motivo for r in rechazados] == [generador.MOTIVO_UMBRAL]


def test_el_inicio_retrocede_hasta_una_pausa_cercana():
    pausa = _sin_pausas(240)
    pausa[100] = True
    assert generador.ajustar_inicio(102, pausa) == 100
    assert generador.ajustar_inicio(110, pausa) == 110


def test_la_razon_cita_las_contribuciones_principales_y_la_puntuacion():
    texto = generador.razon_de(_evaluacion(10, 30, puntuacion=55.0))
    assert "audio por encima de su entorno" in texto
    assert "55.0" in texto


def test_el_nivel_sigue_los_umbrales_del_perfil():
    assert generador.nivel_de(75, GAMING.niveles) == "alta"
    assert generador.nivel_de(55, GAMING.niveles) == "media"
    assert generador.nivel_de(45, GAMING.niveles) == "baja"


def test_la_generacion_es_determinista():
    curva = _curva(picos=((40, 90, 3), (120, 80, 3), (200, 70, 3)))
    primero = generador.generar(curva, lambda a, b, n: _evaluacion(a, b), _sin_pausas(240), GAMING)
    segundo = generador.generar(curva, lambda a, b, n: _evaluacion(a, b), _sin_pausas(240), GAMING)
    assert [(c.evaluacion.inicio_s, c.evaluacion.fin_s) for c in primero[0]] == [
        (c.evaluacion.inicio_s, c.evaluacion.fin_s) for c in segundo[0]
    ]
