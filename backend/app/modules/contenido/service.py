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

from app.core.errores import Conflicto, SolicitudInvalida
from app.db.conexion import transaccion_inmediata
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


@dataclass(frozen=True)
class EdicionTexto:
    titulo: str
    descripcion: str | None
    copy_social: str | None
    hashtags: list[str]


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
    datos = candidatos.detalle_candidato(conexion, candidato_id)
    if datos["origen"] != "propuesto":
        raise Conflicto("Solo los candidatos propuestos tienen contenido.")
    if datos["estado_revision"] != "aceptado":
        raise Conflicto("Solo se escribe contenido para candidatos aceptados.")
    return datos


def _fila_a_dict(fila: sqlite3.Row) -> dict[str, Any]:
    metadatos = json.loads(fila["metadatos_json"])
    return {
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
            "metadatos_json": canonico({"avisos": list(avisos), "senales": list(senales)}),
            "entradas_digest": digest,
        },
    )


def historial(conexion: sqlite3.Connection, candidato_id: int) -> dict[str, Any]:
    """Versiones de un candidato, la vigente y si esa versión sigue describiendo los datos actuales."""
    datos = candidatos.detalle_candidato(conexion, candidato_id)
    filas = repository.listar(conexion, candidato_id)
    desactualizado = bool(filas) and filas[0]["entradas_digest"] != _digest(
        _contexto(conexion, datos), datos["perfil_version"]
    )
    versiones = [_fila_a_dict(fila) for fila in filas]
    return {
        "candidato_id": candidato_id,
        "estado_revision": datos["estado_revision"],
        "vigente": versiones[0] if versiones else None,
        "desactualizado": desactualizado,
        "versiones": versiones,
    }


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
        )
    return _fila_a_dict(repository.obtener(conexion, fila_id))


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
        )
    return _fila_a_dict(repository.obtener(conexion, fila_id))


def estado_de_candidatos(
    conexion: sqlite3.Connection, video_id: int, candidatos_lista: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """Añade a cada candidato `transcripcion` y `contenido_fuente`. Usa una consulta de transcripción y una de contenido.

    `transcripcion.texto_suficiente` aplica el mismo umbral que el generador (MINIMO_PALABRAS_TEXTO), así que la
    interfaz no tiene que recalcularlo.
    """
    intervalos = [(c["inicio_ms"], c["fin_ms"]) for c in candidatos_lista]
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
