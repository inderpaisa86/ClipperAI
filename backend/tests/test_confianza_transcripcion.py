"""Confianza del reconocimiento y títulos (D-094): esquema, persistencia, compatibilidad y generador.

Las pruebas del generador no usan base de datos. Las demás usan SQLite real con transcripciones insertadas
directamente (datos sintéticos). Ninguna ejecuta faster-whisper.
"""

import sqlite3

import pytest

from app.db.conexion import conectar, transaccion_inmediata
from app.db.migraciones import aplicar_migraciones
from app.modules.candidates import revision
from app.modules.contenido import generadores, service as contenido
from app.modules.contenido.generadores import (
    AVG_LOGPROB_MINIMO,
    NO_SPEECH_MAXIMO,
    PROBABILIDAD_PALABRAS_MINIMA,
    ConfianzaSegmento,
    ContextoClip,
    PlantillasSenales,
    TranscripcionClip,
)
from app.modules.transcripcion import service as transcripciones
from app.modules.transcripcion.adaptador import _probabilidad
from tests.ayudas_scoring import video_con_senales
from tests.ayudas_transcripcion import insertar
from tests.test_integracion_transcripcion import _candidato

FIABLE = ConfianzaSegmento(avg_logprob=-0.4, no_speech_prob=0.1, prob_palabras=0.8)
DUDOSO = ConfianzaSegmento(avg_logprob=-1.8, no_speech_prob=0.2, prob_palabras=0.3)
TITULO_NEUTRO = "Fragmento de 30 s (00:15–00:45)"


def _contexto(textos: tuple[str, ...], confianza: tuple) -> ContextoClip:
    return ContextoClip(
        inicio_ms=15_000,
        fin_ms=45_000,
        perfil_id="automatico",
        nivel="alta",
        desglose={"contraste_audio": 20.0},
        familias={"audio": True, "movimiento": False, "escena": False},
        transcripcion=TranscripcionClip("completa", textos, confianza),
    )


# --- Criterio de fiabilidad (puro) --------------------------------------------------------------


def test_los_criterios_provisionales_estan_en_un_solo_lugar():
    assert (AVG_LOGPROB_MINIMO, NO_SPEECH_MAXIMO, PROBABILIDAD_PALABRAS_MINIMA) == (-0.9, 0.6, 0.5)


@pytest.mark.parametrize(
    ("segmento", "fiable"),
    [
        (ConfianzaSegmento(-0.4, 0.1, 0.8), True),
        (ConfianzaSegmento(AVG_LOGPROB_MINIMO, NO_SPEECH_MAXIMO, PROBABILIDAD_PALABRAS_MINIMA), True),
        (ConfianzaSegmento(-0.91, 0.1, 0.8), False),
        (ConfianzaSegmento(-0.4, 0.61, 0.8), False),
        (ConfianzaSegmento(-0.4, 0.1, 0.49), False),
        (ConfianzaSegmento(-0.4, None, None), True),
        (ConfianzaSegmento(None, 0.1, 0.8), False),
        (ConfianzaSegmento(), False),
    ],
)
def test_un_segmento_es_fiable_solo_si_cumple_todos_los_criterios_medidos(segmento, fiable):
    assert segmento.es_fiable is fiable


# --- Generador de títulos (puro) ----------------------------------------------------------------


def test_segmento_fiable_genera_titulo_desde_la_transcripcion():
    texto = PlantillasSenales().generar(
        _contexto(("Hoy probamos la cámara nueva. ¿Vale la pena el cambio?",), (FIABLE,))
    )
    assert texto.fuente == "transcripcion"
    assert texto.titulo == "¿Vale la pena el cambio?"
    assert generadores.AVISO_TEXTO_POCO_FIABLE not in texto.avisos


def test_segmento_poco_fiable_genera_titulo_neutro_y_no_cita_el_texto():
    ilegible = "No le pote de ir, manido. Raco raco raco."
    texto = PlantillasSenales().generar(_contexto((ilegible,), (DUDOSO,)))
    assert texto.titulo == TITULO_NEUTRO
    assert texto.fuente == "senales"
    assert generadores.AVISO_TEXTO_POCO_FIABLE in texto.avisos
    for campo in (texto.titulo, texto.descripcion, texto.copy_social):
        assert "manido" not in campo


def test_segmento_sin_medidas_de_confianza_da_titulo_neutro_y_lo_indica():
    texto = PlantillasSenales().generar(_contexto(("¿Vale la pena el cambio de modelo?",), (None,)))
    assert texto.titulo == TITULO_NEUTRO
    assert generadores.AVISO_SIN_CONFIANZA in texto.avisos


def test_transcripcion_antigua_sin_lista_de_confianza_es_compatible():
    contexto = _contexto(("¿Vale la pena el cambio de modelo?",), ())
    texto = PlantillasSenales().generar(contexto)
    assert texto.titulo == TITULO_NEUTRO
    assert texto.fuente == "transcripcion", "El texto sigue citándose como antes; solo el título es neutro."
    assert generadores.AVISO_SIN_CONFIANZA in texto.avisos


def test_en_un_clip_mixto_solo_el_segmento_fiable_aporta_titulo_y_texto():
    texto = PlantillasSenales().generar(
        _contexto(
            ("Esto es basura ilegible total.", "¿Cuánto cuesta realmente mantener el proyecto?"),
            (DUDOSO, FIABLE),
        )
    )
    assert texto.titulo == "¿Cuánto cuesta realmente mantener el proyecto?"
    assert "basura" not in texto.descripcion
    assert generadores.AVISO_PARTE_POCO_FIABLE in texto.avisos


def test_un_segmento_dudoso_separa_las_oraciones_de_los_tramos_fiables():
    texto = PlantillasSenales().generar(
        _contexto(("Llegamos a la parte más", "XXXX ilegible", "importante del día"), (FIABLE, DUDOSO, FIABLE))
    )
    assert texto.titulo == "Llegamos a la parte más"


def test_sin_palabras_reconocidas_no_inventa_contenido():
    texto = PlantillasSenales().generar(_contexto((), ()))
    assert texto.fuente == "senales"
    assert texto.titulo == TITULO_NEUTRO
    assert generadores.AVISO_SIN_TEXTO_EN_INTERVALO in texto.avisos


@pytest.mark.parametrize("campo", ["titulo", "descripcion", "copy_social"])
def test_el_titulo_de_un_clip_dudoso_no_contiene_palabras_del_audio(campo):
    texto = PlantillasSenales().generar(_contexto(("Puy se metí este zapo huevo ahora mismo.",), (DUDOSO,)))
    assert "zapo" not in getattr(texto, campo)


# --- Adaptador ----------------------------------------------------------------------------------


@pytest.mark.parametrize(("valor", "esperado"), [(0.5, 0.5), (1.0000001, 1.0), (-0.01, 0.0), (None, None), (float("nan"), None)])
def test_la_probabilidad_se_limita_al_rango_de_la_base(valor, esperado):
    assert _probabilidad(valor) == esperado


# --- Esquema y persistencia (SQLite real) -------------------------------------------------------


@pytest.fixture
def bd(configuracion):
    conexion = conectar(configuracion.ruta_base_datos)
    aplicar_migraciones(conexion)
    yield conexion
    conexion.close()


def _columnas(conexion: sqlite3.Connection, tabla: str) -> dict[str, tuple]:
    return {fila[1]: fila for fila in conexion.execute(f"PRAGMA table_info({tabla})")}


def test_el_esquema_tiene_las_columnas_de_confianza_y_admiten_nulos(bd):
    segmentos = _columnas(bd, "segmentos_transcripcion")
    palabras = _columnas(bd, "palabras_transcripcion")
    for nombre in ("avg_logprob", "no_speech_prob"):
        assert segmentos[nombre][2] == "REAL" and segmentos[nombre][3] == 0
    assert palabras["probabilidad"][2] == "REAL" and palabras["probabilidad"][3] == 0


def test_migrar_una_base_con_transcripciones_conserva_sus_datos(configuracion):
    conexion = conectar(configuracion.ruta_base_datos)
    try:
        aplicar_migraciones(conexion, hasta=12)
        video = video_con_senales(conexion, duracion_s=600)
        conexion.execute(
            "INSERT INTO transcripciones (video_id, inicio_ms, fin_ms, modelo, idioma, estado, progreso, segmentos, "
            "srt_relativo, srt_sha256, srt_bytes) VALUES (?, 0, 600000, 'base', 'es', 'completado', 100, 1, 'a.srt', ?, 1)",
            (video, "0" * 64),
        )
        tid = conexion.execute("SELECT id FROM transcripciones").fetchone()[0]
        conexion.execute(
            "INSERT INTO segmentos_transcripcion (transcripcion_id, indice, inicio_ms, fin_ms, texto) "
            "VALUES (?, 0, 1000, 2000, 'texto anterior')",
            (tid,),
        )
        conexion.execute(
            "INSERT INTO palabras_transcripcion (transcripcion_id, indice, inicio_ms, fin_ms, texto) "
            "VALUES (?, 0, 1000, 1500, 'texto')",
            (tid,),
        )
        conexion.commit()

        assert aplicar_migraciones(conexion) == 14
        fila = conexion.execute("SELECT texto, avg_logprob, no_speech_prob FROM segmentos_transcripcion").fetchone()
        assert tuple(fila) == ("texto anterior", None, None)
        assert conexion.execute("SELECT texto, probabilidad FROM palabras_transcripcion").fetchone()[1] is None
        assert conexion.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert conexion.execute("PRAGMA foreign_key_check").fetchall() == []
    finally:
        conexion.close()


def test_la_base_rechaza_probabilidades_fuera_de_rango(bd):
    video = video_con_senales(bd, duracion_s=600)
    tid = insertar(bd, video, 0, 600_000)
    with pytest.raises(sqlite3.IntegrityError):
        bd.execute(
            "INSERT INTO segmentos_transcripcion (transcripcion_id, indice, inicio_ms, fin_ms, texto, no_speech_prob) "
            "VALUES (?, 0, 0, 10, 'x', 1.5)",
            (tid,),
        )
    with pytest.raises(sqlite3.IntegrityError):
        bd.execute(
            "INSERT INTO palabras_transcripcion (transcripcion_id, indice, inicio_ms, fin_ms, texto, probabilidad) "
            "VALUES (?, 0, 0, 10, 'x', -0.1)",
            (tid,),
        )


def test_la_confianza_se_guarda_y_se_recupera_con_la_media_de_sus_palabras(bd):
    video = video_con_senales(bd, duracion_s=600)
    tid = insertar(
        bd,
        video,
        0,
        600_000,
        segmentos=(
            (61_000, 64_000, "primer segmento", -0.5, 0.1),
            (65_000, 68_000, "segundo segmento", -1.4, 0.7),
            (200_000, 203_000, "fuera del intervalo", -0.3, 0.1),
        ),
        palabras=(
            (61_000, 62_000, "primer", 0.9),
            (62_000, 63_000, "segmento", 0.7),
            (65_000, 66_000, "segundo", 0.2),
        ),
    )
    medidos = transcripciones.textos_con_confianza(bd, tid, 60_000, 90_000)
    assert [m["texto"] for m in medidos] == ["primer segmento", "segundo segmento"]
    assert medidos[0]["avg_logprob"] == pytest.approx(-0.5)
    assert medidos[0]["no_speech_prob"] == pytest.approx(0.1)
    assert medidos[0]["prob_palabras"] == pytest.approx(0.8)
    assert medidos[1]["avg_logprob"] == pytest.approx(-1.4)
    assert medidos[1]["prob_palabras"] == pytest.approx(0.2)


def test_una_transcripcion_sin_medidas_devuelve_none_sin_fallar(bd):
    video = video_con_senales(bd, duracion_s=600)
    tid = insertar(bd, video, 0, 600_000, segmentos=((61_000, 64_000, "texto antiguo"),))
    medido = transcripciones.textos_con_confianza(bd, tid, 60_000, 90_000)[0]
    assert medido == {"texto": "texto antiguo", "avg_logprob": None, "no_speech_prob": None, "prob_palabras": None}


# --- Contenido de extremo a extremo, edición manual e historial ---------------------------------


def _clip_aceptado(bd, segmentos, palabras=()):
    video = video_con_senales(bd, duracion_s=600)
    candidato = _candidato(bd, video, 60_000, 90_000)
    insertar(bd, video, 0, 600_000, segmentos=segmentos, palabras=palabras)
    return candidato


def test_contenido_con_segmento_fiable_usa_la_frase_del_audio(bd):
    candidato = _clip_aceptado(bd, ((61_000, 64_000, "¿Vale la pena el cambio de modelo?", -0.4, 0.1),))
    creada = contenido.generar(bd, candidato)
    assert creada["fuente"] == "transcripcion"
    assert creada["titulo"] == "¿Vale la pena el cambio de modelo?"


def test_contenido_con_segmento_dudoso_usa_titulo_neutro(bd):
    candidato = _clip_aceptado(bd, ((61_000, 64_000, "No le pote de ir manido raco raco", -1.8, 0.2),))
    creada = contenido.generar(bd, candidato)
    assert creada["titulo"] == "Fragmento de 30 s (01:00–01:30)"
    assert "manido" not in (creada["descripcion"] or "")
    assert generadores.AVISO_TEXTO_POCO_FIABLE in creada["avisos"]


def test_contenido_con_transcripcion_antigua_usa_titulo_neutro(bd):
    candidato = _clip_aceptado(bd, ((61_000, 64_000, "¿Vale la pena el cambio de modelo?"),))
    creada = contenido.generar(bd, candidato)
    assert creada["titulo"] == "Fragmento de 30 s (01:00–01:30)"
    assert generadores.AVISO_SIN_CONFIANZA in creada["avisos"]


def test_la_edicion_manual_y_el_historial_siguen_funcionando(bd):
    candidato = _clip_aceptado(bd, ((61_000, 64_000, "¿Vale la pena el cambio de modelo?", -0.4, 0.1),))
    generada = contenido.generar(bd, candidato)
    manual = contenido.editar(
        bd, candidato, contenido.EdicionTexto(titulo="Mi título", descripcion=None, copy_social=None, hashtags=["clip"])
    )
    regenerada = contenido.generar(bd, candidato)

    historial = contenido.historial(bd, candidato)
    assert [v["numero"] for v in historial["versiones"]] == [3, 2, 1]
    assert historial["versiones"][2]["titulo"] == generada["titulo"], "La versión generada no cambia."
    assert manual["origen"] == "manual" and manual["titulo"] == "Mi título"
    assert regenerada["titulo"] == generada["titulo"]
    assert historial["desactualizado"] is False


def test_el_texto_generado_antes_de_las_medidas_no_figura_como_desactualizado(bd):
    candidato = _clip_aceptado(bd, ((61_000, 64_000, "texto antiguo con varias palabras"),))
    contenido.generar(bd, candidato)
    assert contenido.historial(bd, candidato)["desactualizado"] is False
