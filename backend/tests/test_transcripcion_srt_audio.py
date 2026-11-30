"""Transcripción local (D-085): formato SRT, reglas de segmentación y extracción de audio por FFmpeg.

Estas pruebas no cargan ningún modelo. Las de audio usan FFmpeg real sobre un video sintético generado en cada prueba.
"""

import numpy as np
import pytest

from app.core.configuracion import Configuracion
from app.modules.transcripcion import audio, srt
from tests.conftest import requiere_ffmpeg


# --- SRT ------------------------------------------------------------------------------------------


def test_marca_de_tiempo_con_horas_minutos_segundos_y_milisegundos():
    assert srt.marca(0) == "00:00:00,000"
    assert srt.marca(3_723_045) == "01:02:03,045"


def test_formato_srt_con_indices_y_bloques_separados_por_linea_en_blanco():
    bloques, _ = srt.construir([(0, 2000, "Hola"), (2500, 4000, "Mundo")])
    assert srt.formatear(bloques) == (
        "1\n00:00:00,000 --> 00:00:02,000\nHola\n\n2\n00:00:02,500 --> 00:00:04,000\nMundo\n"
    )


def test_descarta_bloques_vacios_y_corrige_solapes_sin_perder_texto():
    bloques, estadisticas = srt.construir([(0, 3000, "   "), (1000, 4000, "Uno"), (3500, 5000, "Dos")])
    assert [b.texto for b in bloques] == ["Uno", "Dos"]
    assert estadisticas.vacios_descartados == 1
    assert estadisticas.solapes_corregidos == 1
    assert bloques[0].fin_ms <= bloques[1].inicio_ms
    assert bloques[1].fin_ms > bloques[1].inicio_ms


def test_un_segmento_largo_se_parte_en_bloques_ordenados_con_las_mismas_palabras():
    texto = " ".join(f"palabra{i}" for i in range(30))
    bloques, estadisticas = srt.construir([(0, 20_000, texto)])
    assert estadisticas.divididos == 1
    assert len(bloques) > 1
    assert bloques[0].inicio_ms == 0
    assert bloques[-1].fin_ms == 20_000
    assert " ".join(b.texto for b in bloques) == texto
    for anterior, siguiente in zip(bloques, bloques[1:]):
        assert anterior.fin_ms <= siguiente.inicio_ms
    assert all(len(b.texto) <= srt.LIMITE_TEXTO for b in bloques)


def test_cada_bloque_tiene_como_maximo_dos_lineas():
    texto = " ".join(f"palabra{i}" for i in range(20))
    bloques, _ = srt.construir([(0, 20_000, texto)])
    for bloque in srt.formatear(bloques).strip().split("\n\n"):
        lineas = bloque.split("\n")[2:]
        assert 1 <= len(lineas) <= 2
        assert all(len(linea) <= srt.LIMITE_LINEA for linea in lineas)


def test_tildes_y_enes_se_codifican_en_utf8():
    bloques, _ = srt.construir([(0, 2000, "¿Qué tal, Ñandú?")])
    texto = srt.formatear(bloques)
    assert "¿Qué tal, Ñandú?" in texto
    assert texto.encode("utf-8").decode("utf-8") == texto


# --- Audio por FFmpeg -----------------------------------------------------------------------------


def test_el_comando_pide_solo_el_primer_audio_mono_a_16_khz_en_pcm():
    from pathlib import Path

    comando = audio.comando_pcm(Path("ffmpeg"), Path("video.mp4"), 0, 2000)
    assert comando[comando.index("-map") + 1] == "0:a:0"
    assert comando[comando.index("-ac") + 1] == "1"
    assert comando[comando.index("-ar") + 1] == "16000"
    assert comando[comando.index("-f") + 1] == "s16le"
    assert "-ss" not in comando


def test_el_comando_hace_busqueda_al_inicio_del_intervalo():
    from pathlib import Path

    comando = audio.comando_pcm(Path("ffmpeg"), Path("video.mp4"), 600_000, 2000)
    assert comando[comando.index("-ss") + 1] == "600.000"


@requiere_ffmpeg
def test_lee_solo_el_intervalo_pedido_como_float32_mono(tmp_path, generar_video):
    origen = generar_video("con_audio.mp4", audio=True, segundos=4)
    configuracion = Configuracion(data_dir=tmp_path / "datos", iniciar_trabajos=False)
    muestras = audio.leer_audio(configuracion, "windows", origen, 1000, 2000, lambda: False)
    assert muestras.dtype == np.float32
    assert abs(muestras.size - 2 * audio.FRECUENCIA) <= audio.FRECUENCIA * 0.02
    assert float(np.max(np.abs(muestras))) <= 1.0
    assert float(np.max(np.abs(muestras))) > 0.01, "El tono sintético debe tener señal."


@requiere_ffmpeg
def test_un_video_sin_audio_no_produce_transcripcion(tmp_path, generar_video):
    origen = generar_video("sin_audio.mp4", audio=False, segundos=3)
    configuracion = Configuracion(data_dir=tmp_path / "datos", iniciar_trabajos=False)
    with pytest.raises(audio.ErrorAudio):
        audio.leer_audio(configuracion, "windows", origen, 0, 2000, lambda: False)


@requiere_ffmpeg
def test_la_cancelacion_interrumpe_la_lectura(tmp_path, generar_video):
    origen = generar_video("cancelar.mp4", audio=True, segundos=3)
    configuracion = Configuracion(data_dir=tmp_path / "datos", iniciar_trabajos=False)
    with pytest.raises(audio.ErrorAudio, match="cancelada"):
        audio.leer_audio(configuracion, "windows", origen, 0, 2000, lambda: True)
