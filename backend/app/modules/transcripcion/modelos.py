"""Modelos de faster-whisper: disponibilidad y descarga (D-084).

Los modelos viven en `<data_dir>/models/whisper/<nombre>/`. La caché de Hugging Face también se fija dentro de esa
carpeta, para no usar `%USERPROFILE%` ni `%TEMP%`. Solo la descarga usa la red. La transcripción carga el modelo con
`local_files_only=True`.

Uso para descargar un modelo: `python -m app.modules.transcripcion.modelos base`.
"""

import sys
from pathlib import Path

from app.core.configuracion import cargar_configuracion

REPOSITORIO = "Systran/faster-whisper-{nombre}"
# Archivos que necesita faster-whisper para cargar un modelo convertido a CTranslate2.
ARCHIVOS_REQUERIDOS = ("model.bin", "config.json", "tokenizer.json")
NOMBRES_ADMITIDOS = ("tiny", "base", "small")


class ModeloNoDisponible(RuntimeError):
    """El modelo configurado no está descargado o está incompleto."""


def ruta_modelo(directorio: Path, nombre: str) -> Path:
    if nombre not in NOMBRES_ADMITIDOS:
        raise ValueError(f"Modelo de transcripción no admitido: {nombre}.")
    return directorio / nombre


def modelo_disponible(directorio: Path, nombre: str) -> bool:
    carpeta = ruta_modelo(directorio, nombre)
    return all((carpeta / archivo).is_file() and (carpeta / archivo).stat().st_size > 0 for archivo in ARCHIVOS_REQUERIDOS)


def descargar(directorio: Path, nombre: str) -> Path:
    """Descarga un único modelo desde Hugging Face. Solo se usa de forma explícita, no desde la transcripción."""
    from faster_whisper.utils import download_model

    carpeta = ruta_modelo(directorio, nombre)
    carpeta.mkdir(parents=True, exist_ok=True)
    download_model(
        nombre,
        output_dir=str(carpeta),
        cache_dir=str(directorio / ".cache"),
    )
    if not modelo_disponible(directorio, nombre):
        raise ModeloNoDisponible(f"La descarga del modelo {nombre} terminó incompleta.")
    return carpeta


def _principal(argumentos: list[str]) -> int:
    if len(argumentos) != 1 or argumentos[0] not in NOMBRES_ADMITIDOS:
        print(f"Uso: python -m app.modules.transcripcion.modelos {{{','.join(NOMBRES_ADMITIDOS)}}}")
        return 2
    directorio = cargar_configuracion().ruta_modelos_whisper
    nombre = argumentos[0]
    if modelo_disponible(directorio, nombre):
        print(f"El modelo {nombre} ya está descargado en {ruta_modelo(directorio, nombre)}.")
        return 0
    print(f"Descargando {REPOSITORIO.format(nombre=nombre)} en {ruta_modelo(directorio, nombre)} ...")
    descargar(directorio, nombre)
    print(f"Modelo {nombre} listo.")
    return 0


if __name__ == "__main__":
    sys.exit(_principal(sys.argv[1:]))
