"""Evaluación de un intervalo candidato: diversidad, puertas y puntuación (D-068). Funciones puras.

La puntuación es la del evento (D-072); las puertas se miden sobre el intervalo de salida.
Un intervalo se rechaza si no cumple la regla de diversidad (umbral superado en al menos
`diversidad.minimo_familias` familias activas), el nivel mínimo de audio o el máximo de silencio, si el perfil
lo define. El silencio nunca es obligatorio por defecto: su puerta viene desactivada (`null`) en los perfiles.
Un rechazo no elimina nada: el intervalo se guarda con su motivo para poder revisarlo.
"""

from dataclasses import dataclass

import numpy as np

from app.modules.scoring.caracteristicas import Caracteristicas
from app.modules.scoring.episodios import TIPO_ESCENA
from app.modules.scoring.puntuacion import (
    SEGUNDOS_EVENTO,
    desglose_evento,
    puntuacion_evento,
    puntuacion_por_segundo,
    segundos_del_evento,
)
from app.perfiles.modelo import Perfil

MOTIVO_DIVERSIDAD = "diversidad"
MOTIVO_NIVEL_AUDIO = "nivel_audio"
MOTIVO_SILENCIO = "silencio"


@dataclass(frozen=True)
class Evaluacion:
    inicio_s: int
    fin_s: int
    puntuacion: float  # Puntuación del evento (D-072), no la media del intervalo.
    desglose: dict[str, float]
    familias: dict[str, bool]
    motivos_rechazo: tuple[str, ...]
    nivel_audio_max_db: float | None
    silencio_fraccion: float
    escenas_inicio_s: tuple[int, ...]
    nucleo_inicio_s: int
    nucleo_fin_s: int
    segundos_evento: tuple[int, ...]

    @property
    def nucleo_corto(self) -> bool:
        return self.nucleo_fin_s - self.nucleo_inicio_s < SEGUNDOS_EVENTO


def evaluar(
    inicio_s: int,
    fin_s: int,
    caracteristicas: Caracteristicas,
    normalizadas: dict[str, np.ndarray],
    efectivos: dict[str, float],
    perfil: Perfil,
    nucleo: tuple[int, int] | None = None,
    curva: np.ndarray | None = None,
) -> Evaluacion:
    """Evalúa el intervalo de salida [inicio_s, fin_s). La puntuación es la del evento en `nucleo`.

    Sin `nucleo`, el evento es el intervalo completo. `curva` es la puntuación bruta por segundo; si falta,
    se calcula con `normalizadas` y `efectivos`.
    """
    if not 0 <= inicio_s < fin_s:
        raise ValueError("El intervalo debe ser no vacío y estar dentro del video.")
    a, b = inicio_s, fin_s
    nucleo_a, nucleo_b = nucleo if nucleo is not None else (a, b)
    if curva is None:
        curva = puntuacion_por_segundo(normalizadas, efectivos)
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

    segundos = segundos_del_evento(curva, nucleo_a, nucleo_b)
    desglose = desglose_evento(normalizadas, efectivos, segundos)
    escenas = tuple(
        episodio.inicio_s
        for episodio in caracteristicas.episodios
        if episodio.tipo == TIPO_ESCENA and a <= episodio.inicio_s < b
    )
    return Evaluacion(
        inicio_s=a,
        fin_s=b,
        puntuacion=puntuacion_evento(curva, segundos),
        desglose=desglose,
        familias=familias,
        motivos_rechazo=tuple(motivos),
        nivel_audio_max_db=nivel,
        silencio_fraccion=fraccion,
        escenas_inicio_s=escenas,
        nucleo_inicio_s=nucleo_a,
        nucleo_fin_s=nucleo_b,
        segundos_evento=segundos,
    )
