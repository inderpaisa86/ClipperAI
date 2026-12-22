"""Clasificador de contexto visual por reglas (D-103). Función pura: medidas por muestra -> intervalos de contexto.

Pasos:
1. Elegir la esquina del HUD: la que supera `hud_presente` en más muestras no negras. El video "tiene HUD" solo si esa
   fracción es alta y hay movimiento típico de juego. Así un podcast con una estantería detrás no se toma por un juego.
2. Etiquetar cada muestra: `negro`, `hud` (gameplay) o `sin_hud`.
3. Agrupar las muestras seguidas con la misma etiqueta en tramos. Cada tramo `sin_hud` se clasifica entero por sus
   estadísticas (duración, movimiento, brillo, bordes): menú, resultados, transporte, transición o desconocido.
4. Unir tramos vecinos de la misma categoría.

No se reconoce texto ni se usan modelos. `espectador` y `helicóptero` como tales no se distinguen con estas señales:
el espectador conserva el HUD (cuenta como gameplay) y el helicóptero se informa como `transporte` con confianza baja.
Sin HUD de juego en el video, todo lo que no es negro queda `desconocido`.
"""

from dataclasses import dataclass
from statistics import median
from typing import Any

from app.modules.contexto_visual.muestreo import Muestras
from app.modules.contexto_visual.parametros import VERSION_CLASIFICADOR, ZONAS_ESQUINA, Umbrales

CATEGORIAS = ("gameplay", "menu", "resultados", "espectador", "transicion", "negro", "transporte", "desconocido")
NO_GAMEPLAY = ("menu", "resultados", "espectador", "transicion", "negro", "transporte")
CONFIANZAS = ("baja", "media", "alta")
ETIQUETA_CATEGORIA = {
    "gameplay": "gameplay",
    "menu": "menú",
    # Con estas señales la pantalla de victoria y la repetición de la baja final (killcam) se ven iguales.
    "resultados": "resultados o repetición final",
    "espectador": "espectador o redespliegue",
    "transicion": "cinemática o transición",
    "negro": "pantalla negra",
    "transporte": "transporte o vista aérea",
    "desconocido": "contexto desconocido",
}


@dataclass(frozen=True)
class Intervalo:
    inicio_ms: int
    fin_ms: int
    categoria: str
    confianza: str
    senales: tuple[str, ...]

    @property
    def duracion_ms(self) -> int:
        return self.fin_ms - self.inicio_ms

    @property
    def incierto(self) -> bool:
        return self.categoria == "desconocido" or self.confianza == "baja"

    def a_dict(self) -> dict[str, Any]:
        return {
            "inicio_ms": self.inicio_ms,
            "fin_ms": self.fin_ms,
            "categoria": self.categoria,
            "confianza": self.confianza,
            "incierto": self.incierto,
            "senales": list(self.senales),
        }

    @classmethod
    def desde_dict(cls, datos: dict[str, Any]) -> "Intervalo":
        return cls(int(datos["inicio_ms"]), int(datos["fin_ms"]), datos["categoria"], datos["confianza"], tuple(datos["senales"]))


@dataclass(frozen=True)
class Resultado:
    version: str
    tiene_hud: bool
    zona_hud: str | None
    fraccion_hud: float
    intervalos: tuple[Intervalo, ...]

    def resumen(self) -> dict[str, Any]:
        total = sum(i.duracion_ms for i in self.intervalos) or 1
        por_categoria: dict[str, int] = {}
        for i in self.intervalos:
            por_categoria[i.categoria] = por_categoria.get(i.categoria, 0) + i.duracion_ms
        return {
            "version_clasificador": self.version,
            "tiene_hud": self.tiene_hud,
            "zona_hud": self.zona_hud,
            "fraccion_hud": round(self.fraccion_hud, 3),
            "intervalos": len(self.intervalos),
            "duracion_ms_por_categoria": por_categoria,
            "fraccion_por_categoria": {k: round(v / total, 3) for k, v in por_categoria.items()},
        }


def _num(valor: float) -> str:
    return f"{valor:.2f}".replace(".", ",")


def _es_negro(m: Muestras, i: int, u: Umbrales) -> bool:
    return m.brillo[i] < u.brillo_negro and m.desviacion[i] < u.desviacion_negra


def elegir_zona_hud(m: Muestras, u: Umbrales) -> tuple[str | None, float, bool]:
    """(esquina con más HUD, fracción de muestras no negras con HUD en ella, si el video tiene HUD de juego)."""
    utiles = [i for i in range(len(m)) if not _es_negro(m, i, u)]
    if not utiles:
        return None, 0.0, False
    mejor, fraccion = None, 0.0
    for zona in ZONAS_ESQUINA:
        f = sum(1 for i in utiles if m.esquinas[zona][i] >= u.hud_presente) / len(utiles)
        if f > fraccion:
            mejor, fraccion = zona, f
    if mejor is None:
        return None, 0.0, False
    con_hud = [i for i in utiles if m.esquinas[mejor][i] >= u.hud_presente]
    movimiento = sum(m.movimiento[i] for i in con_hud) / len(con_hud) if con_hud else 0.0
    return mejor, fraccion, fraccion >= u.fraccion_hud_video and movimiento >= u.movimiento_medio_juego


def _tramos(etiquetas: list[str]) -> list[tuple[int, int, str]]:
    """(primera posición, última posición + 1, etiqueta) de cada racha."""
    salida: list[tuple[int, int, str]] = []
    inicio = 0
    for i in range(1, len(etiquetas) + 1):
        if i == len(etiquetas) or etiquetas[i] != etiquetas[inicio]:
            salida.append((inicio, i, etiquetas[inicio]))
            inicio = i
    return salida


def _racha_estatica_ms(m: Muestras, a: int, b: int, u: Umbrales) -> int:
    """Duración de la racha más larga de movimiento casi nulo dentro del tramo."""
    mejor = actual = 0
    for i in range(a, b):
        actual = actual + 1 if m.movimiento[i] < u.movimiento_estatico else 0
        mejor = max(mejor, actual)
    return mejor * m.paso_ms


def _clasificar_sin_hud(m: Muestras, a: int, b: int, zona: str, u: Umbrales, siguiente: str | None) -> tuple[str, str, list[str]]:
    duracion = (b - a) * m.paso_ms
    hud = median(m.esquinas[zona][a:b])
    mov = median(m.movimiento[a:b])
    brillo = median(m.brillo[a:b])
    centro = median(m.centro[a:b])
    estatico = _racha_estatica_ms(m, a, b, u)
    senales = [f"HUD ausente (bordes {_num(hud)})", f"movimiento {_num(mov)}", f"brillo {_num(brillo)}"]
    if estatico >= u.duracion_estatico_ms and estatico * 2 >= duracion:
        return "menu", "alta", senales + [f"imagen casi fija durante {estatico // 1000} s"]
    if u.hud_ausente <= hud < u.hud_presente and duracion >= u.duracion_menu_ms:
        return "menu", "media", senales + ["interfaz en la esquina del HUD sin minimapa"]
    if hud < u.hud_ausente and brillo < u.brillo_maximo_resultados and duracion >= u.duracion_resultados_ms:
        confianza = "media" if siguiente == "negro" else "baja"
        extra = ["termina en pantalla negra"] if siguiente == "negro" else []
        return "resultados", confianza, senales + ["pantalla oscura sin HUD tras el juego"] + extra
    if brillo >= u.brillo_minimo_transporte and centro >= u.bordes_centro_transporte and duracion >= u.duracion_transporte_ms:
        return "transporte", "baja", senales + [f"vista clara con detalle central (bordes {_num(centro)})"]
    if duracion >= u.duracion_transicion_ms:
        return "transicion", "baja", senales + [f"{duracion // 1000} s sin HUD"]
    return "desconocido", "baja", senales + ["pérdida breve del HUD"]


def clasificar(m: Muestras, u: Umbrales) -> Resultado:
    if len(m) == 0:
        return Resultado(VERSION_CLASIFICADOR, False, None, 0.0, ())
    zona, fraccion, tiene_hud = elegir_zona_hud(m, u)
    etiquetas = []
    for i in range(len(m)):
        if _es_negro(m, i, u):
            etiquetas.append("negro")
        elif tiene_hud and zona is not None and m.esquinas[zona][i] >= u.hud_presente:
            etiquetas.append("hud")
        else:
            etiquetas.append("sin_hud")

    tramos = _tramos(etiquetas)
    crudos: list[Intervalo] = []
    for indice, (a, b, etiqueta) in enumerate(tramos):
        inicio = m.tiempo(a)
        fin = m.tiempo(b - 1) + m.paso_ms
        if etiqueta == "negro":
            crudos.append(Intervalo(inicio, fin, "negro", "alta", (f"brillo {_num(max(m.brillo[a:b]))} o menos",)))
        elif etiqueta == "hud":
            hud = median(m.esquinas[zona][a:b])
            confianza = "alta" if hud >= u.hud_claro and b - a >= 3 else "media"
            crudos.append(Intervalo(inicio, fin, "gameplay", confianza, (f"HUD presente (bordes {_num(hud)})",)))
        elif not tiene_hud:
            crudos.append(Intervalo(inicio, fin, "desconocido", "baja", ("el video no muestra un HUD de juego persistente",)))
        else:
            siguiente = tramos[indice + 1][2] if indice + 1 < len(tramos) else None
            categoria, confianza, senales = _clasificar_sin_hud(m, a, b, zona, u, siguiente)
            crudos.append(Intervalo(inicio, fin, categoria, confianza, tuple(senales)))
    return Resultado(VERSION_CLASIFICADOR, tiene_hud, zona, fraccion, tuple(_unir(crudos)))


def _unir(intervalos: list[Intervalo]) -> list[Intervalo]:
    """Une intervalos contiguos de la misma categoría. La confianza resultante es la menor de los dos."""
    salida: list[Intervalo] = []
    for i in intervalos:
        if salida and salida[-1].categoria == i.categoria and salida[-1].fin_ms >= i.inicio_ms:
            previo = salida[-1]
            confianza = CONFIANZAS[min(CONFIANZAS.index(previo.confianza), CONFIANZAS.index(i.confianza))]
            senales = previo.senales if previo.duracion_ms >= i.duracion_ms else i.senales
            salida[-1] = Intervalo(previo.inicio_ms, i.fin_ms, i.categoria, confianza, senales)
        else:
            salida.append(i)
    return salida
