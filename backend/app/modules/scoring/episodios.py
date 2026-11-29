"""Agrupación de detecciones de cambio de escena en episodios (D-069). Funciones puras.

Las detecciones con separación menor o igual a `max_separacion_s` forman un episodio. Un episodio se cuenta
una sola vez, por su inicio. Si dura más de `max_duracion_s`, se clasifica como movimiento sostenido: no
suma en la característica de escena, pero su actividad sigue contando en el movimiento relativo.
Son hipótesis iniciales, no umbrales validados.
"""

from dataclasses import dataclass

TIPO_ESCENA = "escena"
TIPO_MOVIMIENTO_SOSTENIDO = "movimiento_sostenido"


@dataclass(frozen=True)
class Episodio:
    inicio_s: int
    fin_s: int  # Inclusivo: el último segundo que cubre el episodio.
    detecciones: int
    tipo: str


def agrupar_escenas(
    tiempos_ms: list[int] | tuple[int, ...], max_separacion_s: float, max_duracion_s: float
) -> list[Episodio]:
    if not tiempos_ms:
        return []
    tiempos = sorted(tiempos_ms)
    grupos: list[list[int]] = [[tiempos[0]]]
    for tiempo in tiempos[1:]:
        if (tiempo - grupos[-1][-1]) / 1000 <= max_separacion_s:
            grupos[-1].append(tiempo)
        else:
            grupos.append([tiempo])
    episodios = []
    for grupo in grupos:
        duracion_s = (grupo[-1] - grupo[0]) / 1000 + 1
        tipo = TIPO_MOVIMIENTO_SOSTENIDO if duracion_s > max_duracion_s else TIPO_ESCENA
        episodios.append(
            Episodio(
                inicio_s=grupo[0] // 1000,
                fin_s=grupo[-1] // 1000,
                detecciones=len(grupo),
                tipo=tipo,
            )
        )
    return episodios
