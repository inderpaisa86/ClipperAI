"""Carga y validación de los perfiles JSON al arrancar (sección 7.2 del diseño).

Un perfil inválido impide arrancar. El mensaje nombra el archivo y el campo, nunca una ruta del sistema.
"""

import json
from pathlib import Path

from pydantic import ValidationError

from app.perfiles.modelo import Perfil

DIRECTORIO_PERFILES = Path(__file__).resolve().parent


class PerfilInvalido(ValueError):
    def __init__(self, archivo: str, detalle: str) -> None:
        super().__init__(f"Perfil inválido en {archivo}: {detalle}")
        self.archivo = archivo
        self.detalle = detalle


def cargar_perfil(ruta: Path) -> Perfil:
    try:
        datos = json.loads(ruta.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise PerfilInvalido(ruta.name, f"no se pudo leer el JSON ({type(error).__name__})") from error
    try:
        perfil = Perfil.model_validate(datos)
    except ValidationError as error:
        primero = error.errors()[0]
        campo = ".".join(str(parte) for parte in primero["loc"]) or "perfil"
        raise PerfilInvalido(ruta.name, f"{campo}: {primero['msg']}") from error
    if perfil.id != ruta.stem:
        raise PerfilInvalido(ruta.name, "el campo id debe coincidir con el nombre del archivo")
    return perfil


def cargar_perfiles(directorio: Path = DIRECTORIO_PERFILES) -> dict[str, Perfil]:
    """Todos los perfiles del directorio, indexados por id. Lanza PerfilInvalido ante el primer error."""
    perfiles: dict[str, Perfil] = {}
    for ruta in sorted(directorio.glob("*.json")):
        perfil = cargar_perfil(ruta)
        perfiles[perfil.id] = perfil
    return perfiles
