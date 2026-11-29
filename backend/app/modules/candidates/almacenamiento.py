"""Archivos de características de las generaciones, bajo `work/<video_id>/scoring` (D-070, D-074, D-075).

El archivo es JSON canónico comprimido con gzip, sin pérdida. La compresión es determinista (sin fecha ni
nombre en la cabecera): los mismos bytes lógicos dan los mismos bytes en disco con la misma versión de zlib.
La integridad binaria es el SHA-256 del archivo almacenado, registrado en la base. gzip además verifica su
propio CRC32 y tamaño al descomprimir.

Las operaciones de borrado no siguen enlaces simbólicos ni junctions. Solo borran archivos `.json.gz` y
temporales `.tmp` dentro de `work/<video_id>/scoring`, y quitan los directorios si quedan vacíos.
Este módulo no accede a la base de datos.
"""

import gzip
import hashlib
import json
import os
from pathlib import Path
from typing import Any

from app.core.rutas import RaizDatos
from app.modules.analisis.almacenamiento import es_enlace

NIVEL_GZIP = 6
SUFIJO_ARCHIVO = ".json.gz"
SUFIJO_TEMPORAL = ".tmp"
DIRECTORIO_WORK = "work"
DIRECTORIO_SCORING = "scoring"
# Un archivo sin fila más reciente que esto puede ser de una escritura en curso y no se toca.
GRACIA_HUERFANOS_S = 3600


def ruta_relativa(video_id: int, generacion_id: int) -> str:
    return f"{DIRECTORIO_WORK}/{video_id}/{DIRECTORIO_SCORING}/{generacion_id}{SUFIJO_ARCHIVO}"


def comprimir(contenido: bytes) -> bytes:
    return gzip.compress(contenido, compresslevel=NIVEL_GZIP, mtime=0)


def descomprimir(almacenado: bytes) -> bytes:
    return gzip.decompress(almacenado)


def sha256(datos: bytes) -> str:
    return hashlib.sha256(datos).hexdigest()


def escribir(raiz: RaizDatos, relativo: str, almacenado: bytes) -> Path:
    """Escribe en un `*.tmp` y lo renombra con `os.replace`. Devuelve la ruta final."""
    destino = raiz.resolver(relativo)
    temporal = destino.with_name(destino.name + SUFIJO_TEMPORAL)
    destino.parent.mkdir(parents=True, exist_ok=True)
    try:
        temporal.write_bytes(almacenado)
        os.replace(temporal, destino)
    except BaseException:
        temporal.unlink(missing_ok=True)
        raise
    return destino


def leer_documento(raiz: RaizDatos, relativo: str) -> dict[str, Any]:
    """Lee y descomprime el archivo de características. No verifica el SHA-256 de la base."""
    return json.loads(descomprimir(raiz.resolver(relativo).read_bytes()).decode("utf-8"))


def _directorio_scoring(raiz: RaizDatos, video_id: int | str) -> Path | None:
    """`work/<id>/scoring` si toda la cadena existe y no contiene enlaces. Si no, None."""
    actual = raiz.raiz
    for parte in (DIRECTORIO_WORK, str(video_id), DIRECTORIO_SCORING):
        actual = actual / parte
        if es_enlace(actual) or not actual.is_dir():
            return None
    return actual


def _es_archivo_propio(entrada: Path) -> bool:
    nombre = entrada.name
    return not es_enlace(entrada) and entrada.is_file() and (
        nombre.endswith(SUFIJO_ARCHIVO) or nombre.endswith(SUFIJO_TEMPORAL)
    )


def _quitar_si_vacio(directorio: Path) -> None:
    try:
        directorio.rmdir()
    except OSError:
        # Con contenido ajeno o bloqueado, se deja como está.
        return


def borrar_de_video(raiz: RaizDatos, video_id: int) -> tuple[int, int]:
    """Borra los archivos de características de un video. Devuelve (borrados, fallidos).

    Un fallo no detiene el resto: el archivo queda huérfano y `barrer_huerfanos` lo retira al arrancar.
    """
    directorio = _directorio_scoring(raiz, video_id)
    if directorio is None:
        return 0, 0
    borrados = fallidos = 0
    for entrada in directorio.iterdir():
        if not _es_archivo_propio(entrada):
            continue
        try:
            entrada.unlink()
            borrados += 1
        except OSError:
            fallidos += 1
    _quitar_si_vacio(directorio)
    _quitar_si_vacio(directorio.parent)
    return borrados, fallidos


def barrer_huerfanos(
    raiz: RaizDatos,
    videos_existentes: set[int],
    registrados: set[str],
    ahora_s: float,
    gracia_s: float = GRACIA_HUERFANOS_S,
) -> tuple[int, int]:
    """Borra archivos de características sin fila en la base. Devuelve (borrados, fallidos).

    - Un directorio `work/<id>/scoring` de un video que ya no existe se borra entero (sus archivos propios).
    - En un video que existe, se borra un archivo propio que no esté en `registrados` y que lleve más de
      `gracia_s` sin modificarse. Los temporales siguen la misma regla de antigüedad.
    Solo mira `work/<número>/scoring`. No toca otros directorios ni ningún original.
    """
    raiz_work = raiz.raiz / DIRECTORIO_WORK
    if es_enlace(raiz_work) or not raiz_work.is_dir():
        return 0, 0
    borrados = fallidos = 0
    for directorio_video in raiz_work.iterdir():
        if not directorio_video.name.isdigit() or es_enlace(directorio_video) or not directorio_video.is_dir():
            continue
        video_id = int(directorio_video.name)
        if video_id not in videos_existentes:
            b, f = borrar_de_video(raiz, video_id)
            borrados += b
            fallidos += f
            continue
        directorio = _directorio_scoring(raiz, directorio_video.name)
        if directorio is None:
            continue
        for entrada in directorio.iterdir():
            if not _es_archivo_propio(entrada):
                continue
            relativo = entrada.relative_to(raiz.raiz).as_posix()
            if relativo in registrados and not entrada.name.endswith(SUFIJO_TEMPORAL):
                continue
            try:
                if ahora_s - entrada.stat().st_mtime < gracia_s:
                    continue
                entrada.unlink()
                borrados += 1
            except OSError:
                fallidos += 1
        _quitar_si_vacio(directorio)
    return borrados, fallidos
