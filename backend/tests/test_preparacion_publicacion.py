"""Preparación de publicaciones (D-101): generación fiable, textos por plataforma, restaurar, SRT y ZIP.

Los dos primeros grupos no usan base de datos. Los de servicio y HTTP usan SQLite real y las exportaciones falsas de
`test_paquetes` (MP4 real, sin volver a ejecutar FFmpeg).
"""

import json
import zipfile

from app.core.errores import NoEncontrado
from app.db.conexion import conectar
from app.modules.contenido import generadores, service
from app.modules.contenido.generadores import (
    ConfianzaSegmento,
    ContextoClip,
    PlantillasSenales,
    TranscripcionClip,
)
from tests import ayudas_transcripcion
from tests.test_contenido import DESGLOSE_SENALES, PALABRAS_PROHIBIDAS, _contexto, _edicion, _escenario
from tests.test_paquetes import (  # noqa: F401  (los fixtures se usan por nombre)
    API,
    _crear_y_ejecutar,
    _descargar,
    escenario,
    pytestmark,
)

FIABLE = ConfianzaSegmento(avg_logprob=-0.2, no_speech_prob=0.05, prob_palabras=0.9)
DUDOSO = ConfianzaSegmento(avg_logprob=-1.4, no_speech_prob=0.1, prob_palabras=0.3)
FRASE = "¿Dónde está el resto del equipo ahora mismo?"
ALUCINACION = "Gracias por ver el video de hoy."


def _con_transcripcion(textos, confianza, cobertura="completa") -> ContextoClip:
    base = _contexto(DESGLOSE_SENALES)
    return ContextoClip(
        inicio_ms=base.inicio_ms,
        fin_ms=base.fin_ms,
        perfil_id=base.perfil_id,
        nivel=base.nivel,
        desglose=base.desglose,
        familias=base.familias,
        transcripcion=TranscripcionClip(cobertura=cobertura, textos=tuple(textos), confianza=tuple(confianza)),
    )


# --- Generación (sin base de datos) -----------------------------------------------------------

def test_con_transcripcion_fiable_el_titulo_sale_del_audio_y_cada_red_tiene_su_texto():
    texto = PlantillasSenales().generar(_con_transcripcion([FRASE, "Vamos por la derecha."], [FIABLE, FIABLE]))
    assert texto.fuente == "transcripcion" and texto.titulo == FRASE
    plataformas = texto.plataformas
    assert set(plataformas) == {"tiktok", "youtube_shorts", "instagram_reels"}
    assert FRASE in plataformas["tiktok"]["texto"]
    assert plataformas["youtube_shorts"]["titulo"] == texto.titulo
    assert plataformas["instagram_reels"]["texto"] != plataformas["tiktok"]["texto"]
    assert FRASE in plataformas["instagram_reels"]["texto"], "Reels cita la misma frase, con otra redacción."
    assert "#shorts" in plataformas["youtube_shorts"]["hashtags"]
    assert "#reels" in plataformas["instagram_reels"]["hashtags"]


def test_sin_transcripcion_los_textos_por_plataforma_no_afirman_sucesos():
    texto = PlantillasSenales().generar(_contexto(DESGLOSE_SENALES))
    assert texto.fuente == "senales"
    assert texto.plataformas["tiktok"]["texto"] == "Fragmento de 30 s del video."
    for plataforma in texto.plataformas.values():
        for campo in ("titulo", "texto"):
            valor = (plataforma[campo] or "").lower()
            assert not any(palabra in valor for palabra in PALABRAS_PROHIBIDAS), valor
    assert texto.plataformas["tiktok"]["texto"] != texto.plataformas["instagram_reels"]["texto"]


def test_texto_dudoso_no_se_usa_como_titulo_ni_como_afirmacion():
    texto = PlantillasSenales().generar(_con_transcripcion([FRASE, "Vamos por la derecha ahora."], [DUDOSO, DUDOSO]))
    assert texto.fuente == "senales"
    assert texto.titulo.startswith("Fragmento de 30 s")
    assert FRASE not in " ".join(
        [texto.descripcion or "", texto.copy_social or ""]
        + [p["texto"] or "" for p in texto.plataformas.values()]
    )
    assert generadores.AVISO_TEXTO_POCO_FIABLE in texto.avisos


def test_frases_repetidas_del_reconocimiento_se_descartan():
    segmentos = [FRASE, ALUCINACION, ALUCINACION, ALUCINACION, "Cubran la puerta del fondo."]
    texto = PlantillasSenales().generar(_con_transcripcion(segmentos, [FIABLE] * 5))
    assert ALUCINACION not in (texto.descripcion or "")
    assert ALUCINACION not in " ".join(p["texto"] or "" for p in texto.plataformas.values())
    assert generadores.AVISO_REPETICIONES in texto.avisos
    assert texto.frase is not None and ALUCINACION not in texto.frase


def test_un_segmento_que_repite_palabras_en_bucle_no_sirve_de_texto():
    bucle = "no no no no no no vamos"
    texto = PlantillasSenales().generar(_con_transcripcion([bucle], [FIABLE]))
    assert texto.fuente == "senales"
    assert bucle not in (texto.descripcion or "")


def test_una_transcripcion_solo_repetida_cae_a_titulo_neutro_sin_bloquear_el_contenido():
    segmentos = [ALUCINACION] * 4
    texto = PlantillasSenales().generar(_con_transcripcion(segmentos, [FIABLE] * 4))
    assert texto.estado == "borrador" and texto.titulo.startswith("Fragmento de 30 s")
    assert texto.plataformas is not None


def test_sin_senales_ni_transcripcion_no_hay_textos_por_plataforma():
    texto = PlantillasSenales().generar(_contexto({}, familias={}))
    assert texto.estado == "contexto_insuficiente" and texto.plataformas is None


# --- Servicio: plataformas, versiones y restauración ------------------------------------------

def test_generar_guarda_un_texto_por_plataforma_dentro_de_los_limites(configuracion):
    conexion, candidato = _escenario(configuracion)
    creada = service.generar(conexion, candidato)
    textos = service.historial(conexion, candidato)["plataformas"]
    assert textos["derivado"] is False and textos["origen"] == "generado"
    for nombre, limites in service.LIMITES_PLATAFORMA.items():
        valor = textos["textos"][nombre]
        assert len(valor["texto"]) <= limites["texto"]
        assert len(valor["hashtags"]) <= limites["hashtags"]
        if limites["titulo"] == 0:
            assert valor["titulo"] is None
    assert creada["plataformas"] == {n: textos["textos"][n] for n in service.PLATAFORMAS}


def test_restaurar_crea_una_version_nueva_y_conserva_el_historial(configuracion):
    conexion, candidato = _escenario(configuracion)
    primera = service.generar(conexion, candidato)
    service.editar(conexion, candidato, _edicion("Título escrito a mano"))
    restaurada = service.restaurar(conexion, candidato, primera["numero"])
    historial = service.historial(conexion, candidato)
    assert [v["numero"] for v in historial["versiones"]] == [3, 2, 1]
    assert restaurada["numero"] == 3 and restaurada["restaurada_de"] == 1
    assert restaurada["titulo"] == primera["titulo"]
    assert restaurada["origen"] == "generado", "La copia conserva si el texto era generado o manual."
    assert historial["versiones"][1]["titulo"] == "Título escrito a mano", "La edición sigue en el historial."
    assert any("Copia de la versión 1" in a for a in restaurada["avisos"])
    assert historial["desactualizado"] is False


def test_restaurar_una_edicion_manual_conserva_su_origen_manual(configuracion):
    conexion, candidato = _escenario(configuracion)
    service.generar(conexion, candidato)
    manual = service.editar(conexion, candidato, _edicion("Mi versión"))
    service.generar(conexion, candidato)
    restaurada = service.restaurar(conexion, candidato, manual["numero"])
    assert restaurada["origen"] == "manual" and restaurada["titulo"] == "Mi versión"


def test_restaurar_una_version_inexistente_falla(configuracion):
    conexion, candidato = _escenario(configuracion)
    service.generar(conexion, candidato)
    try:
        service.restaurar(conexion, candidato, 9)
    except NoEncontrado:
        return
    raise AssertionError("Debía lanzar NoEncontrado.")


def test_api_restaurar_y_version_inexistente(cliente, configuracion):
    _, candidato = _escenario(configuracion)
    cliente.post(f"{API}/candidatos/{candidato}/contenido/generaciones")
    ok = cliente.post(f"{API}/candidatos/{candidato}/contenido/versiones/1/restaurar")
    assert ok.status_code == 201 and ok.json()["numero"] == 2
    assert cliente.post(f"{API}/candidatos/{candidato}/contenido/versiones/7/restaurar").status_code == 404


# --- SRT con los límites vigentes -------------------------------------------------------------

def _transcribir(configuracion, video_id, palabras):
    conexion = conectar(configuracion.ruta_base_datos)
    try:
        ayudas_transcripcion.insertar(conexion, video_id, 0, 600_000, palabras=palabras)
    finally:
        conexion.close()


def test_subtitulos_usan_los_limites_ajustados(cliente, escenario):
    a = escenario["a"]  # Clip A: 60 s a 90 s.
    _transcribir(
        escenario["configuracion"],
        escenario["video"],
        ((61_000, 61_500, "hola"), (70_000, 70_500, "amigos"), (71_000, 71_500, "listos")),
    )
    antes = cliente.get(f"{API}/candidatos/{a['id']}/subtitulos").json()
    assert antes["disponible"] and antes["cobertura"] == "completa" and antes["bloques"] >= 1

    # Se recorta el clip para que empiece en 69 s: "hola" queda fuera y los tiempos son relativos a 69 s.
    ajuste = cliente.post(f"{API}/candidatos/{a['id']}/ajustes", json={"inicio_ms": 69_000, "fin_ms": 85_000})
    assert ajuste.status_code == 201, ajuste.text
    srt = cliente.get(f"{API}/candidatos/{a['id']}/subtitulos/archivo")
    assert srt.status_code == 200
    assert "attachment" in srt.headers["content-disposition"]
    texto = srt.content.decode("utf-8")
    assert "hola" not in texto
    assert texto.startswith("1\n00:00:01,000 --> ")


def test_sin_transcripcion_no_hay_subtitulos_y_se_explica(cliente, escenario):
    b = escenario["b"]
    estado = cliente.get(f"{API}/candidatos/{b['id']}/subtitulos").json()
    assert estado["disponible"] is False and "no tiene transcripción" in estado["motivo"]
    assert cliente.get(f"{API}/candidatos/{b['id']}/subtitulos/archivo").status_code == 404


def test_transcripcion_parcial_no_genera_subtitulos(cliente, escenario):
    conexion = conectar(escenario["configuracion"].ruta_base_datos)
    try:
        ayudas_transcripcion.insertar(
            conexion, escenario["video"], 0, 75_000, palabras=((61_000, 61_500, "hola"),)
        )
    finally:
        conexion.close()
    estado = cliente.get(f"{API}/candidatos/{escenario['a']['id']}/subtitulos").json()
    assert estado["disponible"] is False and estado["cobertura"] == "parcial"
    assert "una parte" in estado["motivo"]


# --- Vista consolidada ------------------------------------------------------------------------

def test_preparacion_deriva_los_estados_de_los_datos_reales(cliente, escenario):
    a = cliente.get(f"{API}/candidatos/{escenario['a']['id']}/preparacion").json()
    assert a["listo_para_paquete"] is True
    assert a["exportaciones"]["original"]["estado"] == "listo"
    assert a["exportaciones"]["vertical_9_16"]["estado"] == "listo"
    estados = {r["id"]: r["estado"] for r in a["recursos"]}
    assert estados["titulo"] == "listo" and estados["tiktok"] == "listo"
    assert estados["subtitulos"] == "opcional", "Sin transcripción los SRT no bloquean la preparación."
    assert a["titulo"] == "Título escrito a mano"

    b = cliente.get(f"{API}/candidatos/{escenario['b']['id']}/preparacion").json()
    assert b["contenido"] is None and b["listo_para_paquete"] is False
    assert b["exportaciones"]["vertical_9_16"]["estado"] == "sin_exportar"
    assert "Título" in b["faltantes"] and "Video vertical 9:16" in b["faltantes"]

    d = cliente.get(f"{API}/candidatos/{escenario['d']['id']}/preparacion").json()
    assert d["exportaciones"]["original"]["estado"] == "en_curso"


def test_preparacion_detecta_exportacion_de_otros_limites(cliente, escenario):
    a = escenario["a"]
    cliente.post(f"{API}/candidatos/{a['id']}/ajustes", json={"inicio_ms": 62_000, "fin_ms": 88_000})
    datos = cliente.get(f"{API}/candidatos/{a['id']}/preparacion").json()
    assert datos["exportaciones"]["original"]["estado"] == "otros_limites"
    assert datos["limites"]["inicio_ms"] == 62_000
    assert datos["listo_para_paquete"] is False, "Con los límites nuevos todavía no hay MP4 exportado."


def test_preparacion_de_candidato_inexistente_responde_404(cliente):
    assert cliente.get(f"{API}/candidatos/999999/preparacion").status_code == 404


# --- ZIP --------------------------------------------------------------------------------------

def test_zip_incluye_textos_por_plataforma_metadatos_y_readme(cliente, escenario):
    fila = _crear_y_ejecutar(cliente, escenario)
    assert fila["estado"] == "completado", fila["error"]
    with _descargar(cliente, fila["id"]) as zf:
        nombres = zf.namelist()
        assert len(set(nombres)) == len(nombres)
        tiktok = zf.read("publicacion/clip_01_tiktok.txt").decode("utf-8")
        shorts = zf.read("publicacion/clip_01_youtube_shorts.txt").decode("utf-8")
        reels = zf.read("publicacion/clip_01_instagram_reels.txt").decode("utf-8")
        meta = json.loads(zf.read("metadatos/clip_01.json").decode("utf-8"))
        sin_texto = json.loads(zf.read("metadatos/clip_02.json").decode("utf-8"))
        leeme = zf.read("README.txt").decode("utf-8")
        indice = zf.read("indice_general.txt").decode("utf-8")
    assert tiktok.startswith("TikTok") and "Hashtags:" in tiktok
    assert shorts.startswith("YouTube Shorts") and "Título:" in shorts
    assert reels.startswith("Instagram Reels")
    assert meta["limites"] == {"inicio_ms": 60_000, "fin_ms": 90_000, "duracion_ms": 30_000}
    assert meta["contenido"]["origen"] == "manual" and meta["contenido"]["version"] == 2
    assert meta["subtitulos"] == {"disponible": False, "archivo": None}
    assert {a["formato"] for a in meta["archivos"]} == {"original", "vertical_9_16"}
    assert all(len(a["sha256"]) == 64 for a in meta["archivos"])
    assert sin_texto["contenido"] is None
    assert "clips/" in leeme and "publicacion/" in leeme and "Antes de publicar" in leeme
    assert "publicacion/clip_01_tiktok.txt" in indice
    assert str(escenario["configuracion"].data_dir) not in leeme + json.dumps(meta)


def test_zip_con_srt_lo_enlaza_en_los_metadatos_y_usa_limites_vigentes(cliente, escenario):
    _transcribir(escenario["configuracion"], escenario["video"], ((61_000, 61_500, "hola"), (62_000, 62_400, "qué")))
    fila = _crear_y_ejecutar(cliente, escenario)
    assert fila["estado"] == "completado", fila["error"]
    with _descargar(cliente, fila["id"]) as zf:
        meta = json.loads(zf.read("metadatos/clip_01.json").decode("utf-8"))
        assert "subtitulos/clip_01.srt" in zf.namelist()
    assert meta["subtitulos"] == {"disponible": True, "archivo": "subtitulos/clip_01.srt"}


def test_zip_sin_srt_cuando_no_hay_transcripcion_utilizable(cliente, escenario):
    fila = _crear_y_ejecutar(cliente, escenario)
    with _descargar(cliente, fila["id"]) as zf:
        assert not any(n.startswith("subtitulos/") for n in zf.namelist())
        assert isinstance(zf, zipfile.ZipFile)
