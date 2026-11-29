"""Generación de candidatos: cálculo, persistencia inmutable y consultas. Lo llama código del servidor.

Una generación se calcula en un trabajo de la cola. Su archivo de características (D-070) se escribe en
`work/<video_id>/scoring/<generacion_id>.json`, con huella SHA-256 registrada en la base. Nunca se sobrescribe
ni se borra por reanalizar: solo lo borra el borrado del video.
"""

import hashlib
import json
import logging
import math
import os
import shutil
import sqlite3
from dataclasses import dataclass
from typing import Any

import numpy as np

from app.core.errores import Conflicto, NoEncontrado, SolicitudInvalida
from app.core.rutas import RaizDatos
from app.jobs import service as trabajos
from app.modules.analisis import service as analisis
from app.modules.audio.energia import db_desde_valor
from app.modules.candidates import generador, repository
from app.modules.scoring import caracteristicas, normalizacion, puertas, puntuacion
from app.modules.scoring.caracteristicas import Caracteristicas, SerieVideo
from app.modules.videos import service as videos
from app.perfiles.modelo import CARACTERISTICAS, Perfil, canonico, hash_configuracion

log = logging.getLogger("clipperai.candidatos")

TIPO_TRABAJO = "generar_candidatos"
TIPO_SEGMENTO = "generacion"
ESTADOS_TRABAJO_ACTIVO = frozenset({"en_cola", "ejecutando"})
MAXIMO_EVENTOS = 20


@dataclass(frozen=True)
class Calculo:
    perfil: Perfil
    entradas: dict[str, Any]
    n: int
    caracteristicas: Caracteristicas
    normalizadas: dict[str, np.ndarray]
    normas: dict[str, dict[str, Any]]
    efectivos: dict[str, float]
    curva: np.ndarray
    suave: np.ndarray
    propuestos: list[generador.Candidato]
    rechazados: list[generador.Rechazado]


def _serie(entradas: dict[str, Any], duracion_s: int) -> SerieVideo:
    audio = np.full(duracion_s, np.nan)
    movimiento = np.zeros(duracion_s)
    brillo = np.zeros(duracion_s)
    silencios: list[tuple[float, float]] = []
    escenas: list[int] = []
    for tipo, inicio, fin, valor, _ in entradas["audio"]["senales"]:
        if tipo == "energia_audio" and inicio // 1000 < duracion_s:
            s = inicio // 1000
            db = db_desde_valor(valor)
            audio[s] = db if np.isnan(audio[s]) else max(audio[s], db)
        elif tipo == "silencio":
            silencios.append((inicio / 1000, fin / 1000))
    for tipo, inicio, _, valor, _ in entradas["video"]["senales"]:
        s = inicio // 1000
        if s >= duracion_s:
            continue
        if tipo == "movimiento":
            movimiento[s] = max(movimiento[s], valor)
        elif tipo == "brillo":
            brillo[s] = max(brillo[s], valor)
        elif tipo == "cambio_escena":
            escenas.append(inicio)
    return SerieVideo(duracion_s, audio, movimiento, brillo, tuple(silencios), tuple(escenas))


def calcular(conexion: sqlite3.Connection, video_id: int, perfil: Perfil) -> Calculo:
    """Cálculo completo sin escribir nada. Lanza Conflicto si los análisis no están completos."""
    entradas = analisis.entradas_para_scoring(conexion, video_id)
    duracion_ms = videos.datos_para_analisis(conexion, video_id).duracion_ms or 0
    n = math.ceil(duracion_ms / 1000)
    if n <= 0:
        raise SolicitudInvalida("No se conoce la duración del video.")
    car = caracteristicas.calcular(
        _serie(entradas, n), perfil.episodios.max_separacion_s, perfil.episodios.max_duracion_s
    )
    normalizadas: dict[str, np.ndarray] = {}
    normas: dict[str, dict[str, Any]] = {}
    for clave, valores in car.crudas.items():
        if clave == "episodios_escena":
            normalizadas[clave] = valores
            normas[clave] = {"binaria": True}
        else:
            normalizadas[clave], normas[clave] = normalizacion.normalizar(valores)
    pesos = {clave: float(getattr(perfil.pesos, clave)) for clave in CARACTERISTICAS}
    efectivos = puntuacion.pesos_efectivos(pesos, [c for c in CARACTERISTICAS if c in normalizadas])
    curva = puntuacion.puntuacion_por_segundo(normalizadas, efectivos)
    suave = puntuacion.suavizar(curva)
    pausa = car.silencio_cobertura >= 0.5

    def evaluar(inicio_s: int, fin_s: int) -> puertas.Evaluacion:
        return puertas.evaluar(inicio_s, fin_s, car, normalizadas, efectivos, perfil)

    propuestos, rechazados = generador.generar(suave, evaluar, pausa, perfil)
    return Calculo(
        perfil=perfil,
        entradas=entradas,
        n=n,
        caracteristicas=car,
        normalizadas=normalizadas,
        normas=normas,
        efectivos=efectivos,
        curva=curva,
        suave=suave,
        propuestos=propuestos,
        rechazados=rechazados,
    )


def _leer_json(texto: str) -> Any:
    return json.loads(texto)


def _redondear(serie: np.ndarray) -> list[float]:
    return [round(float(x), 6) for x in serie]


def _traza(analisis_entrada: dict[str, Any]) -> dict[str, Any]:
    return {
        "analisis_id": analisis_entrada["analisis_id"],
        "version": analisis_entrada["version"],
        "parametros_hash": analisis_entrada["parametros_hash"],
        "implementacion_sha256": analisis_entrada["implementacion_sha256"],
    }


def _acotar(valor: float) -> float:
    return min(100.0, max(0.0, round(float(valor), 6)))


def _fila_candidato(
    generacion_id: int,
    video_id: int,
    evaluacion,
    razon: str,
    nivel: str | None,
    origen: str,
    motivo: str | None,
) -> dict[str, Any]:
    return {
        "generacion_id": generacion_id,
        "video_id": video_id,
        "origen": origen,
        "motivo_rechazo": motivo,
        "inicio_ms": evaluacion.inicio_s * 1000,
        "fin_ms": evaluacion.fin_s * 1000,
        "puntuacion": _acotar(evaluacion.puntuacion),
        "nivel": nivel,
        "razon": razon[:500],
        "desglose_json": canonico(evaluacion.desglose),
        "familias_json": canonico(evaluacion.familias),
        "eventos_json": canonico(
            [{"tipo": "cambio_escena", "inicio_s": s} for s in evaluacion.escenas_inicio_s][:MAXIMO_EVENTOS]
        ),
        "advertencias_json": "[]",
        "estado_revision": "pendiente",
    }


def _documento(gen_id: int, video_id: int, creado: str, calculo: Calculo) -> dict[str, Any]:
    car = calculo.caracteristicas
    e = calculo.entradas
    return {
        "generacion_id": gen_id,
        "video_id": video_id,
        "creado": creado,
        "algoritmo_version": puntuacion.ALGORITMO_VERSION,
        "perfil": {
            "id": calculo.perfil.id,
            "version": calculo.perfil.version,
            "config_hash": hash_configuracion(calculo.perfil),
        },
        "entradas_digest": e["digest"],
        "analisis": {"audio": _traza(e["audio"]), "video": _traza(e["video"])},
        "pesos_efectivos": calculo.efectivos,
        "normalizacion": calculo.normas,
        "duracion_s": calculo.n,
        "caracteristicas_normalizadas": {k: _redondear(v) for k, v in calculo.normalizadas.items()},
        "caracteristicas_crudas": {k: _redondear(v) for k, v in car.crudas.items()},
        "puntuacion_bruta": _redondear(calculo.curva),
        "puntuacion_suavizada": _redondear(calculo.suave),
        "episodios": [
            {"inicio_s": ep.inicio_s, "fin_s": ep.fin_s, "detecciones": ep.detecciones, "tipo": ep.tipo}
            for ep in car.episodios
        ],
        "senales_originales": {"audio": e["audio"]["senales"], "video": e["video"]["senales"]},
    }


def persistir(
    conexion: sqlite3.Connection,
    raiz: RaizDatos,
    video_id: int,
    trabajo_id: int,
    calculo: Calculo,
) -> int:
    """Escribe la generación, su archivo de características y sus candidatos. Se llama dentro de la transacción
    que confirma el segmento. Si algo falla, la transacción se deshace y el archivo parcial se borra."""
    ahora = trabajos.ahora_iso()
    e = calculo.entradas
    perfil = calculo.perfil
    gen_id = repository.insertar_generacion(
        conexion,
        {
            "video_id": video_id,
            "trabajo_id": trabajo_id,
            "perfil_id": perfil.id,
            "perfil_version": perfil.version,
            "config_hash": hash_configuracion(perfil),
            "config_json": canonico(perfil.model_dump(mode="json")),
            "algoritmo_version": puntuacion.ALGORITMO_VERSION,
            "analisis_audio_id": e["audio"]["analisis_id"],
            "version_audio": e["audio"]["version"],
            "parametros_hash_audio": e["audio"]["parametros_hash"],
            "implementacion_audio": e["audio"]["implementacion_sha256"],
            "analisis_video_id": e["video"]["analisis_id"],
            "version_video": e["video"]["version"],
            "parametros_hash_video": e["video"]["parametros_hash"],
            "implementacion_video": e["video"]["implementacion_sha256"],
            "entradas_digest": e["digest"],
            "caracteristicas_activas_json": canonico(list(calculo.efectivos)),
            "pesos_efectivos_json": canonico(calculo.efectivos),
            "normalizacion_json": canonico(calculo.normas),
            "creado": ahora,
        },
    )
    texto = canonico(_documento(gen_id, video_id, ahora, calculo)).encode("utf-8")
    relativo = f"work/{video_id}/scoring/{gen_id}.json"
    destino = raiz.resolver(relativo)
    temporal = destino.with_name(destino.name + ".tmp")
    try:
        destino.parent.mkdir(parents=True, exist_ok=True)
        temporal.write_bytes(texto)
        os.replace(temporal, destino)
        repository.fijar_archivo(conexion, gen_id, relativo, hashlib.sha256(texto).hexdigest())
        razon_por_defecto = ""
        for candidato in calculo.propuestos:
            repository.insertar_candidato(
                conexion,
                _fila_candidato(gen_id, video_id, candidato.evaluacion, candidato.razon, candidato.nivel, "propuesto", None),
            )
        for rechazo in calculo.rechazados:
            razon = generador.razon_de(rechazo.evaluacion) if rechazo.evaluacion else razon_por_defecto
            repository.insertar_candidato(
                conexion,
                _fila_candidato(gen_id, video_id, rechazo.evaluacion, razon, None, "rechazado", rechazo.motivo),
            )
    except BaseException:
        temporal.unlink(missing_ok=True)
        destino.unlink(missing_ok=True)
        raise
    return gen_id


def crear(conexion: sqlite3.Connection, video_id: int, perfil_id: str, perfiles: dict[str, Perfil]) -> int:
    """Encola una generación. Valida el video, el perfil y que los análisis estén completos."""
    if not videos.existe(conexion, video_id):
        raise NoEncontrado("El video no existe.")
    if perfil_id not in perfiles:
        raise NoEncontrado("El perfil no existe.")
    analisis.entradas_para_scoring(conexion, video_id)
    duracion_ms = videos.datos_para_analisis(conexion, video_id).duracion_ms or 0
    if duracion_ms <= 0:
        raise SolicitudInvalida("No se conoce la duración del video.")
    return trabajos.crear(
        conexion,
        TIPO_TRABAJO,
        {"video_id": video_id, "perfil_id": perfil_id},
        [(TIPO_SEGMENTO, 0, 0, duracion_ms)],
    )


def preparar_eliminacion(conexion: sqlite3.Connection, video_id: int) -> None:
    """Lanza Conflicto si hay una generación en curso para el video. Lo llama el borrado de videos."""
    for trabajo_id in repository.trabajos_de_video(conexion, video_id):
        if trabajos.estado(conexion, trabajo_id) in ESTADOS_TRABAJO_ACTIVO:
            raise Conflicto("Hay una generación de candidatos en curso para este video. Espere a que termine.")


def borrar_archivos_derivados(raiz: RaizDatos, video_id: int) -> None:
    """Borra la carpeta de características del video tras confirmar el borrado en la base. Un fallo se registra."""
    try:
        carpeta = raiz.resolver(f"work/{video_id}/scoring")
        if carpeta.exists():
            shutil.rmtree(carpeta)
    except OSError:
        log.warning("No se pudieron borrar los archivos de características del video %s.", video_id)


def _integridad(raiz: RaizDatos, fila) -> str:
    if fila["archivo_relativo"] is None:
        return "sin_archivo"
    ruta = raiz.resolver(fila["archivo_relativo"])
    if not ruta.exists():
        return "ausente"
    digest = hashlib.sha256(ruta.read_bytes()).hexdigest()
    return "ok" if digest == fila["archivo_sha256"] else "alterado"


def _entradas_vigentes(conexion: sqlite3.Connection, video_id: int, digest: str) -> bool | None:
    try:
        return analisis.entradas_para_scoring(conexion, video_id)["digest"] == digest
    except Conflicto:
        return None


def _resumen(conexion: sqlite3.Connection, fila) -> dict[str, Any]:
    conteo = repository.contar_candidatos(conexion, fila["id"])
    return {
        "id": fila["id"],
        "video_id": fila["video_id"],
        "perfil_id": fila["perfil_id"],
        "perfil_version": fila["perfil_version"],
        "config_hash": fila["config_hash"],
        "algoritmo_version": fila["algoritmo_version"],
        "entradas_digest": fila["entradas_digest"],
        "creado": fila["creado"],
        "candidatos_propuestos": conteo["propuesto"],
        "candidatos_rechazados": conteo["rechazado"],
    }


def listar(conexion: sqlite3.Connection, video_id: int) -> list[dict[str, Any]]:
    if not videos.existe(conexion, video_id):
        raise NoEncontrado("El video no existe.")
    return [_resumen(conexion, fila) for fila in repository.listar_generaciones(conexion, video_id)]


def detalle(conexion: sqlite3.Connection, raiz: RaizDatos, generacion_id: int) -> dict[str, Any]:
    fila = repository.obtener_generacion(conexion, generacion_id)
    if fila is None:
        raise NoEncontrado("La generación no existe.")
    datos = _resumen(conexion, fila)
    datos.update(
        {
            "analisis_audio_id": fila["analisis_audio_id"],
            "version_audio": fila["version_audio"],
            "parametros_hash_audio": fila["parametros_hash_audio"],
            "implementacion_audio": fila["implementacion_audio"],
            "analisis_video_id": fila["analisis_video_id"],
            "version_video": fila["version_video"],
            "parametros_hash_video": fila["parametros_hash_video"],
            "implementacion_video": fila["implementacion_video"],
            "pesos_efectivos": _leer_json(fila["pesos_efectivos_json"]),
            "normalizacion": _leer_json(fila["normalizacion_json"]),
            "archivo_relativo": fila["archivo_relativo"],
            "archivo_sha256": fila["archivo_sha256"],
            "integridad": _integridad(raiz, fila),
            "entradas_vigentes": _entradas_vigentes(conexion, fila["video_id"], fila["entradas_digest"]),
        }
    )
    return datos


def candidatos(
    conexion: sqlite3.Connection, generacion_id: int, origen: str | None
) -> list[dict[str, Any]]:
    if repository.obtener_generacion(conexion, generacion_id) is None:
        raise NoEncontrado("La generación no existe.")
    return [
        {
            "id": fila["id"],
            "origen": fila["origen"],
            "motivo_rechazo": fila["motivo_rechazo"],
            "inicio_ms": fila["inicio_ms"],
            "fin_ms": fila["fin_ms"],
            "duracion_ms": fila["fin_ms"] - fila["inicio_ms"],
            "puntuacion": fila["puntuacion"],
            "nivel": fila["nivel"],
            "razon": fila["razon"],
            "desglose": _leer_json(fila["desglose_json"]),
            "familias": _leer_json(fila["familias_json"]),
            "eventos": _leer_json(fila["eventos_json"]),
            "estado_revision": fila["estado_revision"],
        }
        for fila in repository.listar_candidatos(conexion, generacion_id, origen)
    ]

