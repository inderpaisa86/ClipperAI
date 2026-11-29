"""Modelo de perfil de análisis (D-067).

Un perfil es un archivo JSON validado con este modelo. La validación es estricta: un campo desconocido, un
peso negativo o una combinación imposible es un error. El motor no contiene reglas de ningún juego: todo lo
específico va en pesos, puertas, episodios y palabras clave del perfil.
"""

import hashlib
import json
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

PATRON_ID = r"^[a-z][a-z0-9_]{0,31}$"
PATRON_VERSION = r"^\d+\.\d+\.\d+$"

# Características del scoring (sección 3 del diseño). Las dos últimas dependen de la transcripción (hito C).
CARACTERISTICAS = (
    "contraste_audio",
    "salto_audio",
    "movimiento_relativo",
    "episodios_escena",
    "cambio_brillo",
    "contraste_tras_silencio",
    "densidad_habla",
    "palabras_clave",
)
CARACTERISTICAS_SIN_TRANSCRIPCION = ("densidad_habla", "palabras_clave")


class _Estricto(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class DuracionClip(_Estricto):
    minima_s: float = Field(gt=0)
    objetivo_s: float = Field(gt=0)
    maxima_s: float = Field(gt=0)

    @model_validator(mode="after")
    def _orden(self) -> "DuracionClip":
        if not self.minima_s <= self.objetivo_s <= self.maxima_s:
            raise ValueError("debe cumplirse minima_s <= objetivo_s <= maxima_s")
        return self


class Contexto(_Estricto):
    antes_s: float = Field(ge=0)
    despues_s: float = Field(ge=0)


class Pesos(_Estricto):
    contraste_audio: float = Field(ge=0)
    salto_audio: float = Field(ge=0)
    movimiento_relativo: float = Field(ge=0)
    episodios_escena: float = Field(ge=0)
    cambio_brillo: float = Field(ge=0)
    contraste_tras_silencio: float = Field(ge=0)
    densidad_habla: float = Field(ge=0)
    palabras_clave: float = Field(ge=0)

    @model_validator(mode="after")
    def _suma(self) -> "Pesos":
        if sum(getattr(self, k) for k in CARACTERISTICAS) <= 0:
            raise ValueError("la suma de los pesos debe ser mayor que 0")
        return self


class Puertas(_Estricto):
    """Umbrales de actividad. `null` desactiva una familia (movimiento) o una puerta (silencio)."""

    contraste_audio_minimo_db: float = Field(ge=0)
    movimiento_relativo_minimo: float | None = Field(default=None, ge=0)
    nivel_audio_minimo_dbfs: float = Field(ge=-90, le=0)
    fraccion_silencio_maxima: float | None = Field(default=None, ge=0, le=1)


class Diversidad(_Estricto):
    """Regla de diversidad (D-068): un pico necesita umbral cumplido en al menos este número de familias."""

    minimo_familias: int = Field(ge=1, le=3)


class Episodios(_Estricto):
    """Agrupación de detecciones de escena (D-069). Hipótesis inicial, no un umbral validado."""

    max_separacion_s: float = Field(default=4.0, gt=0)
    max_duracion_s: float = Field(default=10.0, gt=0)


class Niveles(_Estricto):
    alta: float = Field(ge=0, le=100)
    media: float = Field(ge=0, le=100)

    @model_validator(mode="after")
    def _orden(self) -> "Niveles":
        if self.media > self.alta:
            raise ValueError("media no puede ser mayor que alta")
        return self


class Perfil(_Estricto):
    schema_version: Literal[1]
    id: str = Field(pattern=PATRON_ID)
    version: str = Field(pattern=PATRON_VERSION)
    nombre: str = Field(min_length=1, max_length=80)
    descripcion: str = Field(min_length=1, max_length=1200)
    duracion_clip: DuracionClip
    contexto: Contexto
    maximo_candidatos: int = Field(ge=1, le=20)
    separacion_minima_s: float = Field(ge=0)
    umbral_minimo: float = Field(ge=0, le=100)
    pesos: Pesos
    puertas: Puertas
    diversidad: Diversidad
    episodios: Episodios = Field(default_factory=Episodios)
    niveles: Niveles
    palabras_clave: list[str] = Field(default_factory=list, max_length=200)

    @model_validator(mode="after")
    def _familias(self) -> "Perfil":
        activas = self.familias_activas()
        if self.diversidad.minimo_familias > len(activas):
            raise ValueError(
                f"diversidad.minimo_familias ({self.diversidad.minimo_familias}) supera las familias activas "
                f"({', '.join(activas)})"
            )
        return self

    def familias_activas(self) -> list[str]:
        """Audio siempre; movimiento si tiene umbral; escena si su peso es mayor que 0."""
        familias = ["audio"]
        if self.puertas.movimiento_relativo_minimo is not None:
            familias.append("movimiento")
        if self.pesos.episodios_escena > 0:
            familias.append("escena")
        return familias


def canonico(datos: Any) -> str:
    """JSON canónico: claves ordenadas, sin espacios. Mismos datos, mismo texto."""
    return json.dumps(datos, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def hash_configuracion(perfil: Perfil) -> str:
    """SHA-256 del contenido completo del perfil. Cambiar cualquier valor cambia el hash."""
    return hashlib.sha256(canonico(perfil.model_dump(mode="json")).encode("utf-8")).hexdigest()
