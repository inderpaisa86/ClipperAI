"""Tarea `transcribir_video` (D-084, D-085). Corre en el proceso hijo del trabajo (`app.jobs.ejecutar`).

Secuencia: marca el segmento, decodifica el audio del intervalo con FFmpeg, transcribe con faster-whisper, escribe el
SRT en un temporal y lo renombra, y confirma los segmentos y el estado en una sola transacción. Si algo falla o se
cancela, el temporal se borra y el gancho `al_terminar` marca la transcripción. El video original solo se lee.
"""

import hashlib
import os
from typing import TYPE_CHECKING, Any

from app.core.configuracion import cargar_configuracion
from app.core.plataforma import detectar_plataforma
from app.core.rutas import RaizDatos
from app.db.conexion import transaccion_inmediata
from app.jobs import service as trabajos
from app.modules.transcripcion import audio, repository, service, srt
from app.modules.transcripcion.adaptador import AdaptadorFasterWhisper
from app.modules.transcripcion.modelos import modelo_disponible, ruta_modelo
from app.modules.videos import service as videos
from app.perfiles.modelo import canonico

if TYPE_CHECKING:
    from app.jobs.contexto import ContextoTrabajo

VERSION_TRANSCRIPTOR = "1.0.0"
MOTOR = "faster-whisper 1.2.1"


class ErrorTranscripcion(RuntimeError):
    """La transcripción no puede completarse. El mensaje se muestra al usuario."""


def transcribir(payload: dict[str, Any], ctx: "ContextoTrabajo") -> None:
    conexion = ctx.conexion
    fila = repository.obtener_por_trabajo(conexion, ctx.trabajo_id)
    if fila is None:
        raise ErrorTranscripcion("La transcripción ya no existe.")
    transcripcion_id = int(fila["id"])
    video_id = int(fila["video_id"])
    inicio_ms = int(fila["inicio_ms"])
    fin_ms = int(fila["fin_ms"])
    if not trabajos.marcar_segmento_procesando(conexion, ctx.trabajo_id, ctx.token, service.TIPO_SEGMENTO, 0):
        return
    with transaccion_inmediata(conexion):
        repository.fijar_estado(conexion, transcripcion_id, "procesando", trabajos.ahora_iso(), progreso=0)
    ctx.verificar_cancelacion()

    configuracion = cargar_configuracion()
    nombre = str(fila["modelo"])
    directorio = configuracion.ruta_modelos_whisper
    if not modelo_disponible(directorio, nombre):
        raise ErrorTranscripcion(f"El modelo {nombre} no está descargado. No se puede transcribir.")
    origen = videos.ruta_para_analisis(conexion, video_id)
    try:
        pcm = audio.leer_audio(configuracion, detectar_plataforma().sistema, origen, inicio_ms, fin_ms - inicio_ms, ctx.cancelado)
    except audio.ErrorAudio as error:
        raise ErrorTranscripcion(str(error)) from error
    ctx.progreso(5)
    ctx.verificar_cancelacion()

    adaptador = AdaptadorFasterWhisper(ruta_modelo(directorio, nombre), configuracion.hilos_transcripcion)
    resultado = adaptador.transcribir(
        pcm,
        progreso=lambda porcentaje: ctx.progreso(max(5, porcentaje)),
        cancelado=ctx.verificar_cancelacion,
    )
    del pcm

    # Los tiempos del motor son relativos al inicio del audio. Se pasan a tiempos del video y se limitan al intervalo.
    def a_video(milisegundos: int) -> int:
        return min(fin_ms, inicio_ms + milisegundos)

    filas = [
        (indice, a_video(s.inicio_ms), a_video(s.fin_ms), s.texto, s.avg_logprob, s.no_speech_prob)
        for indice, s in enumerate(resultado.segmentos)
    ]
    palabras = [
        (indice, a_video(p.inicio_ms), a_video(p.fin_ms), p.texto, p.probabilidad)
        for indice, p in enumerate(p for s in resultado.segmentos for p in s.palabras)
    ]
    if not filas:
        raise ErrorTranscripcion("No se detectó voz en el intervalo. No se generó archivo de subtítulos.")
    if palabras:
        # Con tiempos por palabra, el SRT sale de ellas: cada bloque tiene tiempos reales.
        bloques, estadisticas = srt.construir_desde_palabras([(a, b, t) for _, a, b, t, _p in palabras])
        camino_srt = "palabras"
    else:
        bloques, estadisticas = srt.construir([(a, b, t) for _, a, b, t, _l, _n in filas])
        camino_srt = "segmentos"
    if not bloques:
        raise ErrorTranscripcion("No se detectó texto utilizable en el intervalo. No se generó archivo de subtítulos.")
    texto_srt = srt.formatear(bloques)

    relativo = service.ruta_relativa_srt(video_id, transcripcion_id)
    raiz = RaizDatos(ctx.ruta_db.parent)
    destino = raiz.resolver(relativo)
    destino.parent.mkdir(parents=True, exist_ok=True)
    temporal = destino.with_name(destino.name + ".tmp")
    try:
        datos_srt = texto_srt.encode("utf-8")
        temporal.write_bytes(datos_srt)
        sha256 = hashlib.sha256(datos_srt).hexdigest()
        tamano = len(datos_srt)
    except BaseException:
        temporal.unlink(missing_ok=True)
        raise
    ctx.verificar_cancelacion()
    os.replace(temporal, destino)

    datos = {
        "idioma": resultado.idioma,
        "probabilidad_idioma": resultado.probabilidad_idioma,
        "segmentos": len(filas),
        "srt_relativo": relativo,
        "srt_sha256": sha256,
        "srt_bytes": tamano,
        "resumen_json": canonico(
            {
                "motor": MOTOR,
                "modelo": nombre,
                "hilos": configuracion.hilos_transcripcion,
                "duracion_ms": fin_ms - inicio_ms,
                "bloques_srt": estadisticas.bloques,
                "segmentos_divididos": estadisticas.divididos,
                "solapes_corregidos": estadisticas.solapes_corregidos,
                "vacios_descartados": estadisticas.vacios_descartados,
                "camino_srt": camino_srt,
                "palabras": len(palabras),
            }
        ),
    }
    try:
        trabajos.confirmar_segmento(
            conexion,
            ctx.trabajo_id,
            ctx.token,
            service.TIPO_SEGMENTO,
            0,
            None,
            None,
            VERSION_TRANSCRIPTOR,
            persistir=lambda c: _persistir(c, transcripcion_id, filas, palabras, datos),
        )
    except BaseException:
        # La base no confirmó la transcripción: el SRT se retira para no dejar un archivo sin fila.
        destino.unlink(missing_ok=True)
        raise
    ctx.progreso(100)


def _persistir(
    conexion,
    transcripcion_id: int,
    filas: list[tuple],
    palabras: list[tuple],
    datos: dict[str, Any],
) -> None:
    repository.insertar_segmentos(conexion, transcripcion_id, filas)
    repository.insertar_palabras(conexion, transcripcion_id, palabras)
    repository.completar(conexion, transcripcion_id, datos, trabajos.ahora_iso())


def al_terminar(conexion, trabajo_id: int, estado: str, error: str | None) -> None:
    """Gancho de `jobs`: marca la transcripción de un trabajo que terminó sin éxito."""
    ahora = trabajos.ahora_iso()
    if estado == "cancelado":
        repository.cerrar_por_trabajo(conexion, trabajo_id, "cancelado", None, ahora)
    else:
        repository.cerrar_por_trabajo(conexion, trabajo_id, "fallido", error or "La transcripción falló sin detalle.", ahora)
