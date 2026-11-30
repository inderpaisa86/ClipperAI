"""Contenido de texto para candidatos aceptados (D-079 a D-081): generador, persistencia, historial y edición.

Las pruebas del generador no usan base de datos. Las de servicio usan SQLite real con análisis sintéticos
(`video_con_senales`), sin FFmpeg. Las pruebas de HTTP están en `test_contenido_api.py`.
"""

import socket
import sqlite3

import pytest

from app.core.errores import Conflicto, SolicitudInvalida
from app.core.rutas import RaizDatos
from app.db.conexion import conectar, transaccion_inmediata
from app.db.migraciones import aplicar_migraciones
from app.modules.candidates import revision
from app.modules.candidates import service as candidatos
from app.modules.contenido import generadores, service
from app.modules.contenido.generadores import ContextoClip, PlantillasSenales, tiempo
from app.perfiles.cargador import cargar_perfiles
from tests.ayudas_scoring import video_con_senales

GAMING = cargar_perfiles()["gaming"]
AUTOMATICO = cargar_perfiles()["automatico"]

# Palabras que afirmarían un suceso del juego o de la conversación. Ningún texto por señales puede contenerlas.
PALABRAS_PROHIBIDAS = (
    "elimin", "enfrent", "victori", "derrot", "ronda", "jugador", "conversaci", "discusi",
    "kill", "headshot", "gan", "muert", "entrevista", "anunci",
)


def _contexto(desglose: dict[str, float], familias: dict[str, bool] | None = None, perfil: str = "gaming", **extra):
    return ContextoClip(
        inicio_ms=extra.get("inicio_ms", 15_000),
        fin_ms=extra.get("fin_ms", 45_000),
        perfil_id=perfil,
        nivel=extra.get("nivel", "alta"),
        desglose=desglose,
        familias=familias if familias is not None else {"audio": True, "movimiento": True, "escena": True},
        advertencias=extra.get("advertencias", ()),
    )


DESGLOSE_SENALES = {
    "contraste_audio": 20.0,
    "movimiento_relativo": 5.0,
    "episodios_escena": 3.0,
    "cambio_brillo": 0.0,
    "salto_audio": 0.0,
    "contraste_tras_silencio": 0.0,
    "densidad_habla": 0.0,
    "palabras_clave": 0.0,
}


# --- Generador por plantillas (sin base de datos) ---------------------------------------------

def test_el_titulo_nombra_la_senal_mas_fuerte_con_su_intervalo():
    texto = PlantillasSenales().generar(_contexto(DESGLOSE_SENALES))
    assert texto.estado == "borrador"
    assert texto.fuente == "senales"
    assert texto.titulo == "Fragmento 00:15–00:45, marcado por señales técnicas"
    assert texto.senales == ("contraste_audio", "movimiento_relativo", "episodios_escena")
    assert "volumen" in texto.descripcion.lower(), "Las señales van en la descripción, no en el título."


@pytest.mark.parametrize("campo", ["titulo", "descripcion", "copy_social"])
def test_ningun_texto_por_senales_afirma_sucesos(campo):
    texto = PlantillasSenales().generar(_contexto(DESGLOSE_SENALES))
    valor = getattr(texto, campo).lower()
    for palabra in PALABRAS_PROHIBIDAS:
        assert palabra not in valor, f"'{palabra}' afirmaría un suceso en {campo}: {valor}"


def test_los_avisos_dicen_que_las_senales_no_describen_lo_que_ocurre():
    texto = PlantillasSenales().generar(_contexto(DESGLOSE_SENALES))
    assert any("No describe lo que ocurre en el video" in aviso for aviso in texto.avisos)
    assert any("Sin transcripción" in aviso for aviso in texto.avisos)


def test_las_caracteristicas_que_exigen_transcripcion_no_producen_texto():
    desglose = {**{k: 0.0 for k in DESGLOSE_SENALES}, "palabras_clave": 50.0, "densidad_habla": 40.0}
    texto = PlantillasSenales().generar(_contexto(desglose, {"audio": False, "movimiento": False, "escena": False}))
    assert texto.estado == generadores.ESTADO_CONTEXTO_INSUFICIENTE
    assert texto.titulo is None and texto.descripcion is None and texto.copy_social is None
    assert texto.senales == ()


def test_sin_senales_medidas_no_inventa_texto_y_lo_indica():
    texto = PlantillasSenales().generar(_contexto({k: 0.0 for k in DESGLOSE_SENALES}))
    assert texto.estado == "contexto_insuficiente"
    assert texto.fuente == "ninguna"
    assert texto.hashtags == ()
    assert any("no bastan" in aviso for aviso in texto.avisos)


def test_las_etiquetas_siguen_el_perfil():
    gaming = PlantillasSenales().generar(_contexto(DESGLOSE_SENALES, perfil="gaming"))
    automatico = PlantillasSenales().generar(_contexto(DESGLOSE_SENALES, perfil="automatico"))
    assert "#gaming" in gaming.hashtags
    assert automatico.hashtags == ("#clip",)


def test_el_mismo_contexto_da_el_mismo_texto():
    primero = PlantillasSenales().generar(_contexto(DESGLOSE_SENALES))
    segundo = PlantillasSenales().generar(_contexto(DESGLOSE_SENALES))
    assert primero == segundo


def test_una_advertencia_del_candidato_se_convierte_en_aviso():
    texto = PlantillasSenales().generar(_contexto(DESGLOSE_SENALES, advertencias=("nucleo_corto",)))
    assert any("núcleo del evento" in aviso for aviso in texto.avisos)


def test_formato_de_tiempo_con_y_sin_horas():
    assert tiempo(15_000) == "00:15"
    assert tiempo(3_725_000) == "1:02:05"


def test_el_generador_activo_cumple_el_protocolo_y_se_puede_cambiar():
    generador = service.GENERADOR_ACTIVO
    assert generador.id == "plantillas_senales"
    assert generador.version == "1.0.0"
    assert callable(generador.generar)


# --- Servicio, persistencia e historial (SQLite real) -----------------------------------------

def _escenario(configuracion, aceptar: bool = True):
    """Un candidato propuesto y, si `aceptar`, ya aceptado. Devuelve (conexión, candidato_id)."""
    conexion = conectar(configuracion.ruta_base_datos)
    aplicar_migraciones(conexion)
    video = video_con_senales(
        conexion,
        rafagas_db=((15.0, 18.0, -10.0), (40.0, 45.0, -10.0), (90.0, 92.0, -12.0), (100.0, 104.0, -10.0)),
        movimiento_alto=(60, 75),
        escenas_ms=(16_000, 42_000, 91_000, 101_000),
    )
    calculo = candidatos.calcular(conexion, video, GAMING)
    with transaccion_inmediata(conexion):
        generacion = candidatos.persistir(conexion, RaizDatos(configuracion.data_dir), video, None, calculo)
    candidato = candidatos.candidatos(conexion, generacion, "propuesto")[0]["id"]
    if aceptar:
        revision.revisar(conexion, candidato, "aceptado", "pendiente", None)
    return conexion, candidato


def _edicion(titulo: str = "Mi título", hashtags: list[str] | None = None) -> service.EdicionTexto:
    return service.EdicionTexto(
        titulo=titulo, descripcion="Texto propio.", copy_social=None, hashtags=hashtags or ["clip"]
    )


def test_generar_guarda_una_version_con_fuente_perfil_y_generador(configuracion):
    conexion, candidato = _escenario(configuracion)
    creada = service.generar(conexion, candidato)
    assert creada["numero"] == 1
    assert creada["origen"] == "generado"
    assert creada["fuente"] == "senales"
    assert creada["generador_id"] == "plantillas_senales"
    assert creada["generador_version"] == "1.0.0"
    assert creada["perfil_id"] == "gaming"
    assert creada["perfil_version"] == GAMING.version
    assert creada["idioma"] == "es"
    assert creada["estado"] == "borrador"
    assert creada["hashtags"] == ["#gaming", "#clip"]


def test_el_historial_sobrevive_a_un_reinicio_de_la_conexion(configuracion):
    conexion, candidato = _escenario(configuracion)
    creada = service.generar(conexion, candidato)
    conexion.close()

    nueva = conectar(configuracion.ruta_base_datos)
    try:
        historial = service.historial(nueva, candidato)
    finally:
        nueva.close()
    assert historial["vigente"]["id"] == creada["id"]
    assert historial["vigente"]["titulo"] == creada["titulo"]


def test_editar_crea_una_version_manual_y_conserva_la_generada(configuracion):
    conexion, candidato = _escenario(configuracion)
    generada = service.generar(conexion, candidato)
    manual = service.editar(conexion, candidato, _edicion("Título escrito a mano", ["#clip", "Directo"]))

    assert manual["numero"] == 2
    assert manual["origen"] == "manual"
    assert manual["titulo"] == "Título escrito a mano"
    assert manual["hashtags"] == ["#clip", "#Directo"]
    assert manual["fuente"] == generada["fuente"], "La edición conserva la fuente de la versión editada."
    assert manual["generador_id"] == "plantillas_senales"

    historial = service.historial(conexion, candidato)
    assert [v["numero"] for v in historial["versiones"]] == [2, 1]
    original = historial["versiones"][1]
    assert original["titulo"] == generada["titulo"], "La versión generada no cambia al editar."
    assert original["origen"] == "generado"


def test_regenerar_agrega_una_version_sin_borrar_las_anteriores(configuracion):
    conexion, candidato = _escenario(configuracion)
    service.generar(conexion, candidato)
    service.editar(conexion, candidato, _edicion())
    regenerada = service.generar(conexion, candidato)

    historial = service.historial(conexion, candidato)
    assert [v["numero"] for v in historial["versiones"]] == [3, 2, 1]
    assert historial["vigente"]["id"] == regenerada["id"]


def test_una_version_guardada_no_se_puede_modificar(configuracion):
    conexion, candidato = _escenario(configuracion)
    creada = service.generar(conexion, candidato)
    with pytest.raises(sqlite3.Error, match="no se modifica"):
        conexion.execute("UPDATE contenidos_clip SET titulo = 'otro' WHERE id = ?", (creada["id"],))


def test_el_texto_recien_generado_no_figura_como_desactualizado(configuracion):
    conexion, candidato = _escenario(configuracion)
    service.generar(conexion, candidato)
    assert service.historial(conexion, candidato)["desactualizado"] is False


def test_un_candidato_pendiente_o_descartado_no_recibe_contenido(configuracion):
    conexion, candidato = _escenario(configuracion, aceptar=False)
    with pytest.raises(Conflicto, match="aceptados"):
        service.generar(conexion, candidato)
    with pytest.raises(Conflicto, match="aceptados"):
        service.editar(conexion, candidato, _edicion())
    revision.revisar(conexion, candidato, "descartado", "pendiente", None)
    with pytest.raises(Conflicto, match="aceptados"):
        service.generar(conexion, candidato)
    assert service.historial(conexion, candidato)["versiones"] == []


def test_la_edicion_valida_titulo_y_etiquetas(configuracion):
    conexion, candidato = _escenario(configuracion)
    with pytest.raises(SolicitudInvalida, match="título"):
        service.editar(conexion, candidato, _edicion(titulo="   "))
    with pytest.raises(SolicitudInvalida, match="no es válida"):
        service.editar(conexion, candidato, _edicion(hashtags=["con espacios"]))
    with pytest.raises(SolicitudInvalida, match="máximo"):
        service.editar(conexion, candidato, _edicion(hashtags=[f"e{i}" for i in range(16)]))
    assert service.historial(conexion, candidato)["versiones"] == []


def test_se_puede_escribir_a_mano_cuando_las_senales_no_bastan(configuracion):
    conexion, candidato = _escenario(configuracion)
    # Simula un candidato sin señales medidas: el generador lo marca como contexto insuficiente.
    conexion.execute(
        "UPDATE candidatos SET desglose_json = '{}', familias_json = '{}' WHERE id = ?", (candidato,)
    )
    conexion.commit()
    texto = service.generar(conexion, candidato)
    assert texto["estado"] == "contexto_insuficiente" and texto["titulo"] is None

    manual = service.editar(conexion, candidato, _edicion("Escrito a mano"))
    assert manual["origen"] == "manual" and manual["fuente"] == "ninguna"


def test_generar_sin_conexion_a_internet_funciona(configuracion, monkeypatch):
    def bloqueado(*_args, **_kwargs):
        raise OSError("Red no disponible en esta prueba.")

    conexion, candidato = _escenario(configuracion)
    monkeypatch.setattr(socket.socket, "connect", bloqueado)
    monkeypatch.setattr(socket, "create_connection", bloqueado)
    creada = service.generar(conexion, candidato)
    assert creada["estado"] == "borrador"


def test_generar_no_escribe_archivos_en_el_directorio_de_datos(configuracion):
    conexion, candidato = _escenario(configuracion)
    antes = {ruta.relative_to(configuracion.data_dir) for ruta in configuracion.data_dir.rglob("*") if ruta.is_file()}
    service.generar(conexion, candidato)
    service.editar(conexion, candidato, _edicion())
    despues = {ruta.relative_to(configuracion.data_dir) for ruta in configuracion.data_dir.rglob("*") if ruta.is_file()}
    assert antes == despues, "El contenido vive en la base; no debe crear archivos."
