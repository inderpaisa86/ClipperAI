"""Sugerencias de recorte calculadas con las señales ya guardadas (D-096).

Solo leen señales del análisis de audio y de video. No cambian el scoring, los perfiles ni los analizadores, y no
descartan candidatos. Cada sugerencia propone mover un solo extremo y cita la medida que la motiva, sin interpretar
el contenido de la imagen: "casi estático" es una medida de movimiento, no la detección de un menú. Nunca se
propone un corte que entre en la zona protegida: los segundos que puntúan el evento, con un segundo de margen. Si el
corte entra en el núcleo del evento (más amplio), la sugerencia lo avisa.
"""

import sqlite3
from dataclasses import dataclass
from typing import Any

from app.core.errores import NoEncontrado
from app.modules.ajustes import service as ajustes
from app.modules.analisis import service as analisis
from app.modules.candidates import service as candidatos
from app.modules.contexto_visual import service as contexto_visual

UMBRAL_NEGRO = 0.08
DURACION_MINIMA_NEGRO_MS = 2_000
# En Warzone2 el movimiento de un menú o una espera queda por debajo de 0,06 y el de una partida casi siempre por encima.
UMBRAL_QUIETO = 0.06
DURACION_MINIMA_QUIETO_MS = 4_000
DURACION_MINIMA_SILENCIO_MS = 3_000
MARGEN_SILENCIO_MS = 500
MARGEN_QUIETO_MS = 1_000
VENTANA_TRANSICION_MS = 12_000
UMBRAL_MOVIMIENTO_TRAS_TRANSICION = UMBRAL_QUIETO
MARGEN_ZONA_PROTEGIDA_MS = 1_000
SEPARACION_MINIMA_ENTRE_SUGERENCIAS_MS = 1_500
LIMITE_SENALES = analisis.LIMITE_MAXIMO_CONSULTA

LIMITACIONES = (
    {
        "id": "menus_por_minimapa",
        "motivo": (
            "La detección de menús por el minimapa del HUD no está integrada: exige analizar fotogramas y las "
            "señales guardadas no la permiten de forma fiable. Los tramos casi estáticos se reportan solo como "
            "falta de movimiento."
        ),
    },
)


@dataclass(frozen=True)
class Muestra:
    inicio_ms: int
    fin_ms: int
    valor: float


def _tramo_final(
    muestras: list[Muestra], fin_ms: int, ok, tolerancia_ms: int = 1_000
) -> tuple[int, float] | None:
    """Tramo contiguo que llega hasta el final del clip y cumple `ok`. Devuelve (inicio del tramo, peor valor)."""
    inicio_tramo: int | None = None
    peor = 0.0
    ultimo_inicio = fin_ms
    for m in reversed(muestras):
        if m.inicio_ms > fin_ms:
            continue
        if not ok(m.valor) or ultimo_inicio - m.fin_ms > tolerancia_ms:
            break
        inicio_tramo = m.inicio_ms
        peor = max(peor, m.valor)
        ultimo_inicio = m.inicio_ms
    if inicio_tramo is None:
        return None
    return inicio_tramo, peor


def _tramo_inicial(
    muestras: list[Muestra], inicio_ms: int, ok, tolerancia_ms: int = 1_000
) -> tuple[int, float] | None:
    """Tramo contiguo que parte del inicio del clip y cumple `ok`. Devuelve (fin del tramo, peor valor)."""
    fin_tramo: int | None = None
    peor = 0.0
    ultimo_fin = inicio_ms
    for m in muestras:
        if m.fin_ms < inicio_ms:
            continue
        if not ok(m.valor) or m.inicio_ms - ultimo_fin > tolerancia_ms:
            break
        fin_tramo = m.fin_ms
        peor = max(peor, m.valor)
        ultimo_fin = m.fin_ms
    if fin_tramo is None:
        return None
    return fin_tramo, peor


def _sugerencia(
    tipo: str, lado: str, inicio_ms: int, fin_ms: int, nuevo_inicio: int, nuevo_fin: int, titulo: str, motivo: str,
    senales: list[str],
) -> dict[str, Any]:
    ahorro = (nuevo_inicio - inicio_ms) if lado == "inicio" else (fin_ms - nuevo_fin)
    return {
        "id": f"{tipo}_{lado}",
        "tipo": tipo,
        "lado": lado,
        "titulo": titulo,
        "motivo": motivo,
        "senales": senales,
        "inicio_ms": nuevo_inicio,
        "fin_ms": nuevo_fin,
        "duracion_ms": nuevo_fin - nuevo_inicio,
        "ahorro_ms": ahorro,
    }


def _segundos(ms: int) -> str:
    return f"{ms / 1000:.1f}".replace(".", ",") + " s"


def calcular(
    inicio_ms: int,
    fin_ms: int,
    protegido: tuple[int, int],
    brillo: list[Muestra],
    movimiento: list[Muestra],
    silencios: list[Muestra],
    escenas: list[Muestra],
    duracion_minima_ms: int,
) -> list[dict[str, Any]]:
    """Función pura: sugerencias para el intervalo [inicio_ms, fin_ms]. Orden: negro, estático, transición, silencio."""
    protegido_inicio, protegido_fin = protegido
    candidatas: list[dict[str, Any]] = []

    def admisible(nuevo_inicio: int, nuevo_fin: int) -> bool:
        return (
            nuevo_inicio <= protegido_inicio
            and nuevo_fin >= protegido_fin
            and nuevo_fin - nuevo_inicio >= duracion_minima_ms
            and (nuevo_inicio, nuevo_fin) != (inicio_ms, fin_ms)
        )

    def negro_final() -> None:
        tramo = _tramo_final(brillo, fin_ms, lambda v: v < UMBRAL_NEGRO)
        if tramo is None or fin_ms - tramo[0] < DURACION_MINIMA_NEGRO_MS:
            return
        if admisible(inicio_ms, tramo[0]):
            candidatas.append(_sugerencia(
                "negro", "fin", inicio_ms, fin_ms, inicio_ms, tramo[0], "Quitar la pantalla negra del final",
                f"Los últimos {_segundos(fin_ms - tramo[0])} tienen brillo medio máximo de {tramo[1]:.2f}.",
                ["brillo"],
            ))

    def negro_inicio() -> None:
        tramo = _tramo_inicial(brillo, inicio_ms, lambda v: v < UMBRAL_NEGRO)
        if tramo is None or tramo[0] - inicio_ms < DURACION_MINIMA_NEGRO_MS:
            return
        if admisible(tramo[0], fin_ms):
            candidatas.append(_sugerencia(
                "negro", "inicio", inicio_ms, fin_ms, tramo[0], fin_ms, "Quitar la pantalla negra del inicio",
                f"Los primeros {_segundos(tramo[0] - inicio_ms)} tienen brillo medio máximo de {tramo[1]:.2f}.",
                ["brillo"],
            ))

    def quieto_final() -> None:
        tramo = _tramo_final(movimiento, fin_ms, lambda v: v < UMBRAL_QUIETO)
        if tramo is None or fin_ms - tramo[0] < DURACION_MINIMA_QUIETO_MS:
            return
        corte = tramo[0] + MARGEN_QUIETO_MS
        if admisible(inicio_ms, corte):
            candidatas.append(_sugerencia(
                "estatico", "fin", inicio_ms, fin_ms, inicio_ms, corte, "Acortar el tramo final casi estático",
                f"Los últimos {_segundos(fin_ms - tramo[0])} casi no tienen movimiento (máximo {tramo[1]:.3f}). "
                "Puede ser una pantalla de resultados o una espera.",
                ["movimiento"],
            ))

    def quieto_inicio() -> None:
        tramo = _tramo_inicial(movimiento, inicio_ms, lambda v: v < UMBRAL_QUIETO)
        if tramo is None or tramo[0] - inicio_ms < DURACION_MINIMA_QUIETO_MS:
            return
        corte = tramo[0] - MARGEN_QUIETO_MS
        if admisible(corte, fin_ms):
            candidatas.append(_sugerencia(
                "estatico", "inicio", inicio_ms, fin_ms, corte, fin_ms, "Acortar el tramo inicial casi estático",
                f"Los primeros {_segundos(tramo[0] - inicio_ms)} casi no tienen movimiento (máximo {tramo[1]:.3f}). "
                "Puede ser un menú, una pantalla de carga o una espera.",
                ["movimiento"],
            ))

    def transicion_final() -> None:
        for escena in reversed(escenas):
            if escena.fin_ms < fin_ms - VENTANA_TRANSICION_MS:
                break
            despues = [m for m in movimiento if m.inicio_ms >= escena.fin_ms - 500 and m.fin_ms <= fin_ms]
            if not despues or max(m.valor for m in despues) >= UMBRAL_MOVIMIENTO_TRAS_TRANSICION:
                continue
            if admisible(inicio_ms, escena.inicio_ms):
                candidatas.append(_sugerencia(
                    "transicion", "fin", inicio_ms, fin_ms, inicio_ms, escena.inicio_ms,
                    "Cortar antes de la transición final",
                    f"Hay un cambio de escena {_segundos(fin_ms - escena.inicio_ms)} antes del final y después "
                    "casi no hay movimiento.",
                    ["cambio_escena", "movimiento"],
                ))
                return

    def transicion_inicial() -> None:
        for escena in escenas:
            if escena.inicio_ms > inicio_ms + VENTANA_TRANSICION_MS:
                break
            antes = [m for m in movimiento if m.inicio_ms >= inicio_ms and m.fin_ms <= escena.inicio_ms + 500]
            if not antes or max(m.valor for m in antes) >= UMBRAL_MOVIMIENTO_TRAS_TRANSICION:
                continue
            if admisible(escena.fin_ms, fin_ms):
                candidatas.append(_sugerencia(
                    "transicion", "inicio", inicio_ms, fin_ms, escena.fin_ms, fin_ms,
                    "Empezar después de la transición inicial",
                    f"Hay un cambio de escena {_segundos(escena.fin_ms - inicio_ms)} después del inicio y antes "
                    "casi no hay movimiento.",
                    ["cambio_escena", "movimiento"],
                ))
                return

    def silencio_final() -> None:
        final = [s for s in silencios if s.fin_ms >= fin_ms - MARGEN_SILENCIO_MS and s.inicio_ms < fin_ms]
        if not final:
            return
        silencio = max(final, key=lambda s: s.fin_ms - s.inicio_ms)
        inicio_silencio = max(silencio.inicio_ms, inicio_ms)
        if fin_ms - inicio_silencio < DURACION_MINIMA_SILENCIO_MS:
            return
        corte = inicio_silencio + MARGEN_SILENCIO_MS
        if admisible(inicio_ms, corte):
            candidatas.append(_sugerencia(
                "silencio", "fin", inicio_ms, fin_ms, inicio_ms, corte, "Quitar el silencio final",
                f"Los últimos {_segundos(fin_ms - inicio_silencio)} están en silencio.", ["silencio"],
            ))

    def silencio_inicial() -> None:
        inicial = [s for s in silencios if s.inicio_ms <= inicio_ms + MARGEN_SILENCIO_MS and s.fin_ms > inicio_ms]
        if not inicial:
            return
        silencio = max(inicial, key=lambda s: s.fin_ms - s.inicio_ms)
        fin_silencio = min(silencio.fin_ms, fin_ms)
        if fin_silencio - inicio_ms < DURACION_MINIMA_SILENCIO_MS:
            return
        corte = fin_silencio - MARGEN_SILENCIO_MS
        if admisible(corte, fin_ms):
            candidatas.append(_sugerencia(
                "silencio", "inicio", inicio_ms, fin_ms, corte, fin_ms, "Quitar el silencio inicial",
                f"Los primeros {_segundos(fin_silencio - inicio_ms)} están en silencio.", ["silencio"],
            ))

    for detector in (
        negro_inicio, negro_final, quieto_inicio, quieto_final,
        transicion_inicial, transicion_final, silencio_inicial, silencio_final,
    ):
        detector()

    # Si dos sugerencias del mismo lado cortan casi en el mismo punto, queda la de mayor prioridad (orden de arriba).
    elegidas: list[dict[str, Any]] = []
    for sugerencia in candidatas:
        punto = sugerencia["inicio_ms"] if sugerencia["lado"] == "inicio" else sugerencia["fin_ms"]
        repetida = any(
            e["lado"] == sugerencia["lado"]
            and abs((e["inicio_ms"] if e["lado"] == "inicio" else e["fin_ms"]) - punto)
            < SEPARACION_MINIMA_ENTRE_SUGERENCIAS_MS
            for e in elegidas
        )
        if not repetida:
            elegidas.append(sugerencia)
    return elegidas


def _muestras(conexion: sqlite3.Connection, video_id: int, analizador: str, tipo: str, desde: int, hasta: int) -> list[Muestra]:
    try:
        senales = analisis.listar_senales(conexion, video_id, analizador, desde, hasta, LIMITE_SENALES, tipo)
    except NoEncontrado:
        return []
    return [Muestra(s.inicio_ms, s.fin_ms, s.valor) for s in senales]


def sugerir(conexion: sqlite3.Connection, candidato_id: int) -> dict[str, Any]:
    """Sugerencias para los límites vigentes del candidato, más lo que no se pudo calcular y por qué."""
    datos = candidatos.detalle_candidato(conexion, candidato_id)
    limites = ajustes.limites_vigentes(conexion, candidato_id)
    inicio_ms, fin_ms = limites["inicio_ms"], limites["fin_ms"]
    segundos = [int(s) * 1000 for s in (datos["segundos_evento"] or [])]
    if segundos:
        protegido_inicio = min(segundos) - MARGEN_ZONA_PROTEGIDA_MS
        protegido_fin = max(segundos) + 1000 + MARGEN_ZONA_PROTEGIDA_MS
    else:
        protegido_inicio, protegido_fin = datos["nucleo_inicio_ms"], datos["nucleo_fin_ms"]
    video_id = datos["video_id"]
    brillo = _muestras(conexion, video_id, "video", "brillo", inicio_ms, fin_ms)
    movimiento = _muestras(conexion, video_id, "video", "movimiento", inicio_ms, fin_ms)
    escenas = _muestras(conexion, video_id, "video", "cambio_escena", inicio_ms, fin_ms)
    silencios = _muestras(conexion, video_id, "audio", "silencio", inicio_ms, fin_ms)
    lista = calcular(
        inicio_ms, fin_ms, (protegido_inicio, protegido_fin), brillo, movimiento, silencios, escenas,
        ajustes.DURACION_MINIMA_MS,
    )
    for sugerencia in lista:
        sugerencia["entra_en_nucleo"] = (
            sugerencia["inicio_ms"] > datos["nucleo_inicio_ms"] or sugerencia["fin_ms"] < datos["nucleo_fin_ms"]
        )
    # Contexto visual (D-103): si el video está analizado, sus sugerencias van primero y sustituyen la limitación de
    # menús. Una sugerencia por señales que corta casi en el mismo punto y lado que una de contexto se omite.
    limitaciones = list(LIMITACIONES)
    relacion = contexto_visual.resumen_de_clips(conexion, video_id, [{**datos, "limites": limites}])
    if relacion is not None:
        de_contexto = relacion[candidato_id]["sugerencias"]
        lista = de_contexto + [
            s for s in lista
            if not any(
                c["lado"] == s["lado"]
                and abs((c["inicio_ms"] if c["lado"] == "inicio" else c["fin_ms"]) - (s["inicio_ms"] if s["lado"] == "inicio" else s["fin_ms"]))
                < SEPARACION_MINIMA_ENTRE_SUGERENCIAS_MS
                for c in de_contexto
            )
        ]
        limitaciones = [l for l in limitaciones if l["id"] != "menus_por_minimapa"] + [
            {"id": "contexto_visual", "motivo": m} for m in relacion[candidato_id]["sin_sugerencia"]
        ]
    return {
        "candidato_id": candidato_id,
        "inicio_ms": inicio_ms,
        "fin_ms": fin_ms,
        "zona_protegida": {"inicio_ms": protegido_inicio, "fin_ms": protegido_fin},
        "nucleo": {"inicio_ms": datos["nucleo_inicio_ms"], "fin_ms": datos["nucleo_fin_ms"]},
        "sugerencias": lista,
        "limitaciones": limitaciones,
        "contexto_visual_disponible": relacion is not None,
        "senales_de_video_disponibles": bool(brillo or movimiento),
    }
