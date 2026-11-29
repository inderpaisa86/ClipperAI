"""Revisión humana de candidatos (D-077): aceptar, descartar o volver a pendiente, con historial.

Solo se revisan candidatos propuestos. Los rechazos son estadísticos y no se pueden revisar. Cada cambio inserta
una fila en `revisiones` y actualiza el estado vigente del candidato en la misma transacción. El cambio exige el
estado que la persona vio (`estado_esperado`), así dos pestañas o un doble clic no pisan una decisión ajena.
"""

import sqlite3
from typing import Any

from app.core.errores import Conflicto, NoEncontrado
from app.db.conexion import transaccion_inmediata
from app.jobs import service as trabajos
from app.modules.candidates import repository, service

DECISIONES = ("pendiente", "aceptado", "descartado")
LONGITUD_MAXIMA_COMENTARIO = 500


def _revision_a_dict(fila) -> dict[str, Any]:
    return {
        "id": fila["id"],
        "candidato_id": fila["candidato_id"],
        "decision": fila["decision"],
        "estado_anterior": fila["estado_anterior"],
        "comentario": fila["comentario"],
        "creado": fila["creado"],
    }


def revisar(
    conexion: sqlite3.Connection,
    candidato_id: int,
    decision: str,
    estado_esperado: str,
    comentario: str | None,
) -> dict[str, Any]:
    """Registra una decisión. Devuelve el candidato actualizado y la revisión creada."""
    texto = (comentario or "").strip() or None
    with transaccion_inmediata(conexion):
        fila = repository.obtener_candidato(conexion, candidato_id)
        if fila is None:
            raise NoEncontrado("El candidato no existe.")
        if fila["origen"] != "propuesto":
            raise Conflicto("Solo se pueden revisar candidatos propuestos. Los rechazos son estadísticos.")
        if fila["estado_revision"] != estado_esperado:
            raise Conflicto(
                f"El candidato cambió desde que lo vio: ahora está '{fila['estado_revision']}'. Recargue para continuar."
            )
        if decision == fila["estado_revision"]:
            raise Conflicto(f"El candidato ya está '{decision}'.")
        if repository.fijar_estado_revision(conexion, candidato_id, estado_esperado, decision) != 1:
            raise Conflicto("El candidato cambió mientras se guardaba la decisión. Recargue para continuar.")
        revision_id = repository.insertar_revision(
            conexion, candidato_id, decision, estado_esperado, texto, trabajos.ahora_iso()
        )
    actualizado = repository.obtener_candidato(conexion, candidato_id)
    revisiones = repository.listar_revisiones(conexion, candidato_id)
    return {
        "candidato": service.candidato_a_dict(actualizado),
        "revision": _revision_a_dict(next(r for r in revisiones if r["id"] == revision_id)),
    }


def historial(conexion: sqlite3.Connection, candidato_id: int) -> list[dict[str, Any]]:
    if repository.obtener_candidato(conexion, candidato_id) is None:
        raise NoEncontrado("El candidato no existe.")
    return [_revision_a_dict(fila) for fila in repository.listar_revisiones(conexion, candidato_id)]