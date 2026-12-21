"""Paquete de publicación en ZIP (D-082): planificación, solicitud, consulta y archivo.

La planificación recorre las exportaciones completadas del video y decide qué entra. Solo entran candidatos
aceptados cuyo MP4 existe y tiene el tamaño registrado. El texto es la versión vigente del contenido, sin
regenerarla. La vista previa y el trabajo usan la misma planificación. El trabajo la repite al ejecutarse,
porque el estado pudo cambiar desde que se pidió.
"""

import json
import logging
import re
import sqlite3
import unicodedata
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

from app.core.errores import Conflicto, NoEncontrado, SolicitudInvalida
from app.core.rutas import RaizDatos
from app.jobs import service as trabajos
from app.modules.ajustes import service as ajustes
from app.modules.candidates import service as candidatos
from app.modules.contenido import service as contenido
from app.modules.exportacion import service as exportaciones
from app.modules.paquetes import repository
from app.modules.projects import service as proyectos
from app.modules.transcripcion import service as transcripciones
from app.modules.videos import service as videos
from app.perfiles.modelo import canonico

TIPO_TRABAJO = "empaquetar_publicacion"
TIPO_SEGMENTO = "paquete"
DIRECTORIO_RAIZ = "paquetes"
FORMATOS = ("original", "vertical_9_16")
# Nombre de cada formato dentro del ZIP. El formato interno `vertical_9_16` se muestra como `vertical`.
NOMBRE_FORMATO = {"original": "original", "vertical_9_16": "vertical"}
ETIQUETA_FORMATO = {"original": "original", "vertical_9_16": "vertical 9:16"}
VERSION_EMPAQUETADOR = "1.0.0"
NOMBRE_INDICE = "indice_general.txt"
log = logging.getLogger("clipperai.paquetes")


class ErrorPaquete(RuntimeError):
    """Un archivo del paquete no coincide con lo que se registró al exportarlo."""


@dataclass(frozen=True)
class FormatoIncluido:
    formato: str
    ruta: Path  # Solo en memoria. Nunca entra al ZIP ni a la API.
    bytes: int
    sha256: str
    nombre_zip: str = ""


@dataclass(frozen=True)
class Omitido:
    motivo: str
    candidato_id: int | None
    inicio_ms: int | None
    formato: str | None
    # Si aparece en indice_general.txt. Los candidatos no aceptados solo se reportan en la vista previa.
    en_indice: bool = True

    def a_dict(self) -> dict[str, Any]:
        return {
            "motivo": self.motivo,
            "candidato_id": self.candidato_id,
            "inicio_ms": self.inicio_ms,
            "formato": self.formato,
        }


@dataclass
class ClipIncluido:
    numero: int
    base: str
    candidato_id: int
    inicio_ms: int
    fin_ms: int
    perfil_id: str
    perfil_version: str
    puntuacion: float
    nivel: str | None
    formatos: list[FormatoIncluido]
    contenido: dict[str, Any] | None
    contenido_desactualizado: bool
    # SRT del clip con tiempos relativos. None si el intervalo no tiene transcripción completa (D-088).
    subtitulos: str | None = None

    @property
    def nombre_texto(self) -> str | None:
        return f"contenido/{self.base}.txt" if self.contenido is not None else None

    @property
    def nombre_subtitulos(self) -> str | None:
        return f"subtitulos/{self.base}.srt" if self.subtitulos is not None else None


@dataclass
class Plan:
    proyecto: str
    video: str
    clips: list[ClipIncluido] = field(default_factory=list)
    omitidos: list[Omitido] = field(default_factory=list)

    def entradas(self) -> int:
        """Número de archivos del ZIP, sin contar el índice."""
        mp4 = sum(len(clip.formatos) for clip in self.clips)
        textos = sum(1 for clip in self.clips if clip.contenido is not None)
        subtitulos = sum(1 for clip in self.clips if clip.subtitulos is not None)
        return mp4 + textos + subtitulos


def ruta_relativa(video_id: int, paquete_id: int) -> str:
    return f"{DIRECTORIO_RAIZ}/{video_id}/{paquete_id}.zip"


def _slug(texto: str) -> str:
    normal = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode("ascii")
    limpio = re.sub(r"[^A-Za-z0-9]+", "_", normal).strip("_")
    return limpio[:60] or "proyecto"


def nombre_descarga(proyecto: str, ahora: datetime | None = None) -> str:
    fecha = (ahora or datetime.now()).strftime("%Y-%m-%d_%H%M")
    return f"ClipperAI_{_slug(proyecto)}_{fecha}.zip"


def planificar(
    conexion: sqlite3.Connection,
    raiz: RaizDatos,
    video_id: int,
    candidato_ids: list[int] | None,
) -> Plan:
    """Decide qué entra en el paquete. `candidato_ids` None significa todos los candidatos exportados."""
    video = videos.obtener(conexion, video_id)
    proyecto = proyectos.obtener(conexion, video.proyecto_id)
    plan = Plan(proyecto=proyecto.nombre, video=video.nombre)

    filas = exportaciones.listar_de_video(conexion, video_id)
    completadas: dict[tuple[int, str, int, int], dict[str, Any]] = {}
    pendientes: dict[tuple[int, str, int, int], str] = {}
    exportados: set[int] = set()
    for fila in filas:  # Del más reciente al más antiguo.
        clave = (fila["candidato_id"], fila["formato"], fila["inicio_ms"], fila["fin_ms"])
        exportados.add(fila["candidato_id"])
        if fila["archivo_disponible"]:
            completadas.setdefault(clave, fila)
        elif fila["estado"] in ("en_cola", "procesando"):
            pendientes.setdefault(clave, "Exportación en curso. No se incluyó.")
        elif fila["estado"] == "fallido":
            pendientes.setdefault(clave, "Exportación fallida. No se incluyó.")

    pedidos = sorted(exportados) if candidato_ids is None else candidato_ids
    seleccionados: list[tuple[dict[str, Any], list[FormatoIncluido], dict[str, Any] | None, bool]] = []
    for candidato_id in pedidos:
        if candidato_id not in exportados:
            plan.omitidos.append(Omitido("No exportado en este video.", candidato_id, None, None))
            continue
        detalle = candidatos.detalle_candidato(conexion, candidato_id)
        # Los clips se empaquetan con sus límites vigentes (D-095): una exportación de otros límites no entra.
        limites = ajustes.limites_vigentes(conexion, candidato_id)
        detalle = {**detalle, "inicio_ms": limites["inicio_ms"], "fin_ms": limites["fin_ms"]}
        if detalle["estado_revision"] != "aceptado":
            motivo = "Candidato descartado." if detalle["estado_revision"] == "descartado" else "Candidato sin aceptar."
            plan.omitidos.append(Omitido(motivo, candidato_id, detalle["inicio_ms"], None, en_indice=False))
            continue
        formatos: list[FormatoIncluido] = []
        for formato in FORMATOS:
            clave = (candidato_id, formato, detalle["inicio_ms"], detalle["fin_ms"])
            fila = completadas.get(clave)
            if fila is None:
                motivo = pendientes.get(clave)
                if motivo is not None:
                    plan.omitidos.append(Omitido(motivo, candidato_id, detalle["inicio_ms"], formato))
                continue
            relativo = exportaciones.ruta_de_exportacion(conexion, fila)
            ruta = raiz.resolver(relativo)
            if not ruta.is_file() or ruta.stat().st_size != fila["archivo_bytes"]:
                plan.omitidos.append(
                    Omitido("El archivo exportado no está disponible en disco.", candidato_id, detalle["inicio_ms"], formato)
                )
                continue
            formatos.append(
                FormatoIncluido(
                    formato=formato,
                    ruta=ruta,
                    bytes=int(fila["archivo_bytes"]),
                    sha256=str(fila["archivo_sha256"]),
                )
            )
        if not formatos:
            if not any(o.candidato_id == candidato_id for o in plan.omitidos):
                if any(clave[0] == candidato_id for clave in completadas):
                    motivo_limites = "Solo hay exportaciones de otros límites. Exporte de nuevo con los límites actuales."
                    plan.omitidos.append(Omitido(motivo_limites, candidato_id, detalle["inicio_ms"], None))
                    continue
                plan.omitidos.append(Omitido("Sin exportación completada.", candidato_id, detalle["inicio_ms"], None))
            continue
        historial = contenido.historial(conexion, candidato_id)
        seleccionados.append((detalle, formatos, historial["vigente"], historial["desactualizado"]))

    seleccionados.sort(key=lambda s: (s[0]["inicio_ms"], s[0]["id"]))
    ancho = max(2, len(str(len(seleccionados))))
    for numero, (detalle, formatos, vigente, desactualizado) in enumerate(seleccionados, start=1):
        base = f"clip_{numero:0{ancho}d}"
        nombrados = [
            FormatoIncluido(
                formato=f.formato,
                ruta=f.ruta,
                bytes=f.bytes,
                sha256=f.sha256,
                nombre_zip=f"clips/{base}_{NOMBRE_FORMATO[f.formato]}.mp4",
            )
            for f in formatos
        ]
        plan.clips.append(
            ClipIncluido(
                numero=numero,
                base=base,
                candidato_id=int(detalle["id"]),
                inicio_ms=int(detalle["inicio_ms"]),
                fin_ms=int(detalle["fin_ms"]),
                perfil_id=str(detalle["perfil_id"]),
                perfil_version=str(detalle["perfil_version"]),
                puntuacion=float(detalle["puntuacion"]),
                nivel=detalle["nivel"],
                formatos=nombrados,
                contenido=vigente,
                contenido_desactualizado=bool(desactualizado),
                subtitulos=transcripciones.subtitulos_del_intervalo(
                    conexion, video_id, int(detalle["inicio_ms"]), int(detalle["fin_ms"])
                ),
            )
        )
    return plan


def resumen(plan: Plan) -> dict[str, Any]:
    """Cifras del paquete. No contiene rutas del equipo."""
    mp4 = sum(len(clip.formatos) for clip in plan.clips)
    textos = sum(1 for clip in plan.clips if clip.contenido is not None)
    subtitulos = sum(1 for clip in plan.clips if clip.subtitulos is not None)
    formatos_presentes = {f.formato for clip in plan.clips for f in clip.formatos}
    return {
        "listo": len(plan.clips) > 0,
        "clips": len(plan.clips),
        "archivos_mp4": mp4,
        "archivos_texto": textos,
        "archivos_total": mp4 + textos + subtitulos + 1,
        "formatos": [ETIQUETA_FORMATO[f] for f in FORMATOS if f in formatos_presentes],
        "textos": textos,
        "subtitulos": subtitulos,
        "bytes_mp4": sum(f.bytes for clip in plan.clips for f in clip.formatos),
        "omitidos": [o.a_dict() for o in plan.omitidos if o.en_indice],
    }


def _validar_ids(candidato_ids: list[int] | None) -> list[int] | None:
    if candidato_ids is None:
        return None
    ids = list(dict.fromkeys(candidato_ids))
    if not ids or len(ids) > exportaciones.MAXIMO_LOTE:
        raise SolicitudInvalida(f"Indique entre 1 y {exportaciones.MAXIMO_LOTE} candidatos.")
    if any(candidato <= 0 for candidato in ids):
        raise SolicitudInvalida("Los identificadores de candidato deben ser positivos.")
    return ids


def _respuesta(conexion: sqlite3.Connection, fila: sqlite3.Row, existente: bool | None = None) -> dict[str, Any]:
    completado = fila["estado"] == "completado"
    datos: dict[str, Any] = {
        "id": fila["id"],
        "video_id": fila["video_id"],
        "trabajo_id": fila["trabajo_id"],
        "candidatos": json.loads(fila["candidatos_json"]) if fila["candidatos_json"] is not None else None,
        "estado": fila["estado"],
        "progreso": fila["progreso"],
        "error": fila["error"],
        "nombre_descarga": fila["nombre_descarga"],
        "archivo_disponible": completado,
        "archivo_bytes": fila["archivo_bytes"] if completado else None,
        "archivo_sha256": fila["archivo_sha256"] if completado else None,
        "resumen": json.loads(fila["resumen_json"]),
        "creado": fila["creado"],
        "actualizado": fila["actualizado"],
    }
    if existente is not None:
        datos["existente"] = existente
    return datos


def previa(
    conexion: sqlite3.Connection, raiz: RaizDatos, video_id: int, candidato_ids: list[int] | None
) -> dict[str, Any]:
    """Lo que incluiría un paquete ahora mismo. No crea nada."""
    ids = _validar_ids(candidato_ids)
    return resumen(planificar(conexion, raiz, video_id, ids))


def solicitar(
    conexion: sqlite3.Connection, raiz: RaizDatos, video_id: int, candidato_ids: list[int] | None
) -> dict[str, Any]:
    """Encola un paquete. Si ya hay uno en cola o en curso para el video, lo devuelve sin crear otro."""
    ids = _validar_ids(candidato_ids)
    activo = repository.activo_de_video(conexion, video_id)
    if activo is not None:
        return _respuesta(conexion, activo, existente=True)
    plan = planificar(conexion, raiz, video_id, ids)
    if not plan.clips:
        raise Conflicto("No hay clips exportados y aceptados que incluir en el paquete.")
    ahora = trabajos.ahora_iso()
    datos_paquete = {
        "video_id": video_id,
        "candidatos_json": canonico(ids) if ids is not None else None,
        "nombre_descarga": nombre_descarga(plan.proyecto),
        "estado": "en_cola",
        "creado": ahora,
        "actualizado": ahora,
    }
    try:
        trabajo_id = trabajos.crear(
            conexion,
            TIPO_TRABAJO,
            {"video_id": video_id},
            [(TIPO_SEGMENTO, 0, 0, 1)],
            al_insertar=lambda c, tid: repository.insertar(c, {**datos_paquete, "trabajo_id": tid}),
        )
    except sqlite3.IntegrityError:
        # Otra petición creó el paquete entre la consulta y la inserción.
        activo = repository.activo_de_video(conexion, video_id)
        if activo is None:
            raise
        return _respuesta(conexion, activo, existente=True)
    fila = repository.obtener_por_trabajo(conexion, trabajo_id)
    return _respuesta(conexion, fila, existente=False)


def obtener(conexion: sqlite3.Connection, paquete_id: int) -> dict[str, Any]:
    fila = repository.obtener(conexion, paquete_id)
    if fila is None:
        raise NoEncontrado("El paquete no existe.")
    return _respuesta(conexion, fila)


def listar_de_video(conexion: sqlite3.Connection, video_id: int) -> list[dict[str, Any]]:
    if not videos.existe(conexion, video_id):
        raise NoEncontrado("El video no existe.")
    return [_respuesta(conexion, fila) for fila in repository.listar_de_video(conexion, video_id)]


def archivo(conexion: sqlite3.Connection, raiz: RaizDatos, paquete_id: int) -> tuple[Path, str]:
    """Ruta del ZIP y nombre de descarga. Solo si el paquete está completado y el archivo existe."""
    fila = repository.obtener(conexion, paquete_id)
    if fila is None:
        raise NoEncontrado("El paquete no existe.")
    if fila["estado"] != "completado" or fila["archivo_relativo"] is None:
        raise Conflicto("El paquete todavía no está listo.")
    ruta = raiz.resolver(fila["archivo_relativo"])
    if not ruta.is_file() or ruta.stat().st_size != fila["archivo_bytes"]:
        raise NoEncontrado("El archivo del paquete ya no está en disco.")
    return ruta, fila["nombre_descarga"]


def preparar_eliminacion(conexion: sqlite3.Connection, video_id: int) -> list[str]:
    """Paso de eliminación de un video. Lanza Conflicto si hay un paquete en curso. Devuelve sus ZIP."""
    if repository.activo_de_video(conexion, video_id) is not None:
        raise Conflicto("Hay un paquete en curso para este video. Espere a que termine.")
    return repository.archivos_de_video(conexion, video_id)


def borrar_archivos(raiz: RaizDatos, relativos: list[str]) -> None:
    """Borra los ZIP de un video eliminado. Un fallo se registra; el archivo queda huérfano."""
    for relativo in relativos:
        try:
            raiz.resolver(relativo).unlink(missing_ok=True)
        except OSError:
            log.warning(
                "No se pudo borrar un paquete de un video eliminado: %s", relativo
            )
