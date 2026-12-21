"""Títulos y textos para redes a partir de la transcripción (D-093). Pruebas puras, sin base de datos."""

import pytest

from app.modules.contenido import generadores
from app.modules.contenido.generadores import (
    ConfianzaSegmento,
    ContextoClip,
    PlantillasSenales,
    TranscripcionClip,
    frase_destacada,
    titulo_desde_frase,
)

DESGLOSE = {"contraste_audio": 20.0, "movimiento_relativo": 5.0}


def _generar(*textos: str, cobertura: str = "completa", confianza: tuple | None = None):
    """Por defecto, todos los segmentos son fiables (D-094)."""
    if confianza is None:
        confianza = tuple(ConfianzaSegmento(-0.4, 0.1, 0.8) for _ in textos)
    contexto = ContextoClip(
        inicio_ms=606_000,
        fin_ms=633_000,
        perfil_id="automatico",
        nivel="alta",
        desglose=dict(DESGLOSE),
        familias={"audio": True, "movimiento": True, "escena": False},
        transcripcion=TranscripcionClip(cobertura, tuple(textos), confianza),
    )
    return PlantillasSenales().generar(contexto)


def test_prefiere_una_pregunta_a_una_afirmacion():
    frase = frase_destacada("Hoy hablamos de energía solar. ¿Por qué sube tanto el precio de la luz? Es complicado.")
    assert frase == "¿Por qué sube tanto el precio de la luz?"


def test_sin_pregunta_prefiere_la_exclamacion():
    frase = frase_destacada("Llegamos tarde al evento esta mañana. ¡No me puedo creer que funcionara al primer intento!")
    assert frase == "¡No me puedo creer que funcionara al primer intento!"


def test_sin_puntuacion_usa_el_texto_completo_si_cabe_en_un_titulo():
    assert frase_destacada("vamos a por el segundo no lo veo bien") == "vamos a por el segundo no lo veo bien"


def test_descarta_frases_cortas_y_repetitivas():
    assert frase_destacada("Sí. Vale. Eh eh eh eh eh eh.") is None


def test_la_frase_elegida_es_texto_literal_de_la_transcripcion():
    texto = "Esto lo aprendí hace años. Lo importante es empezar con una pregunta clara. Después todo fluye."
    frase = frase_destacada(texto)
    assert frase is not None and frase in texto


def test_el_titulo_pone_mayuscula_inicial_y_quita_el_punto_final():
    assert titulo_desde_frase("esto es lo más importante del día.") == "Esto es lo más importante del día"


def test_el_titulo_conserva_los_signos_de_pregunta():
    assert titulo_desde_frase("¿por qué sube tanto el precio?") == "¿Por qué sube tanto el precio?"


def test_el_titulo_largo_corta_en_palabra_completa():
    titulo = titulo_desde_frase("palabra " * 20)
    assert len(titulo) <= generadores.MAXIMO_CARACTERES_TITULO + 1
    assert titulo.endswith("…")
    assert {p.lower() for p in titulo.rstrip("…").split()} == {"palabra"}


def test_con_transcripcion_el_titulo_y_el_copy_usan_la_frase_del_audio():
    texto = _generar("Hoy probamos la cámara nueva.", "¿Vale la pena el cambio de modelo?")
    assert texto.fuente == "transcripcion"
    assert texto.titulo == "¿Vale la pena el cambio de modelo?"
    assert texto.copy_social == "¿Vale la pena el cambio de modelo?"
    assert generadores.AVISO_TITULO_DE_LA_TRANSCRIPCION in texto.avisos
    assert generadores.AVISO_TRANSCRIPCION_AUTOMATICA in texto.avisos


def test_un_texto_que_solo_repite_palabras_no_se_cita_y_el_titulo_es_neutro():
    texto = _generar("eh eh eh eh eh eh eh eh")
    assert texto.fuente == "senales"
    assert texto.titulo == "Fragmento de 27 s (10:06–10:33)"
    assert "eh eh" not in (texto.descripcion or "")


def test_con_transcripcion_pero_sin_frase_util_el_titulo_es_neutro():
    texto = _generar("uno dos tres cuatro cinco seis siete ocho nueve diez once doce trece catorce quince dieciseis")
    assert texto.fuente == "transcripcion"
    assert texto.titulo == "Fragmento de 27 s (10:06–10:33)"
    assert generadores.AVISO_TITULO_DE_LA_TRANSCRIPCION not in texto.avisos


def test_sin_transcripcion_el_titulo_es_neutro_y_no_habla_de_senales():
    contexto = ContextoClip(
        inicio_ms=606_000,
        fin_ms=633_000,
        perfil_id="automatico",
        nivel="alta",
        desglose=dict(DESGLOSE),
        familias={"audio": True, "movimiento": True, "escena": False},
    )
    texto = PlantillasSenales().generar(contexto)
    assert texto.titulo == "Fragmento de 27 s (10:06–10:33)"
    assert "señales" not in texto.titulo.lower()


@pytest.mark.parametrize("campo", ["titulo", "copy_social"])
def test_el_texto_publicable_no_contiene_nada_que_no_este_en_el_audio(campo):
    audio = "Estuvimos hablando del presupuesto del proyecto. ¿Cuánto cuesta realmente mantenerlo?"
    valor = getattr(_generar(audio), campo)
    assert valor in audio
