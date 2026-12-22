"""Contexto visual de un video (D-103): solicitud del análisis, consulta y relación con los candidatos.

El análisis corre como trabajo en la cola, así que la interfaz no se bloquea. Los resultados se guardan en
`contextos_visuales` y se leen de ahí: abrir la biblioteca o el editor nunca vuelve a abrir el video. Si el clasificador
cambia de versión, se reclasifican las medidas guardadas al leerlas (es una cuenta en memoria, sin FFmpeg).
Nada de este módulo escribe en candidatos, ajustes, generaciones ni señales: el scoring no cambia.
"""

import json
import sqlite3
from typing import Any

from app.core.errores import Conflicto, SolicitudInvalida
from app.jobs import service as trabajos
from app.modules.ajustes import service as ajustes
from app.modules.candidates import service as candidatos
from app.modules.contexto_visual import repository
from app.modules.contexto_visual.clasificador import Intervalo, clasificar
from app.modules.contexto_visual.muestreo import Muestras
from app.modules.contexto_visual.parametros import PARAMETROS, UMBRALES, VERSION_CLASIFICADOR, VERSION_MUESTREO
from app.modules.contexto_visual.relacion import analizar_candidato
from app.modules.videos import service as videos
from app.perfiles.modelo import canonico

TIPO_TRABAJO = "analizar_contexto_visual"
TIPO_SEGMENTO = "contexto_visual"
MARGEN_ZONA_PROTEGIDA_MS = 1_000

# Intervalos ya reclasificados por (id de análisis, versión). Evita reclasificar en cada petición.
_cache: dict[tuple[int, str], tuple[list[Intervalo], dict[str, Any]]] = {}


def _intervalos_y_resumen(conexion: sqlite3.Connection, fila: sqlite3.Row) -> tuple[list[Intervalo], dict[str, Any]]:
    clave = (int(fila["id"]), VERSION_CLASIFICADOR)
    if clave in _cache:
        return _cache[clave]
    if fila["version_clasificador"] == VERSION_CLASIFICADOR:
        intervalos = [Intervalo.desde_dict(d) for d in json.loads(fila["intervalos_json"])]
        resumen = json.loads(fila["resumen_json"])
    else:
        resultado = clasificar(Muestras.desde_dict(json.loads(repository.muestras_json(conexion, fila["id"]))), UMBRALES)
        intervalos, resumen = list(resultado.intervalos), {**json.loads(fila["resumen_json"]), **resultado.resumen()}
    _cache[clave] = (intervalos, resumen)
    return intervalos, resumen


def _estado(fila: sqlite3.Row | None, existente: bool | None = None) -> dict[str, Any]:
    if fila is None:
        return {"estado": "no_analizado", "id": None, "progreso": 0, "error": None}
    datos = {
        "id": fila["id"],
        "video_id": fila["video_id"],
        "trabajo_id": fila["trabajo_id"],
        "estado": fila["estado"],
        "progreso": fila["progreso"],
        "error": fila["error"],
        "version_muestreo": fila["version_muestreo"],
        "creado": fila["creado"],
        "actualizado": fila["actualizado"],
    }
    if existente is not None:
        datos["existente"] = existente
    return datos


def solicitar(conexion: sqlite3.Connection, video_id: int) -> dict[str, Any]:
    """Encola el análisis del video completo. Si ya hay uno en cola o en curso, lo devuelve sin crear otro."""
    video = videos.obtener(conexion, video_id)
    if not video.duracion_segundos or not video.ancho or not video.alto:
        raise SolicitudInvalida("No se conocen la duración o las dimensiones del video.")
    activo = repository.activo_de_video(conexion, video_id)
    if activo is not None:
        return _estado(activo, existente=True)
    duracion_ms = int(video.duracion_segundos * 1000)
    ahora = trabajos.ahora_iso()
    datos = {
        "video_id": video_id,
        "version_muestreo": VERSION_MUESTREO,
        "parametros_json": canonico({"muestreo": PARAMETROS.a_dict(), "umbrales": UMBRALES.a_dict()}),
        "estado": "en_cola",
        "creado": ahora,
        "actualizado": ahora,
    }
    try:
        trabajo_id = trabajos.crear(
            conexion,
            TIPO_TRABAJO,
            {"video_id": video_id},
            [(TIPO_SEGMENTO, 0, 0, duracion_ms)],
            al_insertar=lambda c, tid: repository.insertar(c, {**datos, "trabajo_id": tid}),
        )
    except sqlite3.IntegrityError:
        activo = repository.activo_de_video(conexion, video_id)
        if activo is None:
            raise
        return _estado(activo, existente=True)
    return _estado(repository.obtener_por_trabajo(conexion, trabajo_id), existente=False)


def de_video(conexion: sqlite3.Connection, video_id: int, inicio_ms: int | None = None, fin_ms: int | None = None) -> dict[str, Any]:
    """Estado del análisis del video y, si hay uno completado, sus intervalos (opcionalmente solo un rango)."""
    videos.obtener(conexion, video_id)
    ultimo = repository.ultimo_de_video(conexion, video_id)
    completado = repository.completado_de_video(conexion, video_id)
    respuesta: dict[str, Any] = {"video_id": video_id, "ultimo": _estado(ultimo), "disponible": completado is not None}
    if completado is None:
        return respuesta
    intervalos, resumen = _intervalos_y_resumen(conexion, completado)
    if inicio_ms is not None or fin_ms is not None:
        a = inicio_ms if inicio_ms is not None else 0
        b = fin_ms if fin_ms is not None else 10**12
        intervalos = [i for i in intervalos if i.fin_ms > a and i.inicio_ms < b]
    respuesta.update({
        "analisis": {**_estado(completado), "version_clasificador": VERSION_CLASIFICADOR},
        "resumen": resumen,
        "intervalos": [i.a_dict() for i in intervalos],
    })
    return respuesta


def _protegido(datos: dict[str, Any]) -> tuple[int, int]:
    """Misma zona protegida que las sugerencias de D-096: los segundos clave del evento con un segundo de margen."""
    segundos = [int(s) * 1000 for s in (datos["segundos_evento"] or [])]
    if segundos:
        return min(segundos) - MARGEN_ZONA_PROTEGIDA_MS, max(segundos) + 1000 + MARGEN_ZONA_PROTEGIDA_MS
    return datos["nucleo_inicio_ms"], datos["nucleo_fin_ms"]


def resumen_de_clips(
    conexion: sqlite3.Connection, video_id: int, clips: list[dict[str, Any]]
) -> dict[int, dict[str, Any]] | None:
    """Relación de varios candidatos de un video con una sola lectura del análisis. None si no hay análisis.

    Cada clip necesita `id`, `limites`, `segundos_evento`, `nucleo_inicio_ms` y `nucleo_fin_ms`.
    """
    completado = repository.completado_de_video(conexion, video_id)
    if completado is None:
        return None
    intervalos, resumen = _intervalos_y_resumen(conexion, completado)
    salida = {}
    for c in clips:
        limites = c["limites"]
        salida[c["id"]] = analizar_candidato(
            intervalos,
            limites["inicio_ms"],
            limites["fin_ms"],
            _protegido(c),
            (c["nucleo_inicio_ms"], c["nucleo_fin_ms"]),
            ajustes.DURACION_MINIMA_MS,
            bool(resumen.get("tiene_hud")),
        )
    return salida


def de_candidato(conexion: sqlite3.Connection, candidato_id: int) -> dict[str, Any]:
    """Contexto del clip con sus límites vigentes. Si el video no está analizado, lo dice y no calcula nada."""
    datos = candidatos.detalle_candidato(conexion, candidato_id)
    limites = ajustes.limites_vigentes(conexion, candidato_id)
    video_id = datos["video_id"]
    ultimo = repository.ultimo_de_video(conexion, video_id)
    relacion = resumen_de_clips(conexion, video_id, [{**datos, "limites": limites}])
    respuesta: dict[str, Any] = {
        "candidato_id": candidato_id,
        "video_id": video_id,
        "ultimo": _estado(ultimo),
        "disponible": relacion is not None,
    }
    if relacion is not None:
        respuesta.update(relacion[candidato_id])
    return respuesta


def preparar_eliminacion(conexion: sqlite3.Connection, video_id: int) -> None:
    """Paso de eliminación de un video. Las filas se borran en cascada; solo se impide borrar con un análisis en curso."""
    if repository.activo_de_video(conexion, video_id) is not None:
        raise Conflicto("Hay un análisis de contexto visual en curso para este video. Espere a que termine.")
