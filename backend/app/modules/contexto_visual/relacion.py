"""Relación entre el contexto visual y un candidato (D-103). Funciones puras: no leen la base ni cambian nada.

Para los límites vigentes del clip calcula la composición por contexto, el contexto predominante, advertencias en
lenguaje llano y sugerencias de recorte. Las sugerencias son conservadoras:
- Solo recortan tramos no gameplay pegados al inicio o al final del clip (nunca abren huecos en medio).
- Nunca entran en la zona protegida (segundos clave del evento con margen), igual que las sugerencias de D-096.
- Solo se proponen con confianza media o alta; la pantalla de resultados se propone con su confianza tal cual.
- Nunca se aplican solas: el editor las muestra y la persona decide.
"""

from typing import Any

from app.modules.contexto_visual.clasificador import ETIQUETA_CATEGORIA, NO_GAMEPLAY, Intervalo

DURACION_MINIMA_ADVERTENCIA_MS = 2_000
DURACION_TRANSICION_LARGA_MS = 6_000
FRACCION_DESCONOCIDA_ALTA = 0.5
FRACCION_GAMEPLAY_BAJA = 0.5
# Tramos recortables al borde del clip y confianza mínima para proponer el recorte.
RECORTABLES = ("negro", "menu", "resultados", "transporte", "transicion")
CONFIANZA_MINIMA_RECORTE = {"negro": "media", "menu": "media", "resultados": "baja", "transporte": "media", "transicion": "media"}
ORDEN_CONFIANZA = ("baja", "media", "alta")
# Un `desconocido` de menos de 3 s pegado a un tramo no gameplay (p. ej. el parpadeo entre negro y menú) no corta el borde.
DESCONOCIDO_TOLERADO_MS = 3_000


def _seg(ms: int) -> str:
    return f"{round(ms / 1000)} s"


def recortar(intervalos: list[Intervalo], inicio_ms: int, fin_ms: int) -> list[Intervalo]:
    """Intervalos dentro de [inicio_ms, fin_ms), recortados a esos límites."""
    salida = []
    for i in intervalos:
        a, b = max(i.inicio_ms, inicio_ms), min(i.fin_ms, fin_ms)
        if b > a:
            salida.append(Intervalo(a, b, i.categoria, i.confianza, i.senales))
    return salida


def _borde(tramos: list[Intervalo], desde_inicio: bool) -> list[Intervalo]:
    """Tramos no gameplay consecutivos pegados a un borde del clip, en orden desde ese borde."""
    salida = []
    for t in (tramos if desde_inicio else list(reversed(tramos))):
        if t.categoria in NO_GAMEPLAY or (t.categoria == "desconocido" and t.duracion_ms < DESCONOCIDO_TOLERADO_MS):
            salida.append(t)
        else:
            break
    while salida and salida[-1].categoria == "desconocido":  # No se recorta lo que no se sabe qué es.
        salida.pop()
    return salida


def _confianza_minima(tramos: list[Intervalo]) -> str:
    return ORDEN_CONFIANZA[min(ORDEN_CONFIANZA.index(t.confianza) for t in tramos)]


def _nombres(tramos: list[Intervalo]) -> str:
    vistos: list[str] = []
    for t in tramos:
        nombre = ETIQUETA_CATEGORIA[t.categoria]
        if t.categoria != "desconocido" and nombre not in vistos:
            vistos.append(nombre)
    if not vistos:
        return "tramos sin contexto claro"
    return vistos[0] if len(vistos) == 1 else ", ".join(vistos[:-1]) + " y " + vistos[-1]


def _recortable(tramos: list[Intervalo]) -> bool:
    principales = [t for t in tramos if t.categoria != "desconocido"]
    return bool(principales) and all(
        t.categoria in RECORTABLES
        and ORDEN_CONFIANZA.index(t.confianza) >= ORDEN_CONFIANZA.index(CONFIANZA_MINIMA_RECORTE[t.categoria])
        for t in principales
    )


def analizar_candidato(
    intervalos: list[Intervalo],
    inicio_ms: int,
    fin_ms: int,
    protegido: tuple[int, int],
    nucleo: tuple[int, int],
    duracion_minima_ms: int,
    tiene_hud: bool,
) -> dict[str, Any]:
    tramos = recortar(intervalos, inicio_ms, fin_ms)
    duracion = max(1, fin_ms - inicio_ms)
    composicion: dict[str, int] = {}
    for t in tramos:
        composicion[t.categoria] = composicion.get(t.categoria, 0) + t.duracion_ms
    cubierto = sum(composicion.values())
    if cubierto < duracion:
        composicion["desconocido"] = composicion.get("desconocido", 0) + duracion - cubierto
    predominante = max(composicion, key=lambda k: composicion[k]) if composicion else "desconocido"
    fraccion_gameplay = composicion.get("gameplay", 0) / duracion

    advertencias: list[dict[str, Any]] = []
    sugerencias: list[dict[str, Any]] = []
    motivos_sin_sugerencia: list[str] = []

    inicio_borde = _borde(tramos, True)
    fin_borde = _borde(tramos, False)
    largo_inicio = sum(t.duracion_ms for t in inicio_borde)
    largo_fin = sum(t.duracion_ms for t in fin_borde)
    if largo_inicio >= DURACION_MINIMA_ADVERTENCIA_MS and largo_inicio < duracion:
        advertencias.append({
            "id": "inicio_no_gameplay",
            "texto": f"Contiene aproximadamente {_seg(largo_inicio)} de {_nombres(inicio_borde)} al inicio.",
            "confianza": _confianza_minima(inicio_borde),
        })
    if largo_fin >= DURACION_MINIMA_ADVERTENCIA_MS and largo_fin < duracion:
        advertencias.append({
            "id": "final_no_gameplay",
            "texto": f"El final incluye {_nombres(fin_borde)} ({_seg(largo_fin)}).",
            "confianza": _confianza_minima(fin_borde),
        })
    bordes = {id(t) for t in inicio_borde + fin_borde}
    largos = [t for t in tramos if id(t) not in bordes and t.categoria in NO_GAMEPLAY and t.duracion_ms >= DURACION_TRANSICION_LARGA_MS]
    for t in largos:
        advertencias.append({
            "id": f"interior_{t.categoria}_{t.inicio_ms}",
            "texto": f"El candidato contiene un tramo largo de {ETIQUETA_CATEGORIA[t.categoria]} en medio ({_seg(t.duracion_ms)}).",
            "confianza": t.confianza,
        })
    if tiene_hud and predominante != "gameplay" and fraccion_gameplay < FRACCION_GAMEPLAY_BAJA and largo_inicio < duracion:
        advertencias.append({
            "id": "poco_gameplay",
            "texto": f"Solo el {round(fraccion_gameplay * 100)} % del clip es gameplay; predomina {ETIQUETA_CATEGORIA[predominante]}.",
            "confianza": "media",
        })
    if tiene_hud and largo_inicio >= duracion:
        advertencias.append({
            "id": "sin_gameplay",
            "texto": f"El clip completo parece {_nombres(inicio_borde)}: no se ve gameplay.",
            "confianza": _confianza_minima(inicio_borde),
        })
    if composicion.get("desconocido", 0) / duracion >= FRACCION_DESCONOCIDA_ALTA:
        advertencias.append({
            "id": "contexto_incierto",
            "texto": "El contexto visual no es suficientemente claro."
            + ("" if tiene_hud else " El video no muestra un HUD de juego reconocible."),
            "confianza": "baja",
        })

    def admisible(nuevo_inicio: int, nuevo_fin: int) -> bool:
        return (
            nuevo_inicio <= protegido[0]
            and nuevo_fin >= protegido[1]
            and nuevo_fin - nuevo_inicio >= duracion_minima_ms
            and (nuevo_inicio, nuevo_fin) != (inicio_ms, fin_ms)
        )

    def proponer(lado: str, borde: list[Intervalo], largo: int) -> None:
        if largo < DURACION_MINIMA_ADVERTENCIA_MS or largo >= duracion:
            return
        if not _recortable(borde):
            motivos_sin_sugerencia.append(
                f"No se propone recortar el {lado}: la evidencia ({_nombres(borde)}) no es suficiente."
            )
            return
        # El corte cae justo donde empieza (o termina) el gameplay: no se quita nada que tenga HUD.
        if lado == "inicio":
            nuevo_inicio, nuevo_fin = inicio_ms + largo, fin_ms
        else:
            nuevo_inicio, nuevo_fin = inicio_ms, fin_ms - largo
        parcial = False
        if not admisible(nuevo_inicio, nuevo_fin):
            # Los segundos clave caen dentro del tramo: se recorta solo hasta la zona protegida, si vale la pena.
            if lado == "inicio":
                nuevo_inicio = min(nuevo_inicio, protegido[0])
                quitado = nuevo_inicio - inicio_ms
            else:
                nuevo_fin = max(nuevo_fin, protegido[1])
                quitado = fin_ms - nuevo_fin
            parcial = True
            if quitado < DURACION_MINIMA_ADVERTENCIA_MS or not admisible(nuevo_inicio, nuevo_fin):
                motivos_sin_sugerencia.append(
                    f"No se propone recortar el {lado}: el corte entraría en los segundos clave del evento o dejaría el "
                    "clip demasiado corto."
                )
                return
            largo = quitado
        nombres = _nombres(borde)
        confianza = _confianza_minima(borde)
        con_resultados = any(t.categoria == "resultados" for t in borde)
        if con_resultados:
            # En la evaluación humana de Warzone, dos repeticiones de la baja final marcadas como interesantes se
            # clasificaron así: el recorte se ofrece, pero siempre con confianza baja.
            confianza = "baja"
        sugerencias.append({
            "id": f"contexto_{lado}",
            "tipo": "contexto",
            "lado": lado,
            "titulo": f"Quitar {nombres} del {lado}" if lado == "inicio" else f"Quitar {nombres} del final",
            "motivo": (
                f"El análisis de contexto visual marca {_seg(largo)} de {nombres} "
                + ("al inicio" if lado == "inicio" else "al final")
                + f" (confianza {confianza}). Señales: "
                + "; ".join(borde[0].senales[:3])
                + "."
                + (
                    " Recorte parcial: los segundos clave del evento caen dentro de ese tramo y se conservan."
                    if parcial
                    else ""
                )
                + (
                    " Atención: puede ser la repetición de la baja final, que a veces es el mejor momento. "
                    "Revise la vista previa."
                    if con_resultados
                    else ""
                )
            ),
            "senales": ["contexto_visual"],
            "confianza": confianza,
            "parcial": parcial,
            "inicio_ms": nuevo_inicio,
            "fin_ms": nuevo_fin,
            "duracion_ms": nuevo_fin - nuevo_inicio,
            "ahorro_ms": largo,
            "entra_en_nucleo": nuevo_inicio > nucleo[0] or nuevo_fin < nucleo[1],
        })

    if tiene_hud:
        proponer("inicio", inicio_borde, largo_inicio)
        proponer("fin", fin_borde, largo_fin)
    if not sugerencias and not motivos_sin_sugerencia:
        motivos_sin_sugerencia.append("No hay tramos que recortar con evidencia suficiente.")

    confianza_global = "baja"
    if tramos:
        peso = {c: 0 for c in ORDEN_CONFIANZA}
        for t in tramos:
            peso[t.confianza] += t.duracion_ms
        confianza_global = max(peso, key=lambda c: (peso[c], ORDEN_CONFIANZA.index(c)))
    return {
        "inicio_ms": inicio_ms,
        "fin_ms": fin_ms,
        "predominante": predominante,
        "fraccion_gameplay": round(fraccion_gameplay, 3),
        "composicion_ms": composicion,
        "confianza": confianza_global,
        "advertencias": advertencias,
        "sugerencias": sugerencias,
        "sin_sugerencia": motivos_sin_sugerencia if not sugerencias else [],
        "tiene_hud": tiene_hud,
        "intervalos": [t.a_dict() for t in tramos],
    }
