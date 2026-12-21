"""Paquete de publicación ZIP (D-082): selección, textos, estructura del ZIP, errores y limpieza.

El escenario usa candidatos reales del motor de scoring. Las exportaciones se registran directamente: el archivo
de cada exportación es un MP4 real generado con FFmpeg, pero no se vuelve a ejecutar la exportación (ya cubierta
por test_exportacion.py). Solo la prueba final de reproducibilidad usa FFprobe sobre el MP4 del ZIP.
"""

import hashlib
import io
import re
import zipfile
from pathlib import Path

import pytest

from app.core.rutas import RaizDatos
from app.db.conexion import conectar, transaccion_inmediata
from app.db.migraciones import aplicar_migraciones
from app.jobs import service as trabajos
from app.jobs.ejecutar import ejecutar
from app.modules.candidates import revision, service
from app.modules.contenido import service as contenido
from app.modules.exportacion import service as exportaciones
from app.modules.paquetes.service import NOMBRE_INDICE
from app.modules.videos.ffprobe import leer_metadatos
from tests import ayudas_transcripcion
from tests.ayudas_scoring import video_con_senales
from tests.conftest import requiere_ffmpeg

API = "/api/v1"
pytestmark = requiere_ffmpeg

PATRON_NOMBRE = re.compile(r"^ClipperAI_[A-Za-z0-9_]+_\d{4}-\d{2}-\d{2}_\d{4}\.zip$")


def _ejecutar_pendientes(configuracion) -> int:
    """Ejecuta los trabajos en cola con el mismo camino que el worker. Devuelve cuántos ejecutó."""
    conexion = conectar(configuracion.ruta_base_datos)
    try:
        ejecutados = 0
        while True:
            token = f"tok-paquete-{ejecutados}-{trabajos.ahora_iso()}"
            trabajo = trabajos.reclamar_siguiente(conexion, token)
            if trabajo is None:
                return ejecutados
            ejecutar(trabajo, token, configuracion.ruta_base_datos, configuracion.data_dir, 5.0)
            ejecutados += 1
    finally:
        conexion.close()


def _exportacion_falsa(conexion, raiz: RaizDatos, video_id: int, candidato: dict, formato: str, datos: bytes | None):
    """Registra una exportación. Con `datos` se completa con ese archivo; sin `datos` queda en cola."""
    proyecto_id = conexion.execute("SELECT proyecto_id FROM videos WHERE id = ?", (video_id,)).fetchone()[0]
    with transaccion_inmediata(conexion):
        if datos is None:
            conexion.execute(
                "INSERT INTO exportaciones (candidato_id, generacion_id, video_id, formato, inicio_ms, fin_ms, estado) "
                "VALUES (?, ?, ?, ?, ?, ?, 'en_cola')",
                (candidato["id"], candidato["generacion_id"], video_id, formato, candidato["inicio_ms"], candidato["fin_ms"]),
            )
            return
        relativo = exportaciones.ruta_relativa(proyecto_id, video_id, candidato["generacion_id"], candidato["id"], formato)
        destino = raiz.resolver(relativo)
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_bytes(datos)
        conexion.execute(
            "INSERT INTO exportaciones (candidato_id, generacion_id, video_id, formato, inicio_ms, fin_ms, estado, "
            "archivo_relativo, archivo_sha256, archivo_bytes) VALUES (?, ?, ?, ?, ?, ?, 'completado', ?, ?, ?)",
            (
                candidato["id"],
                candidato["generacion_id"],
                video_id,
                formato,
                candidato["inicio_ms"],
                candidato["fin_ms"],
                relativo,
                hashlib.sha256(datos).hexdigest(),
                len(datos),
            ),
        )


@pytest.fixture
def escenario(configuracion, generar_video):
    """Video con cuatro candidatos aceptados, descartados o exportándose, y exportaciones de distintos estados.

    A (primero): original y vertical, con texto generado y después editado a mano.
    B: solo original, sin texto.
    C: exportado y después descartado. No debe entrar.
    D: aceptado con la exportación en cola. No debe entrar.
    """
    conexion = conectar(configuracion.ruta_base_datos)
    aplicar_migraciones(conexion)
    fuente = generar_video("fuente.mp4", audio=True, segundos=5)
    contenido_mp4 = fuente.read_bytes()
    video = video_con_senales(conexion, duracion_s=600)
    conexion.execute("UPDATE videos SET ruta_original = ? WHERE id = ?", (str(fuente), video))
    conexion.commit()
    raiz = RaizDatos(configuracion.data_dir)
    # Una generación y cuatro candidatos propuestos, insertados directamente. El motor de scoring no
    # siempre produce varios candidatos con señales sintéticas, y aquí solo importa la selección del paquete.
    with transaccion_inmediata(conexion):
        generacion = conexion.execute(
            "INSERT INTO generaciones (video_id, perfil_id, perfil_version, config_hash, config_json, "
            "algoritmo_version, version_audio, version_video, entradas_digest, caracteristicas_activas_json, "
            "pesos_efectivos_json, normalizacion_json, huella_logica, agregacion_json, rechazos_resumen_json) "
            "VALUES (?, 'gaming', '1.0.0', ?, '{}', '1.0.0', '1.0.0', '1.0.0', ?, '{}', '{}', '{}', ?, '{}', '{}')",
            (video, "0" * 64, "1" * 64, "2" * 64),
        ).lastrowid
        for inicio_ms in (60_000, 180_000, 300_000, 420_000):
            conexion.execute(
                "INSERT INTO candidatos (generacion_id, video_id, origen, inicio_ms, fin_ms, nucleo_inicio_ms, "
                "nucleo_fin_ms, segundos_evento_json, puntuacion, nivel, razon, desglose_json, familias_json, "
                "eventos_json, advertencias_json, estado_revision) "
                "VALUES (?, ?, 'propuesto', ?, ?, ?, ?, '[]', 80.0, 'alta', 'Pico de audio con cambio de escena.', "
                "'{}', '{}', '[]', '[]', 'pendiente')",
                (generacion, video, inicio_ms, inicio_ms + 30_000, inicio_ms + 5_000, inicio_ms + 25_000),
            )
    propuestos = sorted(service.candidatos(conexion, generacion, "propuesto"), key=lambda c: c["inicio_ms"])
    assert len(propuestos) == 4
    a, b, c, d = propuestos

    for candidato in (a, b, c, d):
        revision.revisar(conexion, candidato["id"], "aceptado", "pendiente", None)
    revision.revisar(conexion, c["id"], "descartado", "aceptado", None)

    _exportacion_falsa(conexion, raiz, video, a, "original", contenido_mp4)
    _exportacion_falsa(conexion, raiz, video, a, "vertical_9_16", contenido_mp4)
    _exportacion_falsa(conexion, raiz, video, b, "original", contenido_mp4)
    _exportacion_falsa(conexion, raiz, video, c, "original", contenido_mp4)
    _exportacion_falsa(conexion, raiz, video, d, "original", None)

    contenido.generar(conexion, a["id"])
    contenido.editar(
        conexion,
        a["id"],
        contenido.EdicionTexto(
            titulo="Título escrito a mano",
            descripcion="Descripción manual.",
            copy_social=None,
            hashtags=["manual", "clips"],
        ),
    )
    conexion.close()
    return {
        "video": video,
        "generacion": generacion,
        "a": a,
        "b": b,
        "c": c,
        "d": d,
        "raiz": raiz,
        "configuracion": configuracion,
        "fuente": contenido_mp4,
    }


def _ruta_exportacion(escenario, candidato: dict, formato: str) -> Path:
    conexion = conectar(escenario["configuracion"].ruta_base_datos)
    try:
        proyecto_id = conexion.execute(
            "SELECT proyecto_id FROM videos WHERE id = ?", (escenario["video"],)
        ).fetchone()[0]
    finally:
        conexion.close()
    relativo = exportaciones.ruta_relativa(
        proyecto_id, escenario["video"], candidato["generacion_id"], candidato["id"], formato
    )
    return escenario["raiz"].resolver(relativo)


def _crear_y_ejecutar(cliente, escenario, ids=None):
    respuesta = cliente.post(f"{API}/videos/{escenario['video']}/paquetes", json={"candidato_ids": ids})
    assert respuesta.status_code == 202, respuesta.text
    paquete = respuesta.json()
    assert _ejecutar_pendientes(escenario["configuracion"]) == 1
    return cliente.get(f"{API}/paquetes/{paquete['id']}").json()


def _descargar(cliente, paquete_id: int) -> zipfile.ZipFile:
    respuesta = cliente.get(f"{API}/paquetes/{paquete_id}/archivo")
    assert respuesta.status_code == 200, respuesta.text
    assert respuesta.headers["content-type"].startswith("application/zip")
    return zipfile.ZipFile(io.BytesIO(respuesta.content))


# --- Selección y vista previa -----------------------------------------------------------------


def test_vista_previa_incluye_solo_aceptados_con_exportacion_completa(cliente, escenario):
    previa = cliente.post(
        f"{API}/videos/{escenario['video']}/paquetes/previa", json={"candidato_ids": None}
    ).json()
    assert previa["listo"] is True
    assert previa["clips"] == 2
    assert previa["archivos_mp4"] == 3
    assert previa["archivos_texto"] == 1
    assert previa["archivos_total"] == 11  # 3 MP4, 1 texto, 3 de plataforma, 2 metadatos, índice y README
    assert previa["formatos"] == ["original", "vertical 9:16"]
    assert previa["subtitulos"] == 0
    motivos = [o["motivo"] for o in previa["omitidos"]]
    assert any("en curso" in m for m in motivos), "La exportación en cola de D debe aparecer como no incluida."
    assert not any("descartad" in m for m in motivos), "Los candidatos descartados no se muestran en el paquete."


def test_seleccion_limita_el_paquete_a_los_candidatos_pedidos(cliente, escenario):
    fila = _crear_y_ejecutar(cliente, escenario, ids=[escenario["b"]["id"]])
    assert fila["estado"] == "completado", fila["error"]
    with _descargar(cliente, fila["id"]) as zf:
        assert sorted(zf.namelist()) == [
            "README.txt",
            "clips/clip_01_original.mp4",
            "indice_general.txt",
            "metadatos/clip_01.json",
        ]
        assert zf.read("clips/clip_01_original.mp4") == escenario["fuente"]


def test_seleccion_de_candidatos_no_aceptados_no_crea_paquete(cliente, escenario):
    respuesta = cliente.post(
        f"{API}/videos/{escenario['video']}/paquetes", json={"candidato_ids": [escenario["d"]["id"]]}
    )
    assert respuesta.status_code == 409
    previa = cliente.post(
        f"{API}/videos/{escenario['video']}/paquetes/previa", json={"candidato_ids": [escenario["d"]["id"]]}
    ).json()
    assert previa["listo"] is False


def test_ids_no_validos_responden_422(cliente, escenario):
    vacio = cliente.post(f"{API}/videos/{escenario['video']}/paquetes", json={"candidato_ids": []})
    negativo = cliente.post(f"{API}/videos/{escenario['video']}/paquetes", json={"candidato_ids": [-1]})
    assert vacio.status_code == 422
    assert negativo.status_code == 422


def test_pedir_otro_paquete_con_uno_en_curso_devuelve_el_existente(cliente, escenario):
    primero = cliente.post(f"{API}/videos/{escenario['video']}/paquetes", json={"candidato_ids": None}).json()
    segundo = cliente.post(f"{API}/videos/{escenario['video']}/paquetes", json={"candidato_ids": None}).json()
    assert segundo["id"] == primero["id"] and segundo["existente"] is True
    assert _ejecutar_pendientes(escenario["configuracion"]) == 1


# --- Estructura del ZIP -----------------------------------------------------------------------


def test_zip_tiene_estructura_nombres_y_mp4_identicos_a_las_exportaciones(cliente, escenario):
    fila = _crear_y_ejecutar(cliente, escenario)
    assert fila["estado"] == "completado", fila["error"]
    assert PATRON_NOMBRE.match(fila["nombre_descarga"]), fila["nombre_descarga"]
    respuesta = cliente.get(f"{API}/paquetes/{fila['id']}/archivo")
    assert fila["nombre_descarga"] in respuesta.headers["content-disposition"]
    descarga_bytes = cliente.get(f"{API}/paquetes/{fila['id']}/archivo").content
    assert hashlib.sha256(descarga_bytes).hexdigest() == fila["archivo_sha256"]
    with _descargar(cliente, fila["id"]) as zf:
        assert zf.testzip() is None
        nombres = zf.namelist()
        assert sorted(nombres) == sorted(
            [
                "clips/clip_01_original.mp4",
                "clips/clip_01_vertical.mp4",
                "clips/clip_02_original.mp4",
                "contenido/clip_01.txt",
                "publicacion/clip_01_instagram_reels.txt",
                "publicacion/clip_01_tiktok.txt",
                "publicacion/clip_01_youtube_shorts.txt",
                "metadatos/clip_01.json",
                "metadatos/clip_02.json",
                "indice_general.txt",
                "README.txt",
            ]
        )
        assert len(set(nombres)) == len(nombres), "No deben existir entradas duplicadas."
        assert not any(n.startswith(("/", "\\")) or ".." in n or ":" in n for n in nombres)
        assert not any(n.startswith("subtitulos/") for n in nombres), "No se crean SRT sin fuente."
        assert zf.read("clips/clip_01_original.mp4") == escenario["fuente"]
        indice = zf.read("indice_general.txt").decode("utf-8")
    assert "Clips incluidos: 2" in indice
    assert "Subtítulos: no hay subtítulos" in indice
    assert str(escenario["configuracion"].data_dir) not in indice, "El índice no debe incluir rutas del equipo."


def test_texto_conserva_la_edicion_manual_vigente(cliente, escenario):
    fila = _crear_y_ejecutar(cliente, escenario)
    with _descargar(cliente, fila["id"]) as zf:
        texto = zf.read("contenido/clip_01.txt").decode("utf-8")
    assert "Título: Título escrito a mano" in texto
    assert "Descripción manual." in texto
    assert "Origen del texto: escrito o editado a mano" in texto
    assert "Versión del contenido: 2" in texto
    assert "Hashtags: #manual #clips" in texto
    assert "Título generado" not in texto


def test_clip_sin_texto_no_genera_archivo_de_texto(cliente, escenario):
    fila = _crear_y_ejecutar(cliente, escenario)
    with _descargar(cliente, fila["id"]) as zf:
        assert "contenido/clip_02.txt" not in zf.namelist()
        indice = zf.read("indice_general.txt").decode("utf-8")
    assert "Texto: no disponible" in indice


def test_mp4_del_zip_es_reproducible_y_conserva_el_formato(cliente, escenario, tmp_path):
    fila = _crear_y_ejecutar(cliente, escenario)
    with _descargar(cliente, fila["id"]) as zf:
        extraido = tmp_path / "clip_01_original.mp4"
        extraido.write_bytes(zf.read("clips/clip_01_original.mp4"))
    meta = leer_metadatos(extraido, None, "windows", extraido.stat().st_size)
    assert meta.codec_video == "h264"
    assert abs(meta.duracion_segundos - 5.0) < 0.5
    assert hashlib.sha256(extraido.read_bytes()).hexdigest() == hashlib.sha256(escenario["fuente"]).hexdigest()


# --- Errores y limpieza -----------------------------------------------------------------------


def test_archivo_faltante_se_omite_y_el_resto_del_paquete_se_crea(cliente, escenario):
    _ruta_exportacion(escenario, escenario["b"], "original").unlink()
    previa = cliente.post(
        f"{API}/videos/{escenario['video']}/paquetes/previa", json={"candidato_ids": None}
    ).json()
    assert previa["clips"] == 1
    assert any("no está disponible" in o["motivo"] for o in previa["omitidos"])
    fila = _crear_y_ejecutar(cliente, escenario)
    assert fila["estado"] == "completado", fila["error"]
    with _descargar(cliente, fila["id"]) as zf:
        assert not any(n.startswith("clips/clip_02") for n in zf.namelist())


def test_exportacion_alterada_detiene_el_paquete_sin_dejar_restos(cliente, escenario):
    ruta = _ruta_exportacion(escenario, escenario["a"], "vertical_9_16")
    ruta.write_bytes(b"\x00" * len(escenario["fuente"]))  # mismo tamaño, contenido distinto
    fila = _crear_y_ejecutar(cliente, escenario)
    assert fila["estado"] == "fallido"
    assert "no coincide con la huella" in fila["error"]
    carpeta = escenario["configuracion"].data_dir / "paquetes" / str(escenario["video"])
    assert not carpeta.exists() or list(carpeta.iterdir()) == []


def test_eliminar_video_borra_el_zip_generado(cliente, escenario):
    fila = _crear_y_ejecutar(cliente, escenario)
    ruta = escenario["configuracion"].data_dir / "paquetes" / str(escenario["video"]) / f"{fila['id']}.zip"
    assert ruta.is_file()
    # La exportación de D sigue en cola y bloquea la eliminación. Se cierra para probar solo el paquete.
    conexion = conectar(escenario["configuracion"].ruta_base_datos)
    with transaccion_inmediata(conexion):
        conexion.execute("UPDATE exportaciones SET estado = 'cancelado' WHERE estado = 'en_cola'")
    conexion.close()
    assert cliente.delete(f"{API}/videos/{escenario['video']}").status_code == 204
    assert not ruta.exists()


def test_paquete_en_curso_bloquea_la_eliminacion_del_video(cliente, escenario):
    cliente.post(f"{API}/videos/{escenario['video']}/paquetes", json={"candidato_ids": None})
    respuesta = cliente.delete(f"{API}/videos/{escenario['video']}")
    assert respuesta.status_code == 409
    _ejecutar_pendientes(escenario["configuracion"])


def test_paquete_desconocido_responde_404(cliente):
    assert cliente.get(f"{API}/paquetes/999999").status_code == 404
    assert cliente.get(f"{API}/paquetes/999999/archivo").status_code == 404


def test_clip_con_transcripcion_completa_incluye_su_srt_con_tiempos_del_clip(cliente, escenario):
    conexion = conectar(escenario["configuracion"].ruta_base_datos)
    try:
        # Transcripción que cubre todo el video. Solo el clip A (60 s a 90 s) tiene palabras en su intervalo.
        ayudas_transcripcion.insertar(
            conexion,
            escenario["video"],
            0,
            600_000,
            palabras=((61_000, 61_500, "hola"), (61_600, 62_000, "¿qué?")),
        )
    finally:
        conexion.close()

    respuesta = cliente.post(f"{API}/videos/{escenario['video']}/paquetes", json={"candidato_ids": None})
    assert respuesta.status_code == 202, respuesta.text
    assert _ejecutar_pendientes(escenario["configuracion"]) == 1
    zf = _descargar(cliente, respuesta.json()["id"])

    nombres = zf.namelist()
    assert "subtitulos/clip_01.srt" in nombres, "El clip A es el primero: empieza en 60 s."
    assert "subtitulos/clip_02.srt" not in nombres, "El clip B no tiene palabras en su intervalo."
    assert zf.read("subtitulos/clip_01.srt").decode("utf-8") == (
        "1\n00:00:01,000 --> 00:00:02,000\nhola ¿qué?\n"
    )
    indice = zf.read(NOMBRE_INDICE).decode("utf-8")
    assert "Subtítulos: 1 de 2 clips." in indice
