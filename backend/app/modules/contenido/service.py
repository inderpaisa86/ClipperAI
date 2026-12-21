"""Contenido de texto para candidatos aceptados (D-079 a D-081).

Cada versión es una fila de `contenidos_clip` (migración 0010). Generar, regenerar y editar añaden filas. Nada se
reescribe, así que el texto anterior sigue disponible en el historial. El texto generado se basa solo en los datos
medidos del candidato: el servicio no llama a red ni a servicios externos.
"""

import hashlib
import json
import re
import sqlite3
from dataclasses import asdict, dataclass
from typing import Any

from app.core.errores import Conflicto, NoEncontrado, SolicitudInvalida
from app.db.conexion import transaccion_inmediata
from app.modules.ajustes import service as ajustes
from app.modules.candidates import service as candidatos
from app.modules.contenido import generadores, repository
from app.modules.contenido.generadores import (
    ConfianzaSegmento,
    ContextoClip,
    GeneradorTexto,
    PlantillasSenales,
    TranscripcionClip,
)
from app.modules.transcripcion import service as transcripciones
from app.perfiles.modelo import canonico

# Generador vigente. Cambiar de generador consiste en asignar otro objeto que cumpla `GeneradorTexto`.
GENERADOR_ACTIVO: GeneradorTexto = PlantillasSenales()
IDIOMA = "es"
MAXIMO_HASHTAGS = 15
LIMITE_TITULO = 120
LIMITE_DESCRIPCION = 2000
LIMITE_COPY = 500
PATRON_HASHTAG = re.compile(r"^#?\w{1,50}$")
AVISO_EDITADO_A_MANO = "Texto escrito o editado a mano. No procede de señales automáticas."
AVISO_RESTAURADA = "Copia de la versión"


@dataclass(frozen=True)
class EdicionTexto:
    titulo: str
    descripcion: str | None
    copy_social: str | None
    hashtags: list[str]
    # Textos por plataforma (D-098). None conserva los de la versión anterior.
    plataformas: dict[str, dict[str, Any]] | None = None


PLATAFORMAS = ("tiktok", "youtube_shorts", "instagram_reels")
# Límites de ClipperAI para cada texto, pensados para que el texto se lea completo. No son los de la plataforma.
LIMITES_PLATAFORMA = {
    "tiktok": {"titulo": 0, "texto": 300, "hashtags": 5},
    "youtube_shorts": {"titulo": 100, "texto": 500, "hashtags": 3},
    "instagram_reels": {"titulo": 0, "texto": 500, "hashtags": 10},
}


def _datos_con_limites_vigentes(conexion: sqlite3.Connection, datos: dict[str, Any]) -> dict[str, Any]:
    """El texto describe el intervalo vigente (D-095): sustituye los límites originales por los ajustados."""
    limites = ajustes.limites_vigentes(conexion, datos["id"])
    return {**datos, "inicio_ms": limites["inicio_ms"], "fin_ms": limites["fin_ms"]}


def _recortar(texto: str | None, maximo: int) -> str | None:
    """Corta en el último espacio que cabe. No añade puntos suspensivos ni cambia palabras."""
    if not texto or maximo <= 0:
        return None
    limpio = texto.strip()
    if len(limpio) <= maximo:
        return limpio or None
    corte = limpio.rfind(" ", 0, maximo + 1)
    return limpio[: corte if corte > 0 else maximo].rstrip(" ,.;:") or None


def textos_derivados(vigente: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Texto por plataforma armado solo con el texto vigente: no se añade ninguna información nueva."""
    titulo, descripcion = vigente["titulo"], vigente["descripcion"]
    copy, etiquetas = vigente["copy_social"], list(vigente["hashtags"])
    lim = LIMITES_PLATAFORMA
    return {
        "tiktok": {
            "titulo": None,
            "texto": _recortar(copy or titulo, lim["tiktok"]["texto"]),
            "hashtags": etiquetas[: lim["tiktok"]["hashtags"]],
        },
        "youtube_shorts": {
            "titulo": _recortar(titulo, lim["youtube_shorts"]["titulo"]),
            "texto": _recortar(descripcion or copy, lim["youtube_shorts"]["texto"]),
            "hashtags": etiquetas[: lim["youtube_shorts"]["hashtags"]],
        },
        "instagram_reels": {
            "titulo": None,
            "texto": _recortar(copy or descripcion or titulo, lim["instagram_reels"]["texto"]),
            "hashtags": etiquetas[: lim["instagram_reels"]["hashtags"]],
        },
    }


def _ajustar_plataformas(plataformas: dict[str, dict[str, Any]] | None) -> dict[str, dict[str, Any]] | None:
    """Recorta el texto generado a los límites de ClipperAI. Corta en palabra completa y no cambia palabras."""
    if not plataformas:
        return None
    ajustadas: dict[str, dict[str, Any]] = {}
    for nombre in PLATAFORMAS:
        valor = plataformas.get(nombre)
        if valor is None:
            continue
        lim = LIMITES_PLATAFORMA[nombre]
        ajustadas[nombre] = {
            "titulo": _recortar(valor.get("titulo"), lim["titulo"]),
            "texto": _recortar(valor.get("texto"), lim["texto"]),
            "hashtags": list(valor.get("hashtags") or [])[: lim["hashtags"]],
        }
    return ajustadas or None


def _validar_plataformas(plataformas: dict[str, dict[str, Any]]) -> dict[str, dict[str, Any]]:
    limpias: dict[str, dict[str, Any]] = {}
    for nombre, valor in plataformas.items():
        if nombre not in PLATAFORMAS:
            raise SolicitudInvalida(f"La plataforma {nombre!r} no existe.")
        lim = LIMITES_PLATAFORMA[nombre]
        if lim["titulo"] == 0 and (valor.get("titulo") or "").strip():
            raise SolicitudInvalida(f"{nombre} no usa título propio.")
        titulo = _opcional(valor.get("titulo"), lim["titulo"], "El título de la plataforma")
        texto = _opcional(valor.get("texto"), lim["texto"], "El texto de la plataforma")
        etiquetas = _hashtags(list(valor.get("hashtags") or []))
        if len(etiquetas) > lim["hashtags"]:
            raise SolicitudInvalida(f"{nombre} admite como máximo {lim['hashtags']} etiquetas.")
        if titulo is None and texto is None and not etiquetas:
            continue  # Una plataforma vacía no es un texto: se vuelve a derivar del texto general.
        limpias[nombre] = {"titulo": titulo, "texto": texto, "hashtags": list(etiquetas)}
    return limpias


def _transcripcion_del_clip(conexion: sqlite3.Connection, datos: dict[str, Any]) -> TranscripcionClip | None:
    """Texto de la transcripción que solapa el intervalo del candidato. Solo ese intervalo, nunca el video entero."""
    referencia = transcripciones.de_intervalo(conexion, datos["video_id"], datos["inicio_ms"], datos["fin_ms"])
    if referencia is None:
        return None
    segmentos = transcripciones.textos_con_confianza(
        conexion, referencia["transcripcion_id"], datos["inicio_ms"], datos["fin_ms"]
    )
    return TranscripcionClip(
        cobertura=referencia["cobertura"],
        textos=tuple(s["texto"] for s in segmentos),
        confianza=tuple(
            ConfianzaSegmento(s["avg_logprob"], s["no_speech_prob"], s["prob_palabras"]) for s in segmentos
        ),
    )


def _contexto(conexion: sqlite3.Connection, datos: dict[str, Any]) -> ContextoClip:
    return ContextoClip(
        inicio_ms=datos["inicio_ms"],
        fin_ms=datos["fin_ms"],
        perfil_id=datos["perfil_id"],
        nivel=datos["nivel"],
        desglose=datos["desglose"] or {},
        familias=datos["familias"] or {},
        advertencias=tuple(datos["advertencias"] or ()),
        transcripcion=_transcripcion_del_clip(conexion, datos),
    )


def _digest(contexto: ContextoClip, perfil_version: str) -> str:
    """Huella de las entradas medidas. Si cambia, el texto guardado describe datos que ya no son los vigentes."""
    datos = asdict(contexto)
    if datos["transcripcion"] is None:
        # Sin transcripción, la huella es la de antes de D-088. Así no se marcan como desactualizadas las versiones
        # que ya existían.
        del datos["transcripcion"]
    elif not contexto.transcripcion.tiene_confianza:
        # Sin medidas de confianza, la huella es la de antes de D-094 (mismo motivo).
        del datos["transcripcion"]["confianza"]
    datos["perfil_version"] = perfil_version
    return hashlib.sha256(canonico(datos).encode("utf-8")).hexdigest()


def _candidato_aceptado(conexion: sqlite3.Connection, candidato_id: int) -> dict[str, Any]:
    datos = _datos_con_limites_vigentes(conexion, candidatos.detalle_candidato(conexion, candidato_id))
    if datos["origen"] != "propuesto":
        raise Conflicto("Solo los candidatos propuestos tienen contenido.")
    if datos["estado_revision"] != "aceptado":
        raise Conflicto("Solo se escribe contenido para candidatos aceptados.")
    return datos


def _fila_a_dict(fila: sqlite3.Row) -> dict[str, Any]:
    metadatos = json.loads(fila["metadatos_json"])
    return {
        "plataformas": metadatos.get("plataformas"),
        "restaurada_de": metadatos.get("restaurada_de"),
        "id": fila["id"],
        "candidato_id": fila["candidato_id"],
        "numero": fila["numero"],
        "origen": fila["origen"],
        "fuente": fila["fuente"],
        "generador_id": fila["generador_id"],
        "generador_version": fila["generador_version"],
        "perfil_id": fila["perfil_id"],
        "perfil_version": fila["perfil_version"],
        "idioma": fila["idioma"],
        "estado": fila["estado"],
        "titulo": fila["titulo"],
        "descripcion": fila["descripcion"],
        "copy_social": fila["copy_social"],
        "hashtags": json.loads(fila["hashtags_json"]),
        "avisos": metadatos["avisos"],
        "senales": metadatos["senales"],
        "creado": fila["creado"],
    }


def _insertar(
    conexion: sqlite3.Connection,
    datos: dict[str, Any],
    *,
    origen: str,
    fuente: str,
    generador_id: str | None,
    generador_version: str | None,
    estado: str,
    titulo: str | None,
    descripcion: str | None,
    copy_social: str | None,
    hashtags: tuple[str, ...],
    avisos: tuple[str, ...],
    senales: tuple[str, ...],
    digest: str,
    plataformas: dict[str, dict[str, Any]] | None = None,
) -> int:
    return repository.insertar(
        conexion,
        {
            "candidato_id": datos["id"],
            "numero": repository.siguiente_numero(conexion, datos["id"]),
            "origen": origen,
            "fuente": fuente,
            "generador_id": generador_id,
            "generador_version": generador_version,
            "perfil_id": datos["perfil_id"],
            "perfil_version": datos["perfil_version"],
            "idioma": IDIOMA,
            "estado": estado,
            "titulo": titulo,
            "descripcion": descripcion,
            "copy_social": copy_social,
            "hashtags_json": canonico(list(hashtags)),
            "metadatos_json": canonico(
                {"avisos": list(avisos), "senales": list(senales)}
                | ({"plataformas": plataformas} if plataformas else {})
            ),
            "entradas_digest": digest,
        },
    )


def historial(conexion: sqlite3.Connection, candidato_id: int) -> dict[str, Any]:
    """Versiones de un candidato, la vigente y si esa versión sigue describiendo los datos actuales."""
    datos = _datos_con_limites_vigentes(conexion, candidatos.detalle_candidato(conexion, candidato_id))
    filas = repository.listar(conexion, candidato_id)
    desactualizado = bool(filas) and filas[0]["entradas_digest"] != _digest(
        _contexto(conexion, datos), datos["perfil_version"]
    )
    versiones = [_fila_a_dict(fila) for fila in filas]
    vigente = versiones[0] if versiones else None
    return {
        "candidato_id": candidato_id,
        "estado_revision": datos["estado_revision"],
        "limites": ajustes.limites_vigentes(conexion, candidato_id),
        "plataformas": _plataformas_de(vigente),
        "limites_texto": LIMITES_PLATAFORMA,
        "vigente": vigente,
        "desactualizado": desactualizado,
        "versiones": versiones,
    }


def _plataformas_de(vigente: dict[str, Any] | None) -> dict[str, Any] | None:
    """Textos por plataforma de la versión vigente: los guardados o, si no hay, los derivados de su texto."""
    if vigente is None or vigente["titulo"] is None:
        return None
    if vigente["plataformas"]:
        guardados = vigente["plataformas"]
        base = textos_derivados(vigente)
        return {
            "derivado": False,
            "origen": vigente["origen"],
            "textos": {n: guardados.get(n) or base[n] for n in PLATAFORMAS},
        }
    return {"derivado": True, "origen": "derivado", "textos": textos_derivados(vigente)}


def generar(conexion: sqlite3.Connection, candidato_id: int) -> dict[str, Any]:
    """Genera una versión nueva con el generador activo. Sirve para la primera vez y para regenerar."""
    with transaccion_inmediata(conexion):
        datos = _candidato_aceptado(conexion, candidato_id)
        contexto = _contexto(conexion, datos)
        texto = GENERADOR_ACTIVO.generar(contexto)
        fila_id = _insertar(
            conexion,
            datos,
            origen="generado",
            fuente=texto.fuente,
            generador_id=GENERADOR_ACTIVO.id,
            generador_version=GENERADOR_ACTIVO.version,
            estado=texto.estado,
            titulo=texto.titulo,
            descripcion=texto.descripcion,
            copy_social=texto.copy_social,
            hashtags=texto.hashtags,
            avisos=texto.avisos,
            senales=texto.senales,
            digest=_digest(contexto, datos["perfil_version"]),
            plataformas=_ajustar_plataformas(texto.plataformas),
        )
    return _fila_a_dict(repository.obtener(conexion, fila_id))


def restaurar(conexion: sqlite3.Connection, candidato_id: int, numero: int) -> dict[str, Any]:
    """Crea una versión nueva con el contenido de una anterior. El historial no se toca (D-101).

    La copia conserva el origen, la fuente y la huella de entradas de la versión restaurada. Así, si los datos del
    clip cambiaron desde entonces, la versión restaurada figura como desactualizada igual que lo estaba.
    """
    with transaccion_inmediata(conexion):
        _candidato_aceptado(conexion, candidato_id)
        versiones = {fila["numero"]: fila for fila in repository.listar(conexion, candidato_id)}
        origen = versiones.get(numero)
        if origen is None:
            raise NoEncontrado(f"La versión {numero} no existe para este candidato.")
        metadatos = json.loads(origen["metadatos_json"])
        avisos = [a for a in metadatos["avisos"] if not a.startswith(AVISO_RESTAURADA)]
        avisos.append(f"{AVISO_RESTAURADA} {numero}.")
        fila_id = repository.insertar(
            conexion,
            {
                "candidato_id": candidato_id,
                "numero": repository.siguiente_numero(conexion, candidato_id),
                "origen": origen["origen"],
                "fuente": origen["fuente"],
                "generador_id": origen["generador_id"],
                "generador_version": origen["generador_version"],
                "perfil_id": origen["perfil_id"],
                "perfil_version": origen["perfil_version"],
                "idioma": origen["idioma"],
                "estado": origen["estado"],
                "titulo": origen["titulo"],
                "descripcion": origen["descripcion"],
                "copy_social": origen["copy_social"],
                "hashtags_json": origen["hashtags_json"],
                "metadatos_json": canonico({**metadatos, "avisos": avisos, "restaurada_de": numero}),
                "entradas_digest": origen["entradas_digest"],
            },
        )
    return _fila_a_dict(repository.obtener(conexion, fila_id))


def estado_subtitulos(conexion: sqlite3.Connection, candidato_id: int) -> dict[str, Any]:
    """Si el clip tiene subtítulos con sus límites vigentes y cuánto cubre la transcripción."""
    datos = _datos_con_limites_vigentes(conexion, candidatos.detalle_candidato(conexion, candidato_id))
    estado = transcripciones.estado_de_intervalos(
        conexion, datos["video_id"], [(datos["inicio_ms"], datos["fin_ms"])]
    )[0]
    srt = transcripciones.subtitulos_del_intervalo(conexion, datos["video_id"], datos["inicio_ms"], datos["fin_ms"])
    bloques = srt.count(" --> ") if srt else 0
    if srt is not None:
        motivo = None
    elif not estado["disponible"]:
        motivo = "El video no tiene transcripción para este intervalo."
    elif estado["cobertura"] != transcripciones.COBERTURA_COMPLETA:
        motivo = "La transcripción cubre solo una parte del clip. No se generan subtítulos incompletos."
    else:
        motivo = "La transcripción no tiene palabras en el intervalo del clip."
    return {
        "candidato_id": candidato_id,
        "inicio_ms": datos["inicio_ms"],
        "fin_ms": datos["fin_ms"],
        "disponible": srt is not None,
        "cobertura": estado["cobertura"],
        "bloques": bloques,
        "motivo": motivo,
    }


def subtitulos_srt(conexion: sqlite3.Connection, candidato_id: int) -> tuple[str, str]:
    """SRT del clip con tiempos relativos al inicio vigente, y su nombre de descarga."""
    datos = _datos_con_limites_vigentes(conexion, candidatos.detalle_candidato(conexion, candidato_id))
    srt = transcripciones.subtitulos_del_intervalo(conexion, datos["video_id"], datos["inicio_ms"], datos["fin_ms"])
    if srt is None:
        raise NoEncontrado("Este clip no tiene subtítulos utilizables.")
    return srt, f"clip-candidato{candidato_id}.srt"


def _opcional(valor: str | None, maximo: int, nombre: str) -> str | None:
    if valor is None or not valor.strip():
        return None
    texto = valor.strip()
    if len(texto) > maximo:
        raise SolicitudInvalida(f"{nombre} supera los {maximo} caracteres.")
    return texto


def _hashtags(valores: list[str]) -> tuple[str, ...]:
    limpios: list[str] = []
    for valor in valores:
        etiqueta = valor.strip()
        if not etiqueta:
            continue
        if not PATRON_HASHTAG.fullmatch(etiqueta):
            raise SolicitudInvalida(f"La etiqueta '{etiqueta}' no es válida. Use letras, números o guion bajo.")
        if not etiqueta.startswith("#"):
            etiqueta = f"#{etiqueta}"
        if etiqueta not in limpios:
            limpios.append(etiqueta)
    if len(limpios) > MAXIMO_HASHTAGS:
        raise SolicitudInvalida(f"Se admiten como máximo {MAXIMO_HASHTAGS} etiquetas.")
    return tuple(limpios)


def editar(conexion: sqlite3.Connection, candidato_id: int, edicion: EdicionTexto) -> dict[str, Any]:
    """Guarda una versión escrita a mano. Conserva el generador y la fuente de la versión anterior."""
    titulo = edicion.titulo.strip()
    if not titulo or len(titulo) > LIMITE_TITULO:
        raise SolicitudInvalida(f"El título debe tener entre 1 y {LIMITE_TITULO} caracteres.")
    descripcion = _opcional(edicion.descripcion, LIMITE_DESCRIPCION, "La descripción")
    copy_social = _opcional(edicion.copy_social, LIMITE_COPY, "El copy para redes")
    hashtags = _hashtags(edicion.hashtags)

    with transaccion_inmediata(conexion):
        datos = _candidato_aceptado(conexion, candidato_id)
        anterior = repository.listar(conexion, candidato_id)
        base = anterior[0] if anterior else None
        plataformas = (
            _validar_plataformas(edicion.plataformas)
            if edicion.plataformas is not None
            else (json.loads(base["metadatos_json"]).get("plataformas") if base is not None else None)
        )
        senales = tuple(json.loads(base["metadatos_json"])["senales"]) if base is not None else ()
        digest = (
            base["entradas_digest"]
            if base is not None
            else _digest(_contexto(conexion, datos), datos["perfil_version"])
        )
        fila_id = _insertar(
            conexion,
            datos,
            origen="manual",
            fuente=base["fuente"] if base is not None else generadores.FUENTE_NINGUNA,
            generador_id=base["generador_id"] if base is not None else None,
            generador_version=base["generador_version"] if base is not None else None,
            estado=generadores.ESTADO_BORRADOR,
            titulo=titulo,
            descripcion=descripcion,
            copy_social=copy_social,
            hashtags=hashtags,
            avisos=(AVISO_EDITADO_A_MANO,),
            senales=senales,
            digest=digest,
            plataformas=plataformas,
        )
    return _fila_a_dict(repository.obtener(conexion, fila_id))


def estado_de_candidatos(
    conexion: sqlite3.Connection, video_id: int, candidatos_lista: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """Añade a cada candidato `transcripcion` y `contenido_fuente`. Usa una consulta de transcripción y una de contenido.

    `transcripcion.texto_suficiente` aplica el mismo umbral que el generador (MINIMO_PALABRAS_TEXTO), así que la
    interfaz no tiene que recalcularlo.
    """
    intervalos = [
        ((c["limites"]["inicio_ms"], c["limites"]["fin_ms"]) if "limites" in c else (c["inicio_ms"], c["fin_ms"]))
        for c in candidatos_lista
    ]
    estados = transcripciones.estado_de_intervalos(conexion, video_id, intervalos)
    fuentes = repository.fuentes_vigentes(conexion, [c["id"] for c in candidatos_lista])
    for candidato, estado in zip(candidatos_lista, estados):
        candidato["transcripcion"] = {
            "disponible": estado["disponible"],
            "cobertura": estado["cobertura"],
            "texto_suficiente": estado["palabras_texto"] >= generadores.MINIMO_PALABRAS_TEXTO,
            "subtitulos": estado["subtitulos"],
        }
        candidato["contenido_fuente"] = fuentes.get(candidato["id"])
    return candidatos_lista
