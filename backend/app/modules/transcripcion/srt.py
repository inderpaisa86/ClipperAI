"""Generación de subtítulos SRT (D-085). Funciones puras, sin E/S.

Dos caminos:
- Con palabras y tiempos por palabra (lo normal con `word_timestamps`): las palabras se agrupan en bloques. Un bloque
  se cierra al superar 72 caracteres, 7 s o pausa de 1,5 s entre palabras. Los tiempos son los de las palabras.
- Solo con segmentos (respaldo): el texto largo se parte por palabras y el tiempo se reparte por caracteres. Es una
  aproximación, porque no hay tiempos por palabra.

Reglas comunes: cada bloque tiene como máximo dos líneas de 42 caracteres. Los bloques no se solapan; un solape se
corrige desplazando el inicio y se cuenta. Los bloques vacíos se descartan. La salida es UTF-8 con saltos LF.
"""

import textwrap
from collections.abc import Iterable
from dataclasses import dataclass, field

LIMITE_LINEA = 42
# Por debajo de 2 × 42 para que el ajuste de palabras no genere una tercera línea.
LIMITE_TEXTO = 72
LIMITE_DURACION_MS = 7000
PAUSA_MAXIMA_MS = 1500
DURACION_MINIMA_MS = 200


@dataclass(frozen=True)
class Bloque:
    inicio_ms: int
    fin_ms: int
    texto: str


@dataclass
class Estadisticas:
    bloques: int = 0
    divididos: int = 0
    solapes_corregidos: int = 0
    vacios_descartados: int = 0
    avisos: list[str] = field(default_factory=list)


def marca(ms: int) -> str:
    ms = max(0, int(ms))
    horas, resto = divmod(ms, 3_600_000)
    minutos, resto = divmod(resto, 60_000)
    segundos, milisegundos = divmod(resto, 1000)
    return f"{horas:02d}:{minutos:02d}:{segundos:02d},{milisegundos:03d}"


def _partir(texto: str, duracion_ms: int) -> list[tuple[str, int]]:
    """Agrupa palabras completas sin superar LIMITE_TEXTO. La duración se reparte en proporción a los caracteres.

    Una palabra más larga que el límite se deja en un fragmento propio. Un texto que ya cabe se devuelve entero.
    """
    grupos: list[str] = []
    actual: list[str] = []
    for palabra in texto.split():
        candidato = " ".join(actual + [palabra])
        if actual and len(candidato) > LIMITE_TEXTO:
            grupos.append(" ".join(actual))
            actual = [palabra]
        else:
            actual.append(palabra)
    if actual:
        grupos.append(" ".join(actual))
    if len(grupos) <= 1:
        return [(texto, duracion_ms)]
    total = sum(len(g) for g in grupos)
    salida: list[tuple[str, int]] = []
    acumulado = 0
    asignado = 0
    for grupo in grupos:
        acumulado += len(grupo)
        hasta = round(duracion_ms * acumulado / total)
        salida.append((grupo, hasta - asignado))
        asignado = hasta
    return salida


def _sin_solapes(crudos: list[Bloque], estadisticas: Estadisticas) -> list[Bloque]:
    bloques: list[Bloque] = []
    ultimo_fin = 0
    for bloque in crudos:
        inicio = max(bloque.inicio_ms, ultimo_fin)
        if inicio != bloque.inicio_ms:
            estadisticas.solapes_corregidos += 1
        fin = max(bloque.fin_ms, inicio + DURACION_MINIMA_MS)
        bloques.append(Bloque(inicio, fin, bloque.texto))
        ultimo_fin = fin
    estadisticas.bloques = len(bloques)
    return bloques


def agrupar_palabras(palabras: Iterable[tuple[int, int, str]]) -> list[Bloque]:
    """Agrupa palabras (inicio_ms, fin_ms, texto) en bloques de subtítulo con tiempos reales."""
    bloques: list[Bloque] = []
    actual: list[tuple[int, int, str]] = []

    def cerrar() -> None:
        texto = " ".join(t for _, _, t in actual)
        bloques.append(Bloque(actual[0][0], actual[-1][1], texto))

    for inicio, fin, texto in palabras:
        texto = texto.strip()
        if not texto:
            continue
        if actual:
            candidato = " ".join([t for _, _, t in actual] + [texto])
            duracion = fin - actual[0][0]
            pausa = inicio - actual[-1][1]
            if len(candidato) > LIMITE_TEXTO or duracion > LIMITE_DURACION_MS or pausa > PAUSA_MAXIMA_MS:
                cerrar()
                actual = []
        actual.append((inicio, fin, texto))
    if actual:
        cerrar()
    return bloques


def construir_desde_palabras(palabras: Iterable[tuple[int, int, str]]) -> tuple[list[Bloque], Estadisticas]:
    estadisticas = Estadisticas()
    return _sin_solapes(agrupar_palabras(palabras), estadisticas), estadisticas


def construir(segmentos: Iterable[tuple[int, int, str]]) -> tuple[list[Bloque], Estadisticas]:
    """Camino de respaldo: convierte segmentos (inicio_ms, fin_ms, texto) en bloques sin solapes."""
    estadisticas = Estadisticas()
    crudos: list[Bloque] = []
    for inicio, fin, texto in segmentos:
        limpio = " ".join(texto.split())
        if not limpio:
            estadisticas.vacios_descartados += 1
            continue
        duracion = max(0, fin - inicio)
        if len(limpio) > LIMITE_TEXTO or duracion > LIMITE_DURACION_MS:
            partes = _partir(limpio, duracion)
            if len(partes) > 1:
                estadisticas.divididos += 1
            cursor = inicio
            for fragmento, dur in partes:
                crudos.append(Bloque(cursor, cursor + dur, fragmento))
                cursor += dur
        else:
            crudos.append(Bloque(inicio, fin, limpio))
    return _sin_solapes(crudos, estadisticas), estadisticas


def formatear(bloques: list[Bloque]) -> str:
    """SRT completo. Cada bloque tiene índice, marca de inicio y fin, y hasta dos líneas de texto."""
    partes: list[str] = []
    for indice, bloque in enumerate(bloques, start=1):
        lineas = textwrap.wrap(bloque.texto, width=LIMITE_LINEA) or [bloque.texto]
        partes.append(f"{indice}\n{marca(bloque.inicio_ms)} --> {marca(bloque.fin_ms)}\n" + "\n".join(lineas) + "\n")
    return "\n".join(partes)


def recortar_al_intervalo(
    elementos: Iterable[tuple[int, int, str]], inicio_ms: int, fin_ms: int
) -> list[tuple[int, int, str]]:
    """Elementos (inicio_ms, fin_ms, texto) del video que pertenecen a [inicio_ms, fin_ms), con tiempos relativos.

    Pertenencia por punto medio: cada segmento o palabra cae en un solo intervalo, aunque cruce un límite. Los tiempos
    se recortan a [0, fin_ms - inicio_ms] para que el SRT del clip empiece en cero.
    """
    salida: list[tuple[int, int, str]] = []
    for inicio, fin, texto in elementos:
        punto_medio = (inicio + fin) / 2
        if not inicio_ms <= punto_medio < fin_ms:
            continue
        relativo_inicio = max(inicio, inicio_ms) - inicio_ms
        relativo_fin = max(min(fin, fin_ms) - inicio_ms, relativo_inicio)
        salida.append((relativo_inicio, relativo_fin, texto))
    return salida
