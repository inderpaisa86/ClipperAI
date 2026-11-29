"""Evaluación de un intervalo candidato: diversidad, puertas y puntuación (D-068). Funciones puras.

Un intervalo se rechaza si no cumple la regla de diversidad (umbral superado en al menos
`diversidad.minimo_familias` familias activas), el nivel mínimo de audio o el máximo de silencio, si el perfil
lo define. El silencio nunca es obligatorio por defecto: su puerta viene desactivada (`null`) en los perfiles.
Un rechazo no elimina nada: el intervalo se guarda con su motivo para poder revisarlo.
"""

from dataclasses import dataclass

import numpy as np

from app.modules.scoring.caracteristicas import Caracteristicas
from app.modules.scoring.episodios import TIPO_ESCENA
from app.modules.scoring.puntuacion import desglose_intervalo
from app.perfiles.modelo import Perfil

MOTIVO_DIVERSIDAD = "diversidad"
MOTIVO_NIVEL_AUDIO = "nivel_audio"
MOTIVO_SILENCIO = "silencio"


@dataclass(frozen=True)
class Evaluacion:
    inicio_s: int
    fin_s: int
    puntuacion: float
    desglose: dict[str, float]
    familias: dict[str, bool]
    motivos_rechazo: tuple[str, ...]
    nivel_audio_max_db: float | None
    silencio_fraccion: float
    escenas_inicio_s: tuple[int, ...]


def evaluar(
    inicio_s: int,
    fin_s: int,
    caracteristicas: Caracteristicas,
    normalizadas: dict[str, np.ndarray],
    efectivos: dict[str, float],
    perfil: Perfil,
) -> Evaluacion:
    if not 0 <= inicio_s < fin_s:
        raise ValueError("El intervalo debe ser no vacío y estar dentro del video.")
    a, b = inicio_s, fin_s
    crudas = caracteristicas.crudas

    familias = {"audio": bool(crudas["contraste_audio"][a:b].max() >= perfil.puertas.contraste_audio_minimo_db)}
    if perfil.puertas.movimiento_relativo_minimo is not None:
        familias["movimiento"] = bool(
            crudas["movimiento_relativo"][a:b].max() >= perfil.puertas.movimiento_relativo_minimo
        )
    if perfil.pesos.episodios_escena > 0:
        familias["escena"] = bool(caracteristicas.escena_cubierta[a:b].any())

    motivos: list[str] = []
    if sum(familias.values()) < perfil.diversidad.minimo_familias:
        motivos.append(MOTIVO_DIVERSIDAD)

    audio = caracteristicas.audio_db[a:b]
    finitos = audio[np.isfinite(audio)]
    nivel = float(finitos.max()) if finitos.size else None
    if nivel is None or nivel < perfil.puertas.nivel_audio_minimo_dbfs:
        motivos.append(MOTIVO_NIVEL_AUDIO)

    fraccion = float(caracteristicas.silencio_cobertura[a:b].mean())
    maximo = perfil.puertas.fraccion_silencio_maxima
    if maximo is not None and fraccion > maximo:
        motivos.append(MOTIVO_SILENCIO)

    desglose = desglose_intervalo(normalizadas, efectivos, a, b)
    escenas = tuple(
        episodio.inicio_s
        for episodio in caracteristicas.episodios
        if episodio.tipo == TIPO_ESCENA and a <= episodio.inicio_s < b
    )
    return Evaluacion(
        inicio_s=a,
        fin_s=b,
        puntuacion=float(sum(desglose.values())),
        desglose=desglose,
        familias=familias,
        motivos_rechazo=tuple(motivos),
        nivel_audio_max_db=nivel,
        silencio_fraccion=fraccion,
        escenas_inicio_s=escenas,
    )
