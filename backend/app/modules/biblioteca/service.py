"""Biblioteca de clips de un proyecto (D-102).

Reúne en una sola respuesta los candidatos propuestos de todos los videos del proyecto con el estado de cada etapa.
No guarda nada ni crea otra fuente de verdad: cada estado se calcula con los datos que ya usan la revisión, el editor,
la exportación, el contenido, los subtítulos y los paquetes. Las consultas se agrupan por video, así que el coste
crece con el número de videos y no con el de candidatos. No se vuelve a puntuar, ni a analizar, ni se abre ningún video.

Estados de cada etapa: `completado`, `en_progreso`, `no_iniciado`, `no_disponible` (la etapa no aplica todavía, por
ejemplo exportar un candidato sin aceptar) y `atencion` (hay algo que la persona debe resolver).
"""

import json
import logging
import sqlite3
import zipfile
from dataclasses import dataclass
from typing import Any

from app.core.errores import SolicitudInvalida
from app.core.rutas import RaizDatos
from app.modules.ajustes import service as ajustes
from app.modules.analisis import repository as analisis
from app.modules.biblioteca import repository
from app.modules.candidates.service import candidato_a_dict
from app.modules.contenido import service as contenido
from app.modules.contexto_visual import service as contexto_visual
from app.modules.seleccion import criterios as criterios_seleccion
from app.modules.seleccion import diversidad as diversidad_seleccion
from app.modules.seleccion import entradas as entradas_seleccion
from app.modules.exportacion import service as exportaciones
from app.modules.paquetes import repository as repositorio_paquetes
from app.modules.paquetes import service as paquetes
from app.modules.projects import service as proyectos
from app.modules.videos import repository as repositorio_videos

log = logging.getLogger("clipperai.biblioteca")

COMPLETADO = "completado"
EN_PROGRESO = "en_progreso"
NO_INICIADO = "no_iniciado"
NO_DISPONIBLE = "no_disponible"
ATENCION = "atencion"

TAMANO_POR_DEFECTO = 24
TAMANO_MAXIMO = 100
ORDENES = ("id", "duracion", "puntuacion", "modificado", "estado", "recomendacion")
ESTADOS_REVISION = ("pendiente", "aceptado", "descartado")
FLAGS = ("editado", "exportado", "contenido", "subtitulos", "paquete")
LIMITE_FOTOGRAMAS = 5000
# Orden de "estado": primero lo que pide una acción (pendiente de revisar), luego lo aceptado por avance, al final lo
# descartado.
PRIORIDAD_REVISION = {"pendiente": 0, "aceptado": 1, "descartado": 2}

# Clips de cada ZIP leídos de sus `metadatos/*.json`. Un ZIP completado no cambia: la clave incluye su huella.
_cache_paquetes: dict[tuple[str, str], frozenset[tuple[int, int, int]] | None] = {}


@dataclass(frozen=True)
class Filtros:
    revision: str | None = None
    video_id: int | None = None
    perfil: str | None = None
    buscar: str | None = None
    editado: bool = False
    exportado: bool = False
    contenido: bool = False
    subtitulos: bool = False
    paquete: bool = False
    recomendacion: str | None = None


def _clips_de_paquete(raiz: RaizDatos, fila: sqlite3.Row) -> frozenset[tuple[int, int, int]] | None:
    """(candidato, inicio_ms, fin_ms) de cada clip del ZIP. None si el ZIP no tiene metadatos (anterior a D-101)."""
    clave = (str(fila["archivo_relativo"]), str(fila["archivo_sha256"]))
    if clave in _cache_paquetes:
        return _cache_paquetes[clave]
    clips: set[tuple[int, int, int]] = set()
    resultado: frozenset[tuple[int, int, int]] | None
    try:
        with zipfile.ZipFile(raiz.resolver(fila["archivo_relativo"])) as zf:
            nombres = [n for n in zf.namelist() if n.startswith("metadatos/") and n.endswith(".json")]
            for nombre in nombres:
                datos = json.loads(zf.read(nombre).decode("utf-8"))
                limites = datos["limites"]
                clips.add((int(datos["candidato_id"]), int(limites["inicio_ms"]), int(limites["fin_ms"])))
        resultado = frozenset(clips) if nombres else None
    except (OSError, zipfile.BadZipFile, KeyError, ValueError):
        log.warning("No se pudieron leer los metadatos del paquete %s.", fila["id"])
        resultado = None
    _cache_paquetes[clave] = resultado
    return resultado


def _paquetes_de_video(conexion: sqlite3.Connection, raiz: RaizDatos, video_id: int) -> dict[str, Any]:
    """Paquetes completados con archivo en disco (del más reciente al más antiguo) y si hay uno en curso."""
    completados = []
    for fila in repositorio_paquetes.listar_de_video(conexion, video_id):
        if fila["estado"] != "completado" or fila["archivo_relativo"] is None:
            continue
        ruta = raiz.resolver(fila["archivo_relativo"])
        if not ruta.is_file() or ruta.stat().st_size != fila["archivo_bytes"]:
            continue
        completados.append({"id": fila["id"], "creado": fila["creado"], "clips": _clips_de_paquete(raiz, fila)})
    return {"completados": completados, "activo": repositorio_paquetes.activo_de_video(conexion, video_id) is not None}


def _fotograma(tiempos: list[int], inicio_ms: int, fin_ms: int, nucleo: tuple[int, int] | None) -> int | None:
    """Fotograma del análisis más representativo: el más cercano al centro del núcleo, si cae dentro del clip."""
    if not tiempos:
        return None
    centro = (inicio_ms + fin_ms) // 2
    if nucleo is not None:
        medio = (nucleo[0] + nucleo[1]) // 2
        if inicio_ms <= medio < fin_ms:
            centro = medio
    return min(tiempos, key=lambda t: (abs(t - centro), t))


def _tiempos_fotogramas(conexion: sqlite3.Connection, video_id: int) -> list[int]:
    fila = analisis.obtener_analisis(conexion, video_id, "video")
    if fila is None or fila["estado"] != "completado":
        return []
    return [int(f["tiempo_ms"]) for f in analisis.listar_fotogramas(conexion, fila["id"], LIMITE_FOTOGRAMAS)]


def _estado_exportacion(aceptado: bool, por_formato: dict[str, dict[str, Any]]) -> dict[str, Any]:
    estados = {f: e["estado"] for f, e in por_formato.items()}
    listos = [f for f, e in estados.items() if e == "listo"]
    if not aceptado:
        return {"estado": NO_DISPONIBLE, "formatos": estados, "detalle": "Solo se exportan candidatos aceptados."}
    if any(e == "en_curso" for e in estados.values()):
        estado, detalle = EN_PROGRESO, "Exportación en curso."
    elif listos:
        estado, detalle = COMPLETADO, None
    elif any(e in ("fallido", "otros_limites") for e in estados.values()):
        fallo = next(e for e in por_formato.values() if e["estado"] in ("fallido", "otros_limites"))
        estado, detalle = ATENCION, fallo["detalle"] or "La última exportación falló."
    else:
        estado, detalle = NO_INICIADO, None
    return {"estado": estado, "formatos": estados, "detalle": detalle}


def _estado_contenido(aceptado: bool, vigente: dict[str, Any] | None) -> dict[str, Any]:
    if vigente is None:
        return {
            "estado": NO_INICIADO if aceptado else NO_DISPONIBLE,
            "version": None,
            "origen": None,
            "fuente": None,
            "plataformas_propias": 0,
            "detalle": None if aceptado else "Solo se prepara contenido para candidatos aceptados.",
        }
    plataformas = json.loads(vigente["metadatos_json"]).get("plataformas") or {}
    con_titulo = vigente["titulo"] is not None
    return {
        "estado": COMPLETADO if con_titulo else ATENCION,
        "version": vigente["numero"],
        "origen": vigente["origen"],
        "fuente": vigente["fuente"],
        "plataformas_propias": sum(1 for p in plataformas.values() if p and p.get("texto")),
        "detalle": None if con_titulo else "Las señales no bastan para generar texto. Escríbalo a mano.",
    }


def _estado_subtitulos(transcripcion: dict[str, Any]) -> dict[str, Any]:
    if transcripcion["subtitulos"]:
        return {"estado": COMPLETADO, "cobertura": transcripcion["cobertura"], "detalle": None}
    if not transcripcion["disponible"]:
        detalle = "El video no tiene transcripción para este intervalo."
    elif transcripcion["cobertura"] != "completa":
        detalle = "La transcripción cubre solo una parte del clip."
    else:
        detalle = "La transcripción no tiene palabras en el intervalo del clip."
    return {"estado": NO_DISPONIBLE, "cobertura": transcripcion["cobertura"], "detalle": detalle}


def _estado_paquete(
    aceptado: bool, candidato_id: int, inicio_ms: int, fin_ms: int, exportado: bool, datos: dict[str, Any]
) -> dict[str, Any]:
    if not aceptado:
        return {"estado": NO_DISPONIBLE, "paquete_id": None, "creado": None, "detalle": None}
    clave = (candidato_id, inicio_ms, fin_ms)
    for paquete in datos["completados"]:  # El más reciente primero.
        if paquete["clips"] is not None and clave in paquete["clips"]:
            return {"estado": COMPLETADO, "paquete_id": paquete["id"], "creado": paquete["creado"], "detalle": None}
    otros = [
        p for p in datos["completados"]
        if p["clips"] is not None and any(c[0] == candidato_id for c in p["clips"])
    ]
    if otros:
        detalle = "El último ZIP con este clip usa otros límites. Exporte y cree un paquete nuevo."
        return {"estado": ATENCION, "paquete_id": otros[0]["id"], "creado": otros[0]["creado"], "detalle": detalle}
    if datos["activo"] and exportado:
        return {"estado": EN_PROGRESO, "paquete_id": None, "creado": None, "detalle": "Paquete en preparación."}
    return {"estado": NO_INICIADO, "paquete_id": None, "creado": None, "detalle": None}


def _contexto_compacto(contextos: dict[int, dict[str, Any]] | None, candidato_id: int) -> dict[str, Any]:
    """Lo que la tarjeta muestra del contexto visual (D-103). Sin análisis del video, solo `disponible: false`."""
    if contextos is None:
        return {"disponible": False}
    c = contextos[candidato_id]
    return {
        "disponible": True,
        "predominante": c["predominante"],
        "fraccion_gameplay": c["fraccion_gameplay"],
        "confianza": c["confianza"],
        "advertencias": [a["texto"] for a in c["advertencias"]],
        "sugerencias": len(c["sugerencias"]),
    }


def _clips_de_video(conexion: sqlite3.Connection, raiz: RaizDatos, video: sqlite3.Row) -> list[dict[str, Any]]:
    """Todos los candidatos propuestos de un video con sus estados. Unas diez consultas por video."""
    video_id = int(video["id"])
    filas = repository.propuestos_de_video(conexion, video_id)
    if not filas:
        return []
    lista = []
    for fila in filas:
        datos = candidato_a_dict(fila)
        datos["perfil_id"] = fila["perfil_id"]
        datos["generacion_creada"] = fila["generacion_creada"]
        lista.append(datos)
    ajustes.anotar(conexion, lista)
    contenido.estado_de_candidatos(conexion, video_id, lista)
    ids = [c["id"] for c in lista]
    vigentes = repository.contenidos_vigentes(conexion, ids)
    fechas_revision = repository.ultimas_fechas(conexion, "revisiones", "creado", ids)
    fechas_ajuste = repository.ultimas_fechas(conexion, "ajustes_clip", "creado", ids)
    filas_export = exportaciones.listar_de_video(conexion, video_id)
    por_candidato: dict[int, list[dict[str, Any]]] = {}
    for fila in filas_export:
        por_candidato.setdefault(int(fila["candidato_id"]), []).append(fila)
    datos_paquetes = _paquetes_de_video(conexion, raiz, video_id)
    tiempos = _tiempos_fotogramas(conexion, video_id)
    contextos = contexto_visual.resumen_de_clips(conexion, video_id, lista)
    puestos = entradas_seleccion.puestos_por_generacion(lista)

    clips = []
    for c in lista:
        cid = c["id"]
        limites = c["limites"]
        aceptado = c["estado_revision"] == "aceptado"
        propias = por_candidato.get(cid, [])
        por_formato = {
            formato: paquetes.estado_exportacion(
                conexion, raiz, propias, formato, limites["inicio_ms"], limites["fin_ms"]
            )
            for formato in paquetes.FORMATOS
        }
        exportacion = _estado_exportacion(aceptado, por_formato)
        vigente = vigentes.get(cid)
        fechas = [
            c["generacion_creada"],
            fechas_revision.get(cid),
            fechas_ajuste.get(cid),
            vigente["creado"] if vigente else None,
            *(f["actualizado"] for f in propias),
        ]
        nucleo = (
            (c["nucleo_inicio_ms"], c["nucleo_fin_ms"])
            if c["nucleo_inicio_ms"] is not None and c["nucleo_fin_ms"] is not None
            else None
        )
        clips.append(
            {
                "id": cid,
                "video_id": video_id,
                "video_nombre": video["nombre"],
                "generacion_id": c["generacion_id"],
                "perfil_id": c["perfil_id"],
                "puntuacion": c["puntuacion"],
                "nivel": c["nivel"],
                "estado_revision": c["estado_revision"],
                "limites": limites,
                "fotograma_ms": _fotograma(tiempos, limites["inicio_ms"], limites["fin_ms"], nucleo),
                "edicion": {
                    "estado": COMPLETADO if limites["editado"] else NO_INICIADO,
                    "ajustes": limites["numero"],
                },
                "exportacion": exportacion,
                "contenido": _estado_contenido(aceptado, vigente),
                "subtitulos": _estado_subtitulos(c["transcripcion"]),
                "paquete": _estado_paquete(
                    aceptado, cid, limites["inicio_ms"], limites["fin_ms"], exportacion["estado"] == COMPLETADO,
                    datos_paquetes,
                ),
                "modificado": max(f for f in fechas if f is not None),
                "contexto": _contexto_compacto(contextos, cid),
                # Evaluación del selector (D-104). Se calcula al leer con datos ya guardados: no hay otra fuente.
                "recomendacion": criterios_seleccion.evaluar(
                    entradas_seleccion.entrada(
                        c,
                        puestos[cid],
                        contextos[cid] if contextos is not None else None,
                        entradas_seleccion.transcripcion_del_clip(conexion, video_id, c),
                    )
                ),
            }
        )
    return clips


def _cumple(clip: dict[str, Any], filtros: Filtros) -> bool:
    if filtros.revision is not None and clip["estado_revision"] != filtros.revision:
        return False
    if filtros.video_id is not None and clip["video_id"] != filtros.video_id:
        return False
    if filtros.perfil is not None and clip["perfil_id"] != filtros.perfil:
        return False
    if filtros.buscar is not None and filtros.buscar not in str(clip["id"]):
        return False
    if filtros.recomendacion is not None and clip["recomendacion"]["categoria"] != filtros.recomendacion:
        return False
    requisitos = {
        "editado": clip["edicion"]["estado"],
        "exportado": clip["exportacion"]["estado"],
        "contenido": clip["contenido"]["estado"],
        "subtitulos": clip["subtitulos"]["estado"],
        "paquete": clip["paquete"]["estado"],
    }
    return all(requisitos[f] == COMPLETADO for f in FLAGS if getattr(filtros, f))


def _avance(clip: dict[str, Any]) -> int:
    return sum(
        1 for etapa in ("edicion", "exportacion", "contenido", "subtitulos", "paquete")
        if clip[etapa]["estado"] == COMPLETADO
    )


def _clave_orden(orden: str):
    claves = {
        "id": lambda c: c["id"],
        "duracion": lambda c: (c["limites"]["duracion_ms"], c["id"]),
        "puntuacion": lambda c: (c["puntuacion"], c["id"]),
        "modificado": lambda c: (c["modificado"], c["id"]),
        # Ascendente: pendientes primero, luego aceptados con más avance, luego descartados.
        "estado": lambda c: (PRIORIDAD_REVISION[c["estado_revision"]], -_avance(c), c["id"]),
        # Ascendente: muy prometedores primero (D-104).
        "recomendacion": diversidad_seleccion.clave_orden,
    }
    return claves[orden]


def indicadores(clips: list[dict[str, Any]]) -> dict[str, int]:
    """Cifras del proyecto. Cada candidato cuenta una sola vez en cada cifra (los ids son únicos)."""
    ids = {c["id"]: c for c in clips}
    lista = list(ids.values())
    contar = lambda prueba: sum(1 for c in lista if prueba(c))  # noqa: E731
    return {
        "total": len(lista),
        "pendientes": contar(lambda c: c["estado_revision"] == "pendiente"),
        "aceptados": contar(lambda c: c["estado_revision"] == "aceptado"),
        "descartados": contar(lambda c: c["estado_revision"] == "descartado"),
        "editados": contar(lambda c: c["edicion"]["estado"] == COMPLETADO),
        "exportados": contar(lambda c: c["exportacion"]["estado"] == COMPLETADO),
        "contenido_preparado": contar(lambda c: c["contenido"]["estado"] == COMPLETADO),
        "con_subtitulos": contar(lambda c: c["subtitulos"]["estado"] == COMPLETADO),
        "con_paquete": contar(lambda c: c["paquete"]["estado"] == COMPLETADO),
        "requieren_atencion": contar(
            lambda c: any(c[e]["estado"] == ATENCION for e in ("exportacion", "contenido", "paquete"))
        ),
        "por_recomendacion": {
            categoria: contar(lambda c, cat=categoria: c["recomendacion"]["categoria"] == cat)
            for categoria in criterios_seleccion.CATEGORIAS
        },
    }


def biblioteca(
    conexion: sqlite3.Connection,
    raiz: RaizDatos,
    proyecto_id: int,
    filtros: Filtros,
    orden: str = "id",
    descendente: bool = False,
    pagina: int = 1,
    tamano: int = TAMANO_POR_DEFECTO,
) -> dict[str, Any]:
    if orden not in ORDENES:
        raise SolicitudInvalida(f"Orden no admitido. Use uno de: {', '.join(ORDENES)}.")
    if filtros.revision is not None and filtros.revision not in ESTADOS_REVISION:
        raise SolicitudInvalida("Estado de revisión no admitido.")
    if filtros.recomendacion is not None and filtros.recomendacion not in criterios_seleccion.CATEGORIAS:
        raise SolicitudInvalida("Categoría de recomendación no admitida.")
    if not 1 <= tamano <= TAMANO_MAXIMO:
        raise SolicitudInvalida(f"El tamaño de página debe estar entre 1 y {TAMANO_MAXIMO}.")
    if pagina < 1:
        raise SolicitudInvalida("La página debe ser 1 o mayor.")
    proyecto = proyectos.obtener(conexion, proyecto_id)
    videos = repositorio_videos.listar_por_proyecto(conexion, proyecto_id)
    clips = [clip for video in videos for clip in _clips_de_video(conexion, raiz, video)]

    filtrados = sorted((c for c in clips if _cumple(c, filtros)), key=_clave_orden(orden), reverse=descendente)
    total = len(filtrados)
    inicio = (pagina - 1) * tamano
    return {
        "proyecto": {"id": proyecto.id, "nombre": proyecto.nombre},
        "videos": [{"id": int(v["id"]), "nombre": v["nombre"]} for v in videos],
        "perfiles": sorted({c["perfil_id"] for c in clips}),
        "indicadores": indicadores(clips),
        "total": total,
        "pagina": pagina,
        "tamano": tamano,
        "paginas": max(1, -(-total // tamano)),
        "clips": filtrados[inicio : inicio + tamano],
    }
