"""Evaluación de un candidato por el selector inteligente (D-104). Funciones puras: no leen la base ni cambian nada.

Cada criterio devuelve hallazgos: positivos, negativos, información que falta y notas. Un hallazgo pertenece a un
`grupo` (una circunstancia). Dentro de un grupo solo cuenta el hallazgo más fuerte, así una misma circunstancia no se
penaliza dos veces aunque aparezca en varias señales (por ejemplo "poco gameplay" y "el núcleo cae en un menú").

El índice orientativo es 50 más la suma de los grupos, limitado a 0-100 y redondeado a 5: sirve para ordenar, no es
una medida precisa. La categoría no sale solo del índice: también de la confianza y de si hay señales contradictorias.
La confianza dice cuánta evidencia hay, no si el clip es bueno.

Para añadir un criterio: escribir una función `(Entrada) -> list[Hallazgo]` y añadirla a `CRITERIOS`.
"""

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from app.modules.contexto_visual.clasificador import ETIQUETA_CATEGORIA

VERSION = "1.0.0"
CATEGORIAS = ("muy_prometedor", "prometedor", "requiere_revision", "poco_prometedor", "informacion_insuficiente")
ORDEN_CATEGORIA = {c: i for i, c in enumerate(CATEGORIAS)}

# Señales de la puntuación (desglose en puntos). Solo se agrupan; los valores los calcula el scoring sin cambios.
SENALES_AUDIO = ("contraste_audio", "salto_audio", "contraste_tras_silencio")
SENALES_IMAGEN = ("movimiento_relativo", "episodios_escena", "cambio_brillo")
PUNTOS_MINIMOS_IMAGEN = 2.0
FRACCION_AUDIO_DOMINANTE = 0.8
SPAN_CONCENTRADO_S = 8
DURACION_CORTA_MS = 10_000
DURACION_LARGA_MS = 60_000
PALABRAS_FIABLES_MINIMAS = 8


@dataclass(frozen=True)
class Hallazgo:
    tipo: str  # positivo | negativo | falta | nota
    grupo: str
    texto: str
    puntos: int = 0

    def a_dict(self) -> dict[str, Any]:
        return {"tipo": self.tipo, "grupo": self.grupo, "texto": self.texto, "puntos": self.puntos}


@dataclass
class Entrada:
    id: int
    puntuacion: float
    nivel: str | None
    puesto: int  # 1 = mejor puntuado de su generación
    total_generacion: int
    desglose: dict[str, float]
    segundos_evento: list[int]
    inicio_ms: int
    fin_ms: int
    nucleo: tuple[int, int]
    estado_revision: str
    # Relación con el contexto visual (D-103) o None si el video no está analizado.
    contexto: dict[str, Any] | None = None
    tiene_hud: bool = False
    # {"disponible", "palabras_fiables", "dudosa", "repeticiones"} o None sin transcripción.
    transcripcion: dict[str, Any] | None = None
    extra: dict[str, Any] = field(default_factory=dict)

    @property
    def duracion_ms(self) -> int:
        return self.fin_ms - self.inicio_ms


def _pct(valor: float) -> str:
    return f"{round(valor * 100)} %"


def _mmss(ms: int) -> str:
    s = ms // 1000
    return f"{s // 3600}:{s // 60 % 60:02d}:{s % 60:02d}" if s >= 3600 else f"{s // 60:02d}:{s % 60:02d}"


# --- Criterios ---------------------------------------------------------------------------------

def puntuacion(e: Entrada) -> list[Hallazgo]:
    salida = []
    fraccion = e.puesto / max(1, e.total_generacion)
    if fraccion <= 0.2:
        salida.append(Hallazgo("positivo", "puntuacion",
                               f"Está entre los mejor puntuados de su generación (puesto {e.puesto} de {e.total_generacion}).", 10))
    elif fraccion <= 0.5:
        salida.append(Hallazgo("positivo", "puntuacion",
                               f"Puntuación en la mitad alta de su generación (puesto {e.puesto} de {e.total_generacion}).", 5))
    return salida


def senales(e: Entrada) -> list[Hallazgo]:
    """El audio solo no prueba nada: suma cuando coincide con cambios en la imagen."""
    total = sum(max(0.0, v) for v in e.desglose.values()) or 1.0
    audio = sum(max(0.0, e.desglose.get(k, 0.0)) for k in SENALES_AUDIO)
    imagen = {k: e.desglose.get(k, 0.0) for k in SENALES_IMAGEN}
    imagen_activa = [k for k, v in imagen.items() if v >= PUNTOS_MINIMOS_IMAGEN]
    nombres = {"movimiento_relativo": "movimiento", "episodios_escena": "cambios de escena", "cambio_brillo": "cambio de brillo"}
    if audio > 0 and imagen_activa:
        return [Hallazgo("positivo", "senales",
                         "Coinciden un pico de audio y " + " y ".join(nombres[k] for k in imagen_activa) + " en la imagen.", 10)]
    if audio / total >= FRACCION_AUDIO_DOMINANTE:
        return [Hallazgo("nota", "senales",
                         f"La puntuación sale casi solo del audio ({_pct(audio / total)}): un volumen alto no prueba que haya acción.")]
    return []


def concentracion(e: Entrada) -> list[Hallazgo]:
    if len(e.segundos_evento) < 3:
        return []
    span = max(e.segundos_evento) - min(e.segundos_evento)
    if span <= SPAN_CONCENTRADO_S:
        return [Hallazgo("positivo", "concentracion",
                         f"La actividad se concentra en {span + 1} s ({_mmss(min(e.segundos_evento) * 1000)}–"
                         f"{_mmss((max(e.segundos_evento) + 1) * 1000)}).", 5)]
    return [Hallazgo("nota", "concentracion", f"La actividad está repartida en {span + 1} s: puede costar ver cuál es el momento.")]


FUERA_CLARO = ("menu", "negro")
AMBIGUOS = ("resultados", "transicion", "transporte", "desconocido", "espectador")


def _fraccion_en(intervalos: list[dict[str, Any]], categorias: tuple[str, ...], a: int, b: int) -> float | None:
    total = max(0, b - a)
    if total == 0:
        return None
    dentro = sum(max(0, min(b, i["fin_ms"]) - max(a, i["inicio_ms"])) for i in intervalos if i["categoria"] in categorias)
    return dentro / total


def contexto(e: Entrada) -> list[Hallazgo]:
    c = e.contexto
    if c is None:
        return [Hallazgo("falta", "contexto", "Sin análisis de contexto visual: no se pudo comprobar cuánto del clip es juego.")]
    if not e.tiene_hud:
        return [Hallazgo("falta", "contexto", "El video no muestra un HUD de juego: el contexto visual no ayuda a valorar el clip.")]
    salida: list[Hallazgo] = []
    duracion = max(1, e.duracion_ms)
    composicion = c.get("composicion_ms", {})
    fg = c["fraccion_gameplay"]
    # Solo penaliza lo que se reconoce con claridad como "fuera del juego" (menú y negro). Resultados o repetición
    # final, transición, transporte y desconocido son ambiguos: en Warzone, repeticiones de la baja final y combates
    # sin HUD marcados como interesantes por personas caían ahí. Lo ambiguo pide revisión, no resta.
    fuera = sum(composicion.get(k, 0) for k in FUERA_CLARO) / duracion
    ambiguo = sum(composicion.get(k, 0) for k in AMBIGUOS) / duracion
    # Grupo "gameplay": cuánto juego hay y si el núcleo del evento cae dentro. Es una sola circunstancia.
    if fg >= 0.85:
        salida.append(Hallazgo("positivo", "gameplay", f"El {_pct(fg)} del clip es gameplay.", 15))
    elif fg >= 0.6:
        salida.append(Hallazgo("positivo", "gameplay", f"La mayor parte del clip es gameplay ({_pct(fg)}).", 5))
    if fuera >= 0.7:
        salida.append(Hallazgo("negativo", "gameplay", f"El {_pct(fuera)} del clip es menú o pantalla negra.", -30))
    elif fuera >= 0.4:
        salida.append(Hallazgo("negativo", "gameplay", f"El {_pct(fuera)} del clip es menú o pantalla negra.", -10))
    else:
        nucleo = _fraccion_en(c.get("intervalos", []), FUERA_CLARO, max(e.nucleo[0], e.inicio_ms), min(e.nucleo[1], e.fin_ms))
        if nucleo is not None and nucleo >= 0.5:
            salida.append(Hallazgo("negativo", "gameplay",
                                   f"El núcleo del evento cae sobre todo en menú o pantalla negra ({_pct(nucleo)}).", -15))
    if ambiguo >= 0.4:
        partes = [ETIQUETA_CATEGORIA[k] for k in AMBIGUOS if composicion.get(k, 0) / duracion >= 0.1]
        ejemplo = " (por ejemplo, la repetición de una baja)" if composicion.get("resultados", 0) / duracion >= 0.1 else ""
        salida.append(Hallazgo("falta", "ambiguo",
                               f"El {_pct(ambiguo)} del clip es {' y '.join(partes) or 'contexto ambiguo'}: puede contener "
                               f"la acción{ejemplo}. Hay que verlo."))
    # Grupo "bordes": menú, negro o resultados al inicio o al final. Se arregla con el recorte sugerido.
    sugerencias = {s["lado"] for s in c.get("sugerencias", [])}
    for a in c.get("advertencias", []):
        if a["id"] in ("inicio_no_gameplay", "final_no_gameplay"):
            lado = "inicio" if a["id"] == "inicio_no_gameplay" else "fin"
            arreglo = " Hay un recorte sugerido para ese tramo." if lado in sugerencias else ""
            salida.append(Hallazgo("negativo", f"borde_{lado}", a["texto"] + arreglo, -5 if arreglo else -10))
            if "resultados o repetición" in a["texto"] and lado == "fin" and fg >= 0.6:
                salida.append(Hallazgo("nota", "resultados",
                                       "Termina en resultados o en la repetición final, pero la acción anterior se conserva; "
                                       "la repetición puede ser el mejor momento."))
        elif a["id"].startswith("interior_"):
            salida.append(Hallazgo("negativo", "interrupcion", a["texto"], -10))
    return salida


def duracion(e: Entrada) -> list[Hallazgo]:
    if e.duracion_ms < DURACION_CORTA_MS:
        return [Hallazgo("negativo", "duracion", f"Dura solo {e.duracion_ms // 1000} s: puede quedarse corto para publicarse.", -5)]
    if e.duracion_ms > DURACION_LARGA_MS:
        return [Hallazgo("negativo", "duracion", f"Dura {e.duracion_ms // 1000} s: largo para un video corto.", -5)]
    return []


def transcripcion(e: Entrada) -> list[Hallazgo]:
    t = e.transcripcion
    if t is None or not t.get("disponible"):
        return []
    if t.get("palabras_fiables", 0) >= PALABRAS_FIABLES_MINIMAS:
        return [Hallazgo("positivo", "habla", f"Hay {t['palabras_fiables']} palabras reconocidas con buena confianza.", 5)]
    if t.get("dudosa"):
        extra = " y con frases repetidas" if t.get("repeticiones") else ""
        return [Hallazgo("falta", "habla", f"El texto reconocido tiene poca confianza{extra}: no se usa como evidencia.")]
    return []


def revision(e: Entrada) -> list[Hallazgo]:
    if e.estado_revision == "aceptado":
        return [Hallazgo("positivo", "revision", "Está aceptado en la revisión.", 10)]
    if e.estado_revision == "descartado":
        return [Hallazgo("negativo", "revision", "Está descartado en la revisión.", -40)]
    return []


CRITERIOS: tuple[Callable[[Entrada], list[Hallazgo]], ...] = (
    puntuacion, senales, concentracion, contexto, duracion, transcripcion, revision,
)


# --- Combinación -------------------------------------------------------------------------------

def _confianza(e: Entrada) -> str:
    if e.contexto is None or not e.tiene_hud:
        fiable = e.transcripcion is not None and e.transcripcion.get("palabras_fiables", 0) >= PALABRAS_FIABLES_MINIMAS
        return "media" if fiable or e.estado_revision != "pendiente" else "baja"
    desconocido = e.contexto.get("composicion_ms", {}).get("desconocido", 0) / max(1, e.duracion_ms)
    if desconocido >= 0.5:
        return "baja"
    return "alta" if desconocido < 0.2 and e.contexto.get("confianza") != "baja" else "media"


def _por_grupo(hallazgos: list[Hallazgo]) -> dict[str, int]:
    """Aporte de cada grupo: el negativo más fuerte o, si no hay negativo, el positivo más fuerte."""
    grupos: dict[str, list[int]] = {}
    for h in hallazgos:
        if h.puntos:
            grupos.setdefault(h.grupo, []).append(h.puntos)
    return {g: (min(v) if min(v) < 0 else max(v)) for g, v in grupos.items()}


def _siguiente_paso(categoria: str, e: Entrada, hallazgos: list[Hallazgo]) -> str:
    if e.estado_revision == "descartado":
        return "Descartado en la revisión: no se incluye en la selección."
    sugerencias = (e.contexto or {}).get("sugerencias", [])
    if categoria == "informacion_insuficiente":
        return "Analice el contexto visual del video o revíselo a mano para poder valorarlo."
    if categoria == "poco_prometedor":
        return "Compruebe en la vista previa si hay algo aprovechable antes de dedicarle tiempo."
    if sugerencias:
        lados = " y ".join("el inicio" if s["lado"] == "inicio" else "el final" for s in sugerencias)
        return f"Revise {lados} sugerido{'s' if len(sugerencias) > 1 else ''} en el editor antes de exportar."
    if categoria == "requiere_revision":
        return "Véalo en la vista previa: las señales no coinciden."
    return "Revíselo y, si le convence, prepare su publicación."


def evaluar(e: Entrada) -> dict[str, Any]:
    hallazgos = [h for criterio in CRITERIOS for h in criterio(e)]
    aportes = _por_grupo(hallazgos)
    indice = max(0, min(100, 50 + sum(aportes.values())))
    indice = int(5 * round(indice / 5))
    confianza = _confianza(e)
    positivos = [h for h in hallazgos if h.tipo == "positivo"]
    negativos = [h for h in hallazgos if h.tipo == "negativo"]
    fuerte_negativo = any(v <= -30 for v in aportes.values())
    contradictorio = any(v >= 10 for v in aportes.values()) and any(v <= -10 for v in aportes.values())
    sin_evidencia = e.contexto is None and not any(h.grupo in ("habla", "revision") for h in positivos)

    if e.estado_revision == "descartado" or fuerte_negativo or indice < 40:
        categoria = "poco_prometedor"
    elif sin_evidencia or (confianza == "baja" and not positivos):
        categoria = "informacion_insuficiente"
    elif contradictorio or confianza == "baja" or indice < 55 or any(h.grupo == "ambiguo" for h in hallazgos):
        categoria = "requiere_revision"
    elif indice >= 75 and not any(v <= -10 for v in aportes.values()):
        categoria = "muy_prometedor"
    else:
        categoria = "prometedor"
    return {
        "version": VERSION,
        "categoria": categoria,
        "indice": indice,
        "confianza": confianza,
        "razones": [h.texto for h in positivos],
        "advertencias": [h.texto for h in negativos],
        "falta": [h.texto for h in hallazgos if h.tipo == "falta"],
        "notas": [h.texto for h in hallazgos if h.tipo == "nota"],
        "aportes": aportes,
        "siguiente_paso": _siguiente_paso(categoria, e, hallazgos),
    }
