"""Huella de la implementación de un analizador (D-066).

La huella es el SHA-256 del contenido de los archivos `.py` de los paquetes que implementan el analizador.
Se calcula sobre el contenido, no sobre el commit de Git: así también detecta cambios sin confirmar y no
necesita Git en tiempo de ejecución. No sustituye a la versión del analizador. Un cambio de código no sube
la versión por sí mismo, pero sí cambia la huella y se detecta al reanalizar.
"""

import hashlib
from functools import lru_cache
from pathlib import Path


@lru_cache(maxsize=None)
def huella_de_directorios(directorios: tuple[str, ...]) -> str:
    """SHA-256 de los `.py` de los directorios dados, en orden estable. Se calcula una vez por proceso."""
    digest = hashlib.sha256()
    for directorio in sorted(Path(d) for d in directorios):
        for archivo in sorted(directorio.rglob("*.py")):
            if "__pycache__" in archivo.parts:
                continue
            digest.update(archivo.relative_to(directorio).as_posix().encode("utf-8"))
            digest.update(b"\0")
            digest.update(archivo.read_bytes())
            digest.update(b"\0")
    return digest.hexdigest()
