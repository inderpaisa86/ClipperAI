"""Textos de publicación, índice y escritura del ZIP (D-082).

Los MP4 se copian en bloques: cada bloque pasa por el hash SHA-256 y se escribe en el ZIP sin cargar el archivo en
memoria. El hash se compara con el que se registró al exportar. Un archivo alterado detiene el paquete.
Los textos y el índice son pequeños y se generan en memoria.
"""

import hashlib
import zipfile
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import Any

from app.modules.paquetes.service import (
    ETIQUETA_FORMATO,
    NOMBRE_INDICE,
    ClipIncluido,
    ErrorPaquete,
    FormatoIncluido,
    Plan,
    resumen,
)

BLOQUE = 1024 * 1024

ETIQUETA_FUENTE = {
    "senales": "señales medidas del clip",
    "transcripcion": "transcripción del clip",
    "ninguna": "ninguna (texto escrito sin datos automáticos)",
}
ETIQUETA_ORIGEN = {"generado": "generado por el sistema", "manual": "escrito o editado a mano"}
ETIQUETA_ESTADO = {"borrador": "borrador", "contexto_insuficiente": "contexto insuficiente"}


def _tiempo(ms: int) -> str:
    total, milesimas = divmod(ms, 1000)
    horas, resto = divmod(total, 3600)
    minutos, segundos = divmod(resto, 60)
    return f"{horas:02d}:{minutos:02d}:{segundos:02d}.{milesimas:03d}"


def _decimal(valor: float) -> str:
    return f"{valor:.1f}".replace(".", ",")


def texto_de_clip(clip: ClipIncluido) -> str:
    contenido: dict[str, Any] = clip.contenido or {}
    hashtags = " ".join(contenido.get("hashtags") or []) or "(sin hashtags)"
    duracion_s = (clip.fin_ms - clip.inicio_ms) / 1000
    lineas = [
        f"Título: {contenido.get('titulo') or '(sin título)'}",
        "",
        "Descripción:",
        contenido.get("descripcion") or "(sin descripción)",
        "",
        "Copy para redes:",
        contenido.get("copy_social") or "(sin copy)",
        "",
        f"Hashtags: {hashtags}",
        "",
        "Datos del clip",
        f"Nombre del clip: {clip.base}",
        f"Idioma: {contenido.get('idioma', '—')}",
        f"Intervalo original: {_tiempo(clip.inicio_ms)} – {_tiempo(clip.fin_ms)} ({_decimal(duracion_s)} s)",
        f"Perfil: {clip.perfil_id} (versión {clip.perfil_version})",
        f"Puntuación: {clip.puntuacion:.1f} (nivel {clip.nivel or 'sin nivel'})",
        "Formatos incluidos: " + ", ".join(f.nombre_zip for f in clip.formatos),
        f"Versión del contenido: {contenido.get('numero', '—')} (vigente), creada {contenido.get('creado', '—')}",
        f"Origen del texto: {ETIQUETA_ORIGEN.get(contenido.get('origen', ''), '—')}",
        f"Fuente de datos: {ETIQUETA_FUENTE.get(contenido.get('fuente', ''), '—')}",
        f"Estado: {ETIQUETA_ESTADO.get(contenido.get('estado', ''), '—')}",
        (
            f"Subtítulos: {clip.nombre_subtitulos}"
            if clip.nombre_subtitulos
            else "Subtítulos: no disponibles (sin transcripción completa del intervalo)"
        ),
    ]
    if contenido.get("generador_id"):
        lineas.append(f"Generador: {contenido['generador_id']} {contenido.get('generador_version', '')}".rstrip())
    if clip.contenido_desactualizado:
        lineas.append("Aviso: los datos medidos del clip han cambiado desde que se escribió este texto.")
    for aviso in contenido.get("avisos") or []:
        lineas.append(f"Aviso: {aviso}")
    return "\r\n".join(lineas) + "\r\n"


def _linea_subtitulos(con_subtitulos: int, clips: int) -> str:
    if con_subtitulos == 0:
        return "Subtítulos: no hay subtítulos disponibles en este paquete."
    return f"Subtítulos: {con_subtitulos} de {clips} clips."


def indice(plan: Plan, creado: str) -> str:
    datos = resumen(plan)
    lineas = [
        "ClipperAI: paquete de publicación",
        f"Proyecto: {plan.proyecto}",
        f"Video: {plan.video}",
        f"Creado: {creado}",
        "",
        f"Clips incluidos: {datos['clips']}",
        f"Archivos MP4: {datos['archivos_mp4']}",
        f"Textos de publicación: {datos['textos']} de {datos['clips']} clips",
        _linea_subtitulos(datos["subtitulos"], datos["clips"]),
        f"Formatos: {', '.join(datos['formatos'])}",
        "",
        "CLIPS",
        "",
    ]
    for clip in plan.clips:
        duracion_s = (clip.fin_ms - clip.inicio_ms) / 1000
        lineas += [
            f"{clip.base}  {_tiempo(clip.inicio_ms)} – {_tiempo(clip.fin_ms)}  ({_decimal(duracion_s)} s)  "
            f"perfil {clip.perfil_id}",
            "  Formatos: " + ", ".join(ETIQUETA_FORMATO[f.formato] for f in clip.formatos),
            "  Archivos: " + ", ".join(f.nombre_zip for f in clip.formatos),
            f"  Texto: {clip.nombre_texto}" if clip.nombre_texto else "  Texto: no disponible",
            f"  Subtítulos: {clip.nombre_subtitulos}" if clip.nombre_subtitulos else "  Subtítulos: no disponibles",
            "",
        ]
    if datos["omitidos"]:
        lineas += ["NO INCLUIDOS", ""]
        for omitido in datos["omitidos"]:
            if omitido["inicio_ms"] is not None:
                donde = f"clip {_tiempo(omitido['inicio_ms'])}"
            else:
                donde = f"candidato {omitido['candidato_id']}"
            formato = f" ({ETIQUETA_FORMATO[omitido['formato']]})" if omitido["formato"] else ""
            lineas.append(f"- {donde}{formato}: {omitido['motivo']}")
    return "\r\n".join(lineas) + "\r\n"


def escribir_zip(
    ruta_temporal: Path,
    plan: Plan,
    creado: str,
    avance: Callable[[int], None],
    cancelado: Callable[[], None],
) -> None:
    """Escribe el ZIP completo en `ruta_temporal`. Lanza ErrorPaquete o TrabajoCancelado si algo falla."""
    nombres = [f.nombre_zip for clip in plan.clips for f in clip.formatos]
    nombres += [clip.nombre_texto for clip in plan.clips if clip.nombre_texto is not None]
    nombres += [clip.nombre_subtitulos for clip in plan.clips if clip.nombre_subtitulos is not None]
    nombres.append(NOMBRE_INDICE)
    if len(set(nombres)) != len(nombres):
        raise ErrorPaquete("El paquete tiene nombres de archivo duplicados.")
    total = len(nombres)
    fecha = datetime.now().timetuple()[:6]
    hechos = 0
    with zipfile.ZipFile(ruta_temporal, "w", compression=zipfile.ZIP_DEFLATED, allowZip64=True) as zf:
        for clip in plan.clips:
            for formato in clip.formatos:
                cancelado()
                _copiar_mp4(zf, formato, fecha)
                hechos += 1
                avance(min(99, hechos * 100 // total))
            if clip.nombre_texto is not None:
                cancelado()
                _escribir_texto(zf, clip.nombre_texto, texto_de_clip(clip), fecha)
                hechos += 1
                avance(min(99, hechos * 100 // total))
            if clip.nombre_subtitulos is not None and clip.subtitulos is not None:
                cancelado()
                _escribir_texto(zf, clip.nombre_subtitulos, clip.subtitulos, fecha)
                hechos += 1
                avance(min(99, hechos * 100 // total))
        cancelado()
        _escribir_texto(zf, NOMBRE_INDICE, indice(plan, creado), fecha)


def _copiar_mp4(zf: zipfile.ZipFile, formato: FormatoIncluido, fecha: tuple[int, ...]) -> None:
    info = zipfile.ZipInfo(formato.nombre_zip, date_time=fecha)
    # El MP4 ya está comprimido. Guardarlo sin compresión evita gastar CPU sin ganar espacio.
    info.compress_type = zipfile.ZIP_STORED
    digest = hashlib.sha256()
    tamano = 0
    with formato.ruta.open("rb") as origen, zf.open(info, "w", force_zip64=True) as destino:
        for bloque in iter(lambda: origen.read(BLOQUE), b""):
            digest.update(bloque)
            destino.write(bloque)
            tamano += len(bloque)
    if tamano != formato.bytes or digest.hexdigest() != formato.sha256:
        raise ErrorPaquete(
            f"El archivo {formato.nombre_zip} no coincide con la huella registrada al exportarlo. "
            "Vuelva a exportar el clip."
        )


def _escribir_texto(zf: zipfile.ZipFile, nombre: str, texto: str, fecha: tuple[int, ...]) -> None:
    info = zipfile.ZipInfo(nombre, date_time=fecha)
    info.compress_type = zipfile.ZIP_DEFLATED
    zf.writestr(info, texto.encode("utf-8"))
