"""Integración de la transcripción con candidatos, contenido y subtítulos (D-088, D-089).

Las pruebas puras no usan base de datos. Las de la segunda parte usan SQLite real con transcripciones insertadas
directamente. Ninguna ejecuta el motor de faster-whisper: son datos sintéticos.
"""

import pytest

from app.db.conexion import conectar, transaccion_inmediata
from app.db.migraciones import aplicar_migraciones
from app.modules.candidates import revision
from app.modules.candidates import service as candidatos
from app.modules.contenido import generadores, service as contenido
from app.modules.contenido.generadores import ContextoClip, PlantillasSenales, TranscripcionClip
from app.modules.transcripcion import service as transcripciones, srt
from tests.ayudas_scoring import video_con_senales
from tests.ayudas_transcripcion import insertar

DESGLOSE = {"contraste_audio": 20.0, "movimiento_relativo": 5.0, "episodios_escena": 3.0}


def _contexto(transcripcion: TranscripcionClip | None = None) -> ContextoClip:
    return ContextoClip(
        inicio_ms=15_000,
        fin_ms=45_000,
        perfil_id="gaming",
        nivel="alta",
        desglose=dict(DESGLOSE),
        familias={"audio": True, "movimiento": True, "escena": True},
        transcripcion=transcripcion,
    )


# --- Recorte temporal (puro) -------------------------------------------------------------------


def test_recortar_asigna_por_punto_medio_y_ajusta_tiempos_al_clip():
    elementos = [
        (9_000, 12_000, "antes"),
        (14_000, 16_000, "entra"),
        (38_000, 46_000, "cruza"),
        (46_000, 48_000, "despues"),
    ]
    assert srt.recortar_al_intervalo(elementos, 15_000, 45_000) == [
        (0, 1_000, "entra"),
        (23_000, 30_000, "cruza"),
    ]


def test_recortar_sin_elementos_devuelve_lista_vacia():
    assert srt.recortar_al_intervalo([], 0, 1_000) == []


# --- Generador con transcripción (puro) --------------------------------------------------------


def test_con_transcripcion_el_texto_cita_lo_reconocido_y_se_marca_automatico():
    contexto = _contexto(TranscripcionClip("completa", ("vamos a por el segundo", "no lo veo bien")))
    texto = PlantillasSenales().generar(contexto)
    assert texto.estado == "borrador"
    assert texto.fuente == "transcripcion"
    assert "«vamos a por el segundo no lo veo bien»" in texto.descripcion
    assert generadores.AVISO_TRANSCRIPCION_AUTOMATICA in texto.avisos
    assert generadores.AVISO_COBERTURA_PARCIAL not in texto.avisos
    assert texto.titulo == "Fragmento de 30 s (00:15–00:45)", "Sin medidas de confianza el título es neutro."
    assert generadores.AVISO_SIN_CONFIANZA in texto.avisos
    assert "Señales detectadas" in texto.descripcion, "Las señales medidas se mantienen junto al texto."


def test_con_pocas_palabras_el_texto_no_se_usa_y_se_indica():
    texto = PlantillasSenales().generar(_contexto(TranscripcionClip("completa", ("sí",))))
    assert texto.fuente == "senales"
    assert generadores.AVISO_TEXTO_INSUFICIENTE in texto.avisos
    assert generadores.AVISO_SIN_TRANSCRIPCION not in texto.avisos


def test_transcripcion_sin_texto_en_el_intervalo_se_indica():
    texto = PlantillasSenales().generar(_contexto(TranscripcionClip("completa", ())))
    assert texto.fuente == "senales"
    assert generadores.AVISO_SIN_TEXTO_EN_INTERVALO in texto.avisos


def test_cobertura_parcial_se_indica_en_el_aviso():
    texto = PlantillasSenales().generar(
        _contexto(TranscripcionClip("parcial", ("uno dos tres cuatro cinco",)))
    )
    assert texto.fuente == "transcripcion"
    assert generadores.AVISO_COBERTURA_PARCIAL in texto.avisos


def test_sin_transcripcion_el_texto_es_el_de_siempre():
    texto = PlantillasSenales().generar(_contexto(None))
    assert texto.fuente == "senales"
    assert generadores.AVISO_SIN_TRANSCRIPCION in texto.avisos
    assert generadores.AVISO_TRANSCRIPCION_AUTOMATICA not in texto.avisos


def test_un_extracto_largo_corta_en_palabra_completa():
    # Palabras distintas: una frase que repite la misma palabra se descarta como error de reconocimiento (D-101).
    frase = " ".join(f"palabra{i}" for i in range(100))
    texto = PlantillasSenales().generar(_contexto(TranscripcionClip("completa", (frase,))))
    extracto = texto.descripcion.split("«", 1)[1].split("»", 1)[0]
    assert extracto.endswith("…")
    assert len(extracto) <= generadores.MAXIMO_CARACTERES_EXTRACTO + 1
    assert all(palabra.startswith("palabra") for palabra in extracto.rstrip("…").split())


# --- Persistencia y tiempos (SQLite real) ------------------------------------------------------


@pytest.fixture
def bd(configuracion):
    conexion = conectar(configuracion.ruta_base_datos)
    aplicar_migraciones(conexion)
    yield conexion
    conexion.close()


def _candidato(conexion, video: int, inicio_ms: int, fin_ms: int, aceptar: bool = True) -> int:
    """Un candidato propuesto insertado directamente, con la misma forma que usa test_paquetes."""
    with transaccion_inmediata(conexion):
        generacion = conexion.execute(
            "INSERT INTO generaciones (video_id, perfil_id, perfil_version, config_hash, config_json, "
            "algoritmo_version, version_audio, version_video, entradas_digest, caracteristicas_activas_json, "
            "pesos_efectivos_json, normalizacion_json, huella_logica, agregacion_json, rechazos_resumen_json) "
            "VALUES (?, 'gaming', '1.0.0', ?, '{}', '1.0.0', '1.0.0', '1.0.0', ?, '{}', '{}', '{}', ?, '{}', '{}')",
            (video, "0" * 64, "1" * 64, "2" * 64),
        ).lastrowid
        candidato = conexion.execute(
            "INSERT INTO candidatos (generacion_id, video_id, origen, inicio_ms, fin_ms, nucleo_inicio_ms, "
            "nucleo_fin_ms, segundos_evento_json, puntuacion, nivel, razon, desglose_json, familias_json, "
            "eventos_json, advertencias_json, estado_revision) "
            "VALUES (?, ?, 'propuesto', ?, ?, ?, ?, '[]', 80.0, 'alta', 'Pico de audio con cambio de escena.', "
            "'{\"contraste_audio\": 20.0, \"movimiento_relativo\": 5.0}', "
            "'{\"audio\": true, \"movimiento\": true, \"escena\": false}', '[]', '[]', 'pendiente')",
            (generacion, video, inicio_ms, fin_ms, inicio_ms + 5_000, fin_ms - 5_000),
        ).lastrowid
    if aceptar:
        revision.revisar(conexion, candidato, "aceptado", "pendiente", None)
    return candidato


@pytest.fixture
def video(bd):
    return video_con_senales(bd, duracion_s=600)


def test_de_intervalo_prefiere_la_transcripcion_que_cubre_el_intervalo_por_completo(bd, video):
    completa = insertar(bd, video, 0, 600_000, ((1_000, 2_000, "texto"),))
    insertar(bd, video, 60_000, 120_000)  # Más reciente, pero solo solapa el intervalo.
    referencia = transcripciones.de_intervalo(bd, video, 100_000, 200_000)
    assert referencia == {"transcripcion_id": completa, "cobertura": "completa"}


def test_de_intervalo_devuelve_parcial_si_ninguna_cubre_el_intervalo(bd, video):
    parcial = insertar(bd, video, 0, 300_000)
    referencia = transcripciones.de_intervalo(bd, video, 250_000, 350_000)
    assert referencia == {"transcripcion_id": parcial, "cobertura": "parcial"}


def test_de_intervalo_sin_solapes_devuelve_none(bd, video):
    insertar(bd, video, 0, 100_000)
    assert transcripciones.de_intervalo(bd, video, 200_000, 300_000) is None


def test_textos_del_intervalo_solo_incluyen_segmentos_de_ese_intervalo(bd, video):
    tid = insertar(
        bd,
        video,
        0,
        600_000,
        ((61_000, 64_000, "vamos a por el segundo ahora"), (200_000, 203_000, "texto de otro momento")),
    )
    assert transcripciones.textos_del_intervalo(bd, tid, 60_000, 90_000) == ["vamos a por el segundo ahora"]


def test_subtitulos_del_intervalo_son_relativos_al_clip_y_conservan_tildes(bd, video):
    insertar(
        bd,
        video,
        0,
        600_000,
        palabras=(
            (10_000, 10_400, "antes"),  # Fuera del intervalo.
            (59_800, 60_600, "cruce"),  # Cruza el inicio, su punto medio cae dentro.
            (62_000, 62_400, "¡Vamos"),
            (62_500, 62_900, "a"),
            (63_000, 63_600, "él"),
        ),
    )
    texto = transcripciones.subtitulos_del_intervalo(bd, video, 60_000, 90_000)
    assert texto is not None
    assert "antes" not in texto
    assert texto.startswith("1\n00:00:00,000 --> 00:00:03,600\n")
    assert "cruce ¡Vamos a él" in texto


def test_subtitulos_no_se_generan_con_cobertura_parcial(bd, video):
    insertar(bd, video, 60_000, 75_000, palabras=((62_000, 62_400, "hola"),))
    assert transcripciones.subtitulos_del_intervalo(bd, video, 60_000, 90_000) is None


def test_subtitulos_no_se_generan_si_el_intervalo_no_tiene_palabras(bd, video):
    insertar(bd, video, 0, 600_000, palabras=((10_000, 10_400, "lejos"),))
    assert transcripciones.subtitulos_del_intervalo(bd, video, 60_000, 90_000) is None


def test_el_candidato_con_transcripcion_recibe_el_texto_de_su_intervalo(bd, video):
    candidato = _candidato(bd, video, 60_000, 90_000)
    insertar(
        bd,
        video,
        0,
        600_000,
        segmentos=((61_000, 64_000, "vamos a por el segundo ahora"), (200_000, 203_000, "texto lejano")),
    )
    creada = contenido.generar(bd, candidato)
    assert creada["fuente"] == "transcripcion"
    assert "vamos a por el segundo ahora" in creada["descripcion"]
    assert "lejano" not in creada["descripcion"]


def test_una_transcripcion_nueva_deja_marcada_como_desactualizada_la_version_anterior(bd, video):
    candidato = _candidato(bd, video, 60_000, 90_000)
    contenido.generar(bd, candidato)
    assert contenido.historial(bd, candidato)["desactualizado"] is False

    insertar(bd, video, 0, 600_000, segmentos=((61_000, 64_000, "vamos a por el segundo ahora"),))
    assert contenido.historial(bd, candidato)["desactualizado"] is True

    regenerada = contenido.generar(bd, candidato)
    assert regenerada["fuente"] == "transcripcion"
    historial = contenido.historial(bd, candidato)
    assert historial["desactualizado"] is False
    assert len(historial["versiones"]) == 2, "Regenerar añade una versión y conserva la anterior."


def test_sin_transcripcion_una_version_no_queda_desactualizada(bd, video):
    candidato = _candidato(bd, video, 60_000, 90_000)
    creada = contenido.generar(bd, candidato)
    assert creada["fuente"] == "senales"
    assert contenido.historial(bd, candidato)["desactualizado"] is False


def test_estado_de_candidatos_distingue_texto_suficiente_subtitulos_y_ausencia(bd, video):
    con_texto = _candidato(bd, video, 60_000, 90_000)
    sin_transcripcion = _candidato(bd, video, 400_000, 430_000)
    sin_voz = _candidato(bd, video, 200_000, 230_000)
    insertar(
        bd,
        video,
        0,
        300_000,
        segmentos=((61_000, 64_000, "vamos a por el segundo ahora"),),
        palabras=((61_000, 61_400, "vamos"), (61_500, 61_900, "a"), (62_000, 62_400, "por"), (62_500, 62_900, "el")),
    )
    lista = [candidatos.detalle_candidato(bd, cid) for cid in (con_texto, sin_transcripcion, sin_voz)]

    estado = contenido.estado_de_candidatos(bd, video, lista)

    assert estado[0]["transcripcion"] == {
        "disponible": True, "cobertura": "completa", "texto_suficiente": True, "subtitulos": True,
    }
    assert estado[0]["contenido_fuente"] is None, "Sin contenido generado no hay fuente."
    assert estado[1]["transcripcion"] == {
        "disponible": False, "cobertura": None, "texto_suficiente": False, "subtitulos": False,
    }
    assert estado[2]["transcripcion"] == {
        "disponible": True, "cobertura": "completa", "texto_suficiente": False, "subtitulos": False,
    }

    contenido.generar(bd, con_texto)
    tras_generar = contenido.estado_de_candidatos(bd, video, [candidatos.detalle_candidato(bd, con_texto)])
    assert tras_generar[0]["contenido_fuente"] == "transcripcion"
