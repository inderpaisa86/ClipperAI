"""Tarea `empaquetar_publicacion`. Corre en el proceso hijo del trabajo (`app.jobs.ejecutar`).

El ZIP se escribe en un temporal dentro de data/paquetes/. Solo después de cerrarse se renombra a su nombre
definitivo, y el paquete pasa a completado en la misma transacción que el segmento. Si el trabajo falla o se
cancela, el temporal se borra y el gancho `al_terminar` marca el paquete como fallido o cancelado.
Los MP4 solo se leen. Nunca se modifican ni se borran.
"""

import hashlib
import json
import os
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any

from app.core.rutas import RaizDatos
from app.db.conexion import transaccion_inmediata
from app.jobs import service as trabajos
from app.modules.paquetes import empaquetado, repository, service
from app.modules.paquetes.service import ErrorPaquete
from app.perfiles.modelo import canonico

if TYPE_CHECKING:
    from app.jobs.contexto import ContextoTrabajo

VERSION_EMPAQUETADOR = "1.0.0"


def empaquetar(payload: dict[str, Any], ctx: "ContextoTrabajo") -> None:
    conexion = ctx.conexion
    fila = repository.obtener_por_trabajo(conexion, ctx.trabajo_id)
    if fila is None:
        raise ValueError("El paquete ya no existe.")
    paquete_id = int(fila["id"])
    video_id = int(fila["video_id"])
    if not trabajos.marcar_segmento_procesando(conexion, ctx.trabajo_id, ctx.token, service.TIPO_SEGMENTO, 0):
        return
    with transaccion_inmediata(conexion):
        repository.fijar_estado(conexion, paquete_id, "procesando", trabajos.ahora_iso(), progreso=0)
    ctx.verificar_cancelacion()

    raiz = RaizDatos(ctx.ruta_db.parent)
    pedidos = json.loads(fila["candidatos_json"]) if fila["candidatos_json"] is not None else None
    plan = service.planificar(conexion, raiz, video_id, pedidos)
    if not plan.clips:
        raise ErrorPaquete("No hay clips exportados y aceptados que incluir en el paquete.")

    creado = datetime.now().astimezone().strftime("%Y-%m-%d %H:%M")
    relativo = service.ruta_relativa(video_id, paquete_id)
    destino = raiz.resolver(relativo)
    destino.parent.mkdir(parents=True, exist_ok=True)
    temporal = destino.with_name(destino.name + ".tmp")
    try:
        empaquetado.escribir_zip(
            temporal,
            plan,
            creado,
            avance=ctx.progreso,
            cancelado=ctx.verificar_cancelacion,
        )
        sha256 = _sha256(temporal)
        tamano = temporal.stat().st_size
    except BaseException:
        temporal.unlink(missing_ok=True)
        raise
    ctx.verificar_cancelacion()
    os.replace(temporal, destino)

    datos = {
        "archivo_relativo": relativo,
        "archivo_sha256": sha256,
        "archivo_bytes": tamano,
        "resumen_json": canonico(service.resumen(plan)),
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
            VERSION_EMPAQUETADOR,
            persistir=lambda c: repository.completar(c, paquete_id, datos, trabajos.ahora_iso()),
        )
    except BaseException:
        # La base no confirmó el ZIP: se retira para no dejar un archivo sin fila.
        destino.unlink(missing_ok=True)
        raise
    ctx.progreso(100)


def _sha256(ruta: Path) -> str:
    digest = hashlib.sha256()
    with ruta.open("rb") as entrada:
        for bloque in iter(lambda: entrada.read(1024 * 1024), b""):
            digest.update(bloque)
    return digest.hexdigest()


def al_terminar(conexion, trabajo_id: int, estado: str, error: str | None) -> None:
    """Gancho de `jobs`: marca el paquete de un trabajo que terminó sin éxito."""
    ahora = trabajos.ahora_iso()
    if estado == "cancelado":
        repository.cerrar_por_trabajo(conexion, trabajo_id, "cancelado", None, ahora)
    else:
        repository.cerrar_por_trabajo(
            conexion, trabajo_id, "fallido", error or "El paquete falló sin detalle.", ahora
        )
