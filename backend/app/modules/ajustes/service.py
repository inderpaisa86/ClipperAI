"""Ajustes de los límites de un clip (D-095 a D-097).

Cada ajuste es una fila nueva de `ajustes_clip` (migración 0014). Los límites originales siguen en `candidatos` y
no se tocan. El ajuste vigente es el de mayor número. Restaurar añade una fila con los límites originales. El video
original nunca se modifica: los límites solo dicen qué intervalo se exporta.
"""

import sqlite3
from typing import Any

from app.core.errores import Conflicto, SolicitudInvalida
from app.db.conexion import transaccion_inmediata
from app.jobs import service as trabajos
from app.modules.ajustes import repository
from app.modules.candidates import service as candidatos
from app.modules.videos import service as videos

DURACION_MINIMA_MS = 1_000
DURACION_MAXIMA_MS = 600_000
TOLERANCIA_FIN_VIDEO_MS = 1_000
ORIGENES_MANUALES = ("manual", "sugerencia")
LONGITUD_MAXIMA_DETALLE = 200


def _ajuste_a_dict(fila: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": fila["id"],
        "numero": fila["numero"],
        "origen": fila["origen"],
        "inicio_ms": fila["inicio_ms"],
        "fin_ms": fila["fin_ms"],
        "duracion_ms": fila["fin_ms"] - fila["inicio_ms"],
        "detalle": fila["detalle"],
        "creado": fila["creado"],
    }


def _limites(original_inicio: int, original_fin: int, fila: sqlite3.Row | None) -> dict[str, Any]:
    inicio = int(fila["inicio_ms"]) if fila is not None else original_inicio
    fin = int(fila["fin_ms"]) if fila is not None else original_fin
    return {
        "inicio_ms": inicio,
        "fin_ms": fin,
        "duracion_ms": fin - inicio,
        "editado": (inicio, fin) != (original_inicio, original_fin),
        "numero": int(fila["numero"]) if fila is not None else 0,
        "original": {
            "inicio_ms": original_inicio,
            "fin_ms": original_fin,
            "duracion_ms": original_fin - original_inicio,
        },
    }


def limites_vigentes(conexion: sqlite3.Connection, candidato_id: int) -> dict[str, Any]:
    """Límites que usan la exportación, los subtítulos y el contenido: el ajuste vigente o, sin él, los originales."""
    datos = candidatos.detalle_candidato(conexion, candidato_id)
    return _limites(datos["inicio_ms"], datos["fin_ms"], repository.vigente(conexion, candidato_id))


def anotar(conexion: sqlite3.Connection, lista: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Añade `limites` a cada candidato de una lista, con una sola consulta de ajustes."""
    vigentes = repository.vigentes_de(conexion, [c["id"] for c in lista])
    for candidato in lista:
        candidato["limites"] = _limites(candidato["inicio_ms"], candidato["fin_ms"], vigentes.get(candidato["id"]))
    return lista


def _candidato_editable(conexion: sqlite3.Connection, candidato_id: int) -> dict[str, Any]:
    datos = candidatos.detalle_candidato(conexion, candidato_id)
    if datos["origen"] != "propuesto":
        raise Conflicto("Solo se ajustan candidatos propuestos. Los rechazos son estadísticos.")
    return datos


def _duracion_video_ms(conexion: sqlite3.Connection, video_id: int) -> int | None:
    segundos = videos.obtener(conexion, video_id).duracion_segundos
    return None if segundos is None else int(segundos * 1000)


def obtener(conexion: sqlite3.Connection, candidato_id: int) -> dict[str, Any]:
    """Límites originales, límites vigentes, historial de ajustes y duración del video."""
    datos = candidatos.detalle_candidato(conexion, candidato_id)
    filas = repository.listar(conexion, candidato_id)
    respuesta = _limites(datos["inicio_ms"], datos["fin_ms"], filas[0] if filas else None)
    respuesta.update(
        {
            "candidato_id": candidato_id,
            "video_id": datos["video_id"],
            "duracion_video_ms": _duracion_video_ms(conexion, datos["video_id"]),
            "historial": [_ajuste_a_dict(fila) for fila in filas],
        }
    )
    return respuesta


def _validar_intervalo(inicio_ms: int, fin_ms: int, duracion_video_ms: int | None) -> None:
    if inicio_ms < 0:
        raise SolicitudInvalida("El inicio no puede ser negativo.")
    if fin_ms <= inicio_ms:
        raise SolicitudInvalida("El inicio debe ser anterior al final.")
    duracion = fin_ms - inicio_ms
    if duracion < DURACION_MINIMA_MS:
        raise SolicitudInvalida(f"El clip debe durar al menos {DURACION_MINIMA_MS // 1000} s.")
    if duracion > DURACION_MAXIMA_MS:
        raise SolicitudInvalida(f"El clip no puede durar más de {DURACION_MAXIMA_MS // 60_000} min.")
    if duracion_video_ms is not None and fin_ms > duracion_video_ms + TOLERANCIA_FIN_VIDEO_MS:
        raise SolicitudInvalida("El final sobrepasa la duración del video.")


def _insertar(
    conexion: sqlite3.Connection, candidato_id: int, origen: str, inicio_ms: int, fin_ms: int, detalle: str | None
) -> None:
    repository.insertar(
        conexion,
        {
            "candidato_id": candidato_id,
            "numero": repository.siguiente_numero(conexion, candidato_id),
            "origen": origen,
            "inicio_ms": inicio_ms,
            "fin_ms": fin_ms,
            "detalle": detalle,
            "creado": trabajos.ahora_iso(),
        },
    )


def _exigir_numero_esperado(vigente: sqlite3.Row | None, numero_esperado: int | None) -> None:
    actual = int(vigente["numero"]) if vigente is not None else 0
    if numero_esperado is not None and numero_esperado != actual:
        raise Conflicto("El ajuste cambió desde que lo vio. Recargue para continuar.")


def guardar(
    conexion: sqlite3.Connection,
    candidato_id: int,
    inicio_ms: int,
    fin_ms: int,
    origen: str,
    detalle: str | None,
    numero_esperado: int | None,
) -> dict[str, Any]:
    """Guarda unos límites nuevos. Si son los que ya están vigentes no se añade nada."""
    if origen not in ORIGENES_MANUALES:
        raise SolicitudInvalida("El origen del ajuste no es válido.")
    texto = (detalle or "").strip() or None
    if texto is not None and len(texto) > LONGITUD_MAXIMA_DETALLE:
        raise SolicitudInvalida(f"El detalle supera los {LONGITUD_MAXIMA_DETALLE} caracteres.")
    with transaccion_inmediata(conexion):
        datos = _candidato_editable(conexion, candidato_id)
        _validar_intervalo(inicio_ms, fin_ms, _duracion_video_ms(conexion, datos["video_id"]))
        vigente = repository.vigente(conexion, candidato_id)
        _exigir_numero_esperado(vigente, numero_esperado)
        actuales = _limites(datos["inicio_ms"], datos["fin_ms"], vigente)
        if (inicio_ms, fin_ms) != (actuales["inicio_ms"], actuales["fin_ms"]):
            _insertar(conexion, candidato_id, origen, inicio_ms, fin_ms, texto)
    return obtener(conexion, candidato_id)


def restaurar(conexion: sqlite3.Connection, candidato_id: int, numero_esperado: int | None) -> dict[str, Any]:
    """Añade un ajuste con los límites originales. Si ya son los vigentes no se añade nada."""
    with transaccion_inmediata(conexion):
        datos = _candidato_editable(conexion, candidato_id)
        vigente = repository.vigente(conexion, candidato_id)
        _exigir_numero_esperado(vigente, numero_esperado)
        actuales = _limites(datos["inicio_ms"], datos["fin_ms"], vigente)
        if actuales["editado"]:
            _insertar(conexion, candidato_id, "restaurado", datos["inicio_ms"], datos["fin_ms"], None)
    return obtener(conexion, candidato_id)
