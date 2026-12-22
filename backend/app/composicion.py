"""Registro de analizadores y tipos de trabajo. Lo llaman la API y el proceso hijo de cada trabajo.

Es el único lugar donde `jobs` recibe tareas de los módulos de análisis. Así `jobs` no importa a esos
módulos y no hay importaciones circulares. Registrar dos veces el mismo elemento no tiene efecto.
"""
from collections.abc import Callable

from app.jobs import tareas
from app.modules.audio import analizador as analizador_audio
from app.modules.audio import service as servicio_audio
from app.modules.audio import tarea as tarea_audio
from app.modules.candidates import service as servicio_candidatos
from app.modules.candidates import tarea as tarea_candidatos
from app.modules.contexto_visual import service as servicio_contexto
from app.modules.contexto_visual import tarea as tarea_contexto
from app.modules.exportacion import service as servicio_exportacion
from app.modules.exportacion import tarea as tarea_exportacion
from app.modules.paquetes import service as servicio_paquetes
from app.modules.paquetes import tarea as tarea_paquetes
from app.modules.transcripcion import service as servicio_transcripcion
from app.modules.transcripcion import tarea as tarea_transcripcion
from app.modules.vision import analizador as analizador_video
from app.modules.vision import service as servicio_video
from app.modules.vision import tarea as tarea_video
from app.plugins.registro import REGISTRO


def registrar() -> None:
    analizador_audio.registrar(REGISTRO)
    tareas.registrar(
        servicio_audio.TIPO_TRABAJO,
        tarea_audio.analisis_audio,
        al_terminar=tarea_audio.al_terminar,
    )
    analizador_video.registrar(REGISTRO)
    tareas.registrar(
        servicio_video.TIPO_TRABAJO,
        tarea_video.analisis_video,
        al_terminar=tarea_video.al_terminar,
    )
    tareas.registrar(servicio_candidatos.TIPO_TRABAJO, tarea_candidatos.generar)
    tareas.registrar(
        servicio_exportacion.TIPO_TRABAJO,
        tarea_exportacion.exportar,
        al_terminar=tarea_exportacion.al_terminar,
    )
    tareas.registrar(
        servicio_paquetes.TIPO_TRABAJO,
        tarea_paquetes.empaquetar,
        al_terminar=tarea_paquetes.al_terminar,
    )
    tareas.registrar(
        servicio_transcripcion.TIPO_TRABAJO,
        tarea_transcripcion.transcribir,
        al_terminar=tarea_transcripcion.al_terminar,
    )
    tareas.registrar(servicio_contexto.TIPO_TRABAJO, tarea_contexto.analizar, al_terminar=tarea_contexto.al_terminar)


def configuraciones() -> dict[str, Callable]:
    """Configuración vigente (parámetros y huella) de cada analizador. Se compara al iniciar un análisis (D-065)."""
    return {
        analizador_audio.IDENTIFICADOR: servicio_audio.configuracion_vigente,
        analizador_video.IDENTIFICADOR: servicio_video.configuracion_vigente,
    }


def lanzadores() -> dict[str, Callable]:
    """Función que inicia el análisis de cada analizador disponible en la API. Firma: (conexión, video_id) -> trabajo_id."""
    return {
        analizador_audio.IDENTIFICADOR: servicio_audio.iniciar_analisis,
        analizador_video.IDENTIFICADOR: servicio_video.iniciar_analisis,
    }
