"""Tarea `generar_candidatos`. Corre en el proceso hijo del trabajo (`app.jobs.ejecutar`).

Calcula la generación y la confirma junto con sus candidatos y su archivo de características, en una sola
transacción del segmento. Si el trabajo se cancela o falla, no queda ninguna generación a medias.
"""

from typing import TYPE_CHECKING, Any

from app.core.rutas import RaizDatos
from app.jobs import service as trabajos
from app.modules.candidates import service
from app.modules.scoring.puntuacion import ALGORITMO_VERSION
from app.perfiles.cargador import cargar_perfiles

if TYPE_CHECKING:
    from app.jobs.contexto import ContextoTrabajo


def generar(payload: dict[str, Any], ctx: "ContextoTrabajo") -> None:
    video_id = int(payload["video_id"])
    perfil_id = str(payload["perfil_id"])
    perfiles = cargar_perfiles()
    if perfil_id not in perfiles:
        raise ValueError("El perfil de la generación ya no existe.")
    perfil = perfiles[perfil_id]
    if not trabajos.marcar_segmento_procesando(ctx.conexion, ctx.trabajo_id, ctx.token, service.TIPO_SEGMENTO, 0):
        return
    ctx.verificar_cancelacion()
    calculo = service.calcular(ctx.conexion, video_id, perfil)
    ctx.verificar_cancelacion()
    raiz = RaizDatos(ctx.ruta_db.parent)
    trabajos.confirmar_segmento(
        ctx.conexion,
        ctx.trabajo_id,
        ctx.token,
        service.TIPO_SEGMENTO,
        0,
        None,
        None,
        ALGORITMO_VERSION,
        persistir=lambda conexion_trabajo: service.persistir(
            conexion_trabajo, raiz, video_id, ctx.trabajo_id, calculo
        ),
    )
    ctx.progreso(100)
