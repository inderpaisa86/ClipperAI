"""Transcripción local de un intervalo de video (D-084, D-085): solicitud, consulta, segmentos y SRT.

La solicitud falla antes de crear nada si el modelo configurado no está descargado. El trabajo corre en la cola y el
frontend consulta su estado. El video original solo se lee.
"""

import json
import logging
import sqlite3
from pathlib import Path
from typing import Any

from app.core.configuracion import Configuracion
from app.core.errores import Conflicto, NoDisponible, NoEncontrado, SolicitudInvalida
from app.core.rutas import RaizDatos
from app.jobs import service as trabajos
from app.modules.transcripcion import repository, srt
from app.modules.transcripcion.modelos import modelo_disponible
from app.modules.videos import service as videos

log = logging.getLogger("clipperai.transcripcion")

TIPO_TRABAJO = "transcribir_video"
TIPO_SEGMENTO = "transcripcion"
DIRECTORIO_RAIZ = "transcripciones"


def ruta_relativa_srt(video_id: int, transcripcion_id: int) -> str:
    return f"{DIRECTORIO_RAIZ}/{video_id}/{transcripcion_id}.srt"


def estado_modelo(configuracion: Configuracion) -> dict[str, Any]:
    """Si el modelo configurado está listo. No expone rutas del equipo."""
    nombre = configuracion.modelo_whisper
    disponible = modelo_disponible(configuracion.ruta_modelos_whisper, nombre)
    return {
        "modelo": nombre,
        "disponible": disponible,
        "mensaje": None
        if disponible
        else (
            f"El modelo {nombre} no está descargado. Ejecute "
            f"`python -m app.modules.transcripcion.modelos {nombre}` desde backend."
        ),
    }


def _respuesta(fila: sqlite3.Row, existente: bool | None = None) -> dict[str, Any]:
    completado = fila["estado"] == "completado"
    datos: dict[str, Any] = {
        "id": fila["id"],
        "video_id": fila["video_id"],
        "trabajo_id": fila["trabajo_id"],
        "inicio_ms": fila["inicio_ms"],
        "fin_ms": fila["fin_ms"],
        "modelo": fila["modelo"],
        "idioma": fila["idioma"],
        "probabilidad_idioma": fila["probabilidad_idioma"],
        "estado": fila["estado"],
        "progreso": fila["progreso"],
        "segmentos": fila["segmentos"],
        "srt_disponible": completado,
        "srt_bytes": fila["srt_bytes"] if completado else None,
        "srt_sha256": fila["srt_sha256"] if completado else None,
        "resumen": json.loads(fila["resumen_json"]),
        "error": fila["error"],
        "creado": fila["creado"],
        "actualizado": fila["actualizado"],
    }
    if existente is not None:
        datos["existente"] = existente
    return datos


def solicitar(
    conexion: sqlite3.Connection,
    configuracion: Configuracion,
    video_id: int,
    inicio_ms: int | None,
    fin_ms: int | None,
) -> dict[str, Any]:
    """Encola la transcripción de un intervalo. Sin intervalo, transcribe el video completo."""
    video = videos.obtener(conexion, video_id)
    duracion_ms = int(video.duracion_segundos * 1000) if video.duracion_segundos else None
    inicio = 0 if inicio_ms is None else inicio_ms
    fin = duracion_ms if fin_ms is None else fin_ms
    if fin is None:
        raise SolicitudInvalida("No se conoce la duración del video. Indique el fin del intervalo.")
    if inicio < 0 or fin <= inicio:
        raise SolicitudInvalida("El intervalo no es válido: el inicio debe ser menor que el fin.")
    if duracion_ms is not None and fin > duracion_ms:
        raise SolicitudInvalida("El intervalo supera la duración del video.")

    nombre = configuracion.modelo_whisper
    if not modelo_disponible(configuracion.ruta_modelos_whisper, nombre):
        raise NoDisponible(estado_modelo(configuracion)["mensaje"])

    activa = repository.activa_de_video(conexion, video_id)
    if activa is not None:
        return _respuesta(activa, existente=True)

    ahora = trabajos.ahora_iso()
    datos = {
        "video_id": video_id,
        "inicio_ms": inicio,
        "fin_ms": fin,
        "modelo": nombre,
        "estado": "en_cola",
        "resumen_json": "{}",
        "creado": ahora,
        "actualizado": ahora,
    }
    try:
        trabajo_id = trabajos.crear(
            conexion,
            TIPO_TRABAJO,
            {"video_id": video_id},
            [(TIPO_SEGMENTO, 0, 0, fin - inicio)],
            al_insertar=lambda c, tid: repository.insertar(c, {**datos, "trabajo_id": tid}),
        )
    except sqlite3.IntegrityError:
        activa = repository.activa_de_video(conexion, video_id)
        if activa is None:
            raise
        return _respuesta(activa, existente=True)
    return _respuesta(repository.obtener_por_trabajo(conexion, trabajo_id), existente=False)


def obtener(conexion: sqlite3.Connection, transcripcion_id: int) -> dict[str, Any]:
    fila = repository.obtener(conexion, transcripcion_id)
    if fila is None:
        raise NoEncontrado("La transcripción no existe.")
    return _respuesta(fila)


def listar_de_video(conexion: sqlite3.Connection, video_id: int) -> list[dict[str, Any]]:
    if not videos.existe(conexion, video_id):
        raise NoEncontrado("El video no existe.")
    return [_respuesta(fila) for fila in repository.listar_de_video(conexion, video_id)]


def segmentos(
    conexion: sqlite3.Connection, transcripcion_id: int, inicio_ms: int | None, fin_ms: int | None
) -> list[dict[str, Any]]:
    """Segmentos completos, o los que se solapan con un intervalo. Sirve para recuperar el texto de un candidato."""
    fila = repository.obtener(conexion, transcripcion_id)
    if fila is None:
        raise NoEncontrado("La transcripción no existe.")
    if inicio_ms is None and fin_ms is None:
        filas = repository.todos_los_segmentos(conexion, transcripcion_id)
    else:
        inicio = 0 if inicio_ms is None else inicio_ms
        fin = int(fila["fin_ms"]) if fin_ms is None else fin_ms
        if fin <= inicio:
            raise SolicitudInvalida("El intervalo no es válido.")
        filas = repository.segmentos_en_intervalo(conexion, transcripcion_id, inicio, fin)
    return [
        {"indice": f["indice"], "inicio_ms": f["inicio_ms"], "fin_ms": f["fin_ms"], "texto": f["texto"]}
        for f in filas
    ]


def archivo_srt(conexion: sqlite3.Connection, raiz: RaizDatos, transcripcion_id: int) -> tuple[Path, str]:
    fila = repository.obtener(conexion, transcripcion_id)
    if fila is None:
        raise NoEncontrado("La transcripción no existe.")
    if fila["estado"] != "completado" or fila["srt_relativo"] is None:
        raise Conflicto("La transcripción todavía no tiene subtítulos.")
    ruta = raiz.resolver(fila["srt_relativo"])
    if not ruta.is_file() or ruta.stat().st_size != fila["srt_bytes"]:
        raise NoEncontrado("El archivo de subtítulos ya no está en disco.")
    return ruta, f"video{fila['video_id']}-transcripcion{fila['id']}.srt"


def preparar_eliminacion(conexion: sqlite3.Connection, video_id: int) -> list[str]:
    if repository.activa_de_video(conexion, video_id) is not None:
        raise Conflicto("Hay una transcripción en curso para este video. Espere a que termine.")
    return repository.archivos_de_video(conexion, video_id)


def borrar_archivos(raiz: RaizDatos, relativos: list[str]) -> None:
    for relativo in relativos:
        try:
            raiz.resolver(relativo).unlink(missing_ok=True)
        except OSError:
            log.warning("No se pudo borrar un SRT de un video eliminado: %s", relativo)


COBERTURA_COMPLETA = "completa"
COBERTURA_PARCIAL = "parcial"


def _elegir(completadas: list[sqlite3.Row], inicio_ms: int, fin_ms: int) -> dict[str, Any] | None:
    """Regla de elección: la más reciente que cubre el intervalo; si ninguna, una parcial; si no hay solapes, None."""
    solapadas = [
        fila for fila in completadas if fila["fin_ms"] > inicio_ms and fila["inicio_ms"] < fin_ms
    ]
    for fila in solapadas:
        if fila["inicio_ms"] <= inicio_ms and fila["fin_ms"] >= fin_ms:
            return {"transcripcion_id": fila["id"], "cobertura": COBERTURA_COMPLETA}
    if solapadas:
        return {"transcripcion_id": solapadas[0]["id"], "cobertura": COBERTURA_PARCIAL}
    return None


def de_intervalo(conexion: sqlite3.Connection, video_id: int, inicio_ms: int, fin_ms: int) -> dict[str, Any] | None:
    """Transcripción terminada del video que se solapa con el intervalo. Nunca combina transcripciones."""
    return _elegir(repository.completadas_de_video(conexion, video_id), inicio_ms, fin_ms)


def estado_de_intervalos(
    conexion: sqlite3.Connection, video_id: int, intervalos: list[tuple[int, int]]
) -> list[dict[str, Any]]:
    """Estado de transcripción de cada intervalo, con una sola carga por transcripción y no por intervalo.

    Por intervalo: `disponible`, `cobertura`, `palabras_texto` (palabras de los segmentos que pertenecen al intervalo)
    y `subtitulos` (cobertura completa y palabras con tiempo en el intervalo). Calcula lo mismo que
    `textos_del_intervalo` y `subtitulos_del_intervalo`.
    """
    completadas = repository.completadas_de_video(conexion, video_id)
    referencias = [_elegir(completadas, inicio, fin) for inicio, fin in intervalos]
    cargadas: dict[int, tuple[list[sqlite3.Row], list[sqlite3.Row]]] = {}
    for referencia in referencias:
        if referencia is not None and referencia["transcripcion_id"] not in cargadas:
            tid = referencia["transcripcion_id"]
            cargadas[tid] = (repository.todos_los_segmentos(conexion, tid), repository.todas_las_palabras(conexion, tid))

    salida: list[dict[str, Any]] = []
    for (inicio, fin), referencia in zip(intervalos, referencias):
        if referencia is None:
            salida.append({"disponible": False, "cobertura": None, "palabras_texto": 0, "subtitulos": False})
            continue
        segmentos, palabras = cargadas[referencia["transcripcion_id"]]
        textos = srt.recortar_al_intervalo(
            [(fila["inicio_ms"], fila["fin_ms"], fila["texto"]) for fila in segmentos], inicio, fin
        )
        completa = referencia["cobertura"] == COBERTURA_COMPLETA
        elementos_srt = palabras if palabras else segmentos
        con_palabras = srt.recortar_al_intervalo(
            [(fila["inicio_ms"], fila["fin_ms"], fila["texto"]) for fila in elementos_srt], inicio, fin
        )
        salida.append(
            {
                "disponible": True,
                "cobertura": referencia["cobertura"],
                "palabras_texto": sum(len(texto.split()) for _, _, texto in textos),
                "subtitulos": completa and bool(con_palabras),
            }
        )
    return salida


def textos_del_intervalo(
    conexion: sqlite3.Connection, transcripcion_id: int, inicio_ms: int, fin_ms: int
) -> list[str]:
    """Texto de los segmentos que pertenecen al intervalo (regla del punto medio), en orden temporal."""
    filas = repository.segmentos_en_intervalo(conexion, transcripcion_id, inicio_ms, fin_ms)
    elementos = [(fila["inicio_ms"], fila["fin_ms"], fila["texto"]) for fila in filas]
    return [texto for _, _, texto in srt.recortar_al_intervalo(elementos, inicio_ms, fin_ms)]


def textos_con_confianza(
    conexion: sqlite3.Connection, transcripcion_id: int, inicio_ms: int, fin_ms: int
) -> list[dict[str, Any]]:
    """Segmentos del intervalo (misma regla del punto medio que `textos_del_intervalo`) con su confianza (D-094).

    Cada elemento tiene `texto`, `avg_logprob`, `no_speech_prob` y `prob_palabras` (media de las palabras del
    segmento). Los valores son None en las transcripciones guardadas antes de D-094.
    """
    filas = repository.segmentos_con_confianza(conexion, transcripcion_id, inicio_ms, fin_ms)
    # El texto de cada elemento es su posición, para reutilizar `recortar_al_intervalo` y conservar una sola regla.
    elegidos = srt.recortar_al_intervalo(
        [(fila["inicio_ms"], fila["fin_ms"], str(posicion)) for posicion, fila in enumerate(filas)], inicio_ms, fin_ms
    )
    salida: list[dict[str, Any]] = []
    for _, _, posicion in elegidos:
        fila = filas[int(posicion)]
        salida.append(
            {
                "texto": fila["texto"],
                "avg_logprob": fila["avg_logprob"],
                "no_speech_prob": fila["no_speech_prob"],
                "prob_palabras": fila["prob_palabras"],
            }
        )
    return salida


def subtitulos_del_intervalo(
    conexion: sqlite3.Connection, video_id: int, inicio_ms: int, fin_ms: int
) -> str | None:
    """SRT del clip con tiempos relativos al inicio del clip, o None si no hay subtítulos fiables.

    Solo se generan con cobertura completa. Con cobertura parcial, el SRT quedaría incompleto y se omite.
    """
    referencia = de_intervalo(conexion, video_id, inicio_ms, fin_ms)
    if referencia is None or referencia["cobertura"] != COBERTURA_COMPLETA:
        return None
    transcripcion_id = referencia["transcripcion_id"]
    palabras = repository.palabras_en_intervalo(conexion, transcripcion_id, inicio_ms, fin_ms)
    if palabras:
        elementos = srt.recortar_al_intervalo(
            [(fila["inicio_ms"], fila["fin_ms"], fila["texto"]) for fila in palabras], inicio_ms, fin_ms
        )
        bloques, _ = srt.construir_desde_palabras(elementos)
    else:
        filas = repository.segmentos_en_intervalo(conexion, transcripcion_id, inicio_ms, fin_ms)
        elementos = srt.recortar_al_intervalo(
            [(fila["inicio_ms"], fila["fin_ms"], fila["texto"]) for fila in filas], inicio_ms, fin_ms
        )
        bloques, _ = srt.construir(elementos)
    if not bloques:
        return None
    return srt.formatear(bloques)
