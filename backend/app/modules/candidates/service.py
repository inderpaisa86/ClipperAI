"""Generación de candidatos: cálculo, persistencia inmutable y consultas. Lo llama código del servidor.

Una generación se calcula en un trabajo de la cola. Su archivo de características (D-070) se escribe comprimido
en `work/<video_id>/scoring/<generacion_id>.json.gz` (D-074), con el SHA-256 del archivo registrado en la base.
Además guarda su huella lógica (D-073). Nunca se sobrescribe ni se borra por reanalizar: solo lo borra el borrado
del video.
"""

import json
import logging
import math
import sqlite3
import time
from dataclasses import dataclass
from typing import Any

import numpy as np

from app.core.errores import Conflicto, NoEncontrado, SolicitudInvalida
from app.core.rutas import RaizDatos
from app.jobs import service as trabajos
from app.modules.analisis import service as analisis
from app.modules.audio.energia import db_desde_valor
from app.modules.candidates import almacenamiento, generador, huella_logica, repository
from app.modules.scoring import caracteristicas, normalizacion, puertas, puntuacion
from app.modules.scoring.caracteristicas import Caracteristicas, SerieVideo
from app.modules.videos import service as videos
from app.perfiles.modelo import CARACTERISTICAS, Perfil, canonico, hash_configuracion

log = logging.getLogger("clipperai.candidatos")

TIPO_TRABAJO = "generar_candidatos"
TIPO_SEGMENTO = "generacion"
ESTADOS_TRABAJO_ACTIVO = frozenset({"en_cola", "ejecutando"})
MAXIMO_EVENTOS = 20
ADVERTENCIA_NUCLEO_CORTO = "nucleo_corto"
# De los rechazos de cada motivo solo se guardan como fila los de mayor puntuación (D-076).
MUESTRA_RECHAZOS_POR_MOTIVO = 5
# Cómo se puntúa un evento (D-072). Se guarda en cada generación y forma parte de su huella lógica.
AGREGACION = {
    "metodo": "media_de_los_k_mejores_segundos",
    "k": puntuacion.SEGUNDOS_EVENTO,
    "curva": "puntuacion_bruta",
    "ambito": "nucleo_del_evento",
    "nucleo": "curva_suavizada_mayor_o_igual_que_la_mitad_del_pico_acotada_por_valles",
    "nucleo_corto": "segundos_faltantes_cuentan_cero",
    "desempate": "segundo_mas_temprano",
    "picos_minimo_curva_suavizada": puntuacion.PISO_PICOS,
}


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

    def evaluar(inicio_s: int, fin_s: int, nucleo: tuple[int, int]) -> puertas.Evaluacion:
        return puertas.evaluar(inicio_s, fin_s, car, normalizadas, efectivos, perfil, nucleo, curva)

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
        "nucleo_inicio_ms": evaluacion.nucleo_inicio_s * 1000,
        "nucleo_fin_ms": evaluacion.nucleo_fin_s * 1000,
        "segundos_evento_json": canonico(list(evaluacion.segundos_evento)),
        "puntuacion": _acotar(evaluacion.puntuacion),
        "nivel": nivel,
        "razon": razon[:500],
        "desglose_json": canonico(evaluacion.desglose),
        "familias_json": canonico(evaluacion.familias),
        "eventos_json": canonico(
            [{"tipo": "cambio_escena", "inicio_s": s} for s in evaluacion.escenas_inicio_s][:MAXIMO_EVENTOS]
        ),
        "advertencias_json": canonico([ADVERTENCIA_NUCLEO_CORTO] if evaluacion.nucleo_corto else []),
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
        "agregacion": AGREGACION,
        "rechazos": resumen_rechazos(calculo),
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


def _estadisticas(valores: list[float]) -> dict[str, float | int]:
    serie = np.array(valores, dtype=float)
    p50, p90, p99 = (float(x) for x in np.percentile(serie, [50, 90, 99]))
    return {
        "cantidad": len(valores),
        "minimo": round(float(serie.min()), 3),
        "maximo": round(float(serie.max()), 3),
        "media": round(float(serie.mean()), 3),
        "p50": round(p50, 3),
        "p90": round(p90, 3),
        "p99": round(p99, 3),
    }


def resumen_rechazos(calculo: Calculo) -> dict[str, Any]:
    """Conteo y estadísticas de puntuación de los rechazos, por motivo y en total (D-076)."""
    por_motivo: dict[str, list[float]] = {}
    for rechazo in calculo.rechazados:
        por_motivo.setdefault(rechazo.motivo, []).append(_acotar(rechazo.evaluacion.puntuacion))
    todos = [valor for valores in por_motivo.values() for valor in valores]
    return {
        "total": len(todos),
        "muestra_maxima_por_motivo": MUESTRA_RECHAZOS_POR_MOTIVO,
        "por_motivo": {motivo: _estadisticas(v) for motivo, v in sorted(por_motivo.items())},
        "global": _estadisticas(todos) if todos else None,
    }


def _filas_candidatos(generacion_id: int, video_id: int, calculo: Calculo) -> list[dict[str, Any]]:
    """Todos los propuestos y, de los rechazados, los de mayor puntuación de cada motivo (D-076).

    El resto de los rechazos queda solo en el resumen: conteo y estadísticas por motivo.
    """
    filas = [
        _fila_candidato(generacion_id, video_id, c.evaluacion, c.razon, c.nivel, "propuesto", None)
        for c in calculo.propuestos
    ]
    por_motivo: dict[str, list] = {}
    for rechazo in calculo.rechazados:
        por_motivo.setdefault(rechazo.motivo, []).append(rechazo)
    for motivo in sorted(por_motivo):
        mejores = sorted(por_motivo[motivo], key=lambda r: (-r.evaluacion.puntuacion, r.evaluacion.inicio_s))
        for rechazo in mejores[:MUESTRA_RECHAZOS_POR_MOTIVO]:
            filas.append(
                _fila_candidato(
                    generacion_id, video_id, rechazo.evaluacion, generador.razon_de(rechazo.evaluacion),
                    None, "rechazado", rechazo.motivo,
                )
            )
    return filas

def _huella_logica(calculo: Calculo, filas: list[dict[str, Any]]) -> str:
    """Huella del contenido lógico de la generación (D-073). No incluye ids, fechas ni rutas."""
    candidatos = [
        {
            "origen": f["origen"],
            "motivo_rechazo": f["motivo_rechazo"],
            "inicio_ms": f["inicio_ms"],
            "fin_ms": f["fin_ms"],
            "nucleo_inicio_ms": f["nucleo_inicio_ms"],
            "nucleo_fin_ms": f["nucleo_fin_ms"],
            "segundos_evento": _leer_json(f["segundos_evento_json"]),
            "puntuacion": f["puntuacion"],
            "nivel": f["nivel"],
            "desglose": _leer_json(f["desglose_json"]),
            "familias": _leer_json(f["familias_json"]),
            "advertencias": _leer_json(f["advertencias_json"]),
        }
        for f in filas
    ]
    return huella_logica.calcular(
        huella_logica.contenido_logico(
            algoritmo_version=puntuacion.ALGORITMO_VERSION,
            agregacion=AGREGACION,
            perfil={
                "id": calculo.perfil.id,
                "version": calculo.perfil.version,
                "config_hash": hash_configuracion(calculo.perfil),
            },
            entradas_digest=calculo.entradas["digest"],
            pesos_efectivos=calculo.efectivos,
            normalizacion=calculo.normas,
            duracion_s=calculo.n,
            puntuacion_bruta=calculo.curva,
            puntuacion_suavizada=calculo.suave,
            candidatos=candidatos,
            rechazos=resumen_rechazos(calculo),
        )
    )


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
    filas = _filas_candidatos(0, video_id, calculo)
    rechazos = resumen_rechazos(calculo)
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
            "huella_logica": _huella_logica(calculo, filas),
            "agregacion_json": canonico(AGREGACION),
            "rechazos_resumen_json": canonico(rechazos),
            "creado": ahora,
        },
    )
    texto = canonico(_documento(gen_id, video_id, ahora, calculo)).encode("utf-8")
    almacenado = almacenamiento.comprimir(texto)
    relativo = almacenamiento.ruta_relativa(video_id, gen_id)
    destino = raiz.resolver(relativo)
    try:
        almacenamiento.escribir(raiz, relativo, almacenado)
        repository.fijar_archivo(conexion, gen_id, relativo, almacenamiento.sha256(almacenado))
        for fila in filas:
            fila["generacion_id"] = gen_id
            repository.insertar_candidato(conexion, fila)
    except BaseException:
        destino.unlink(missing_ok=True)
        raise
    return gen_id

def trabajo_activo(conexion: sqlite3.Connection, video_id: int, perfil_id: str | None = None) -> int | None:
    """Id del trabajo de generación en cola o en curso del video (y del perfil, si se indica)."""
    for fila in repository.trabajos_generacion_de_video(conexion, TIPO_TRABAJO, video_id, perfil_id):
        if fila["estado"] in ESTADOS_TRABAJO_ACTIVO:
            return int(fila["id"])
    return None


def _exigir_analisis_completo_o_en_curso(conexion: sqlite3.Connection, video_id: int) -> None:
    """Para encolar una generación detrás de un análisis que aún corre (D-105). La cola ejecuta los trabajos de uno
    en uno y por orden de id, así que la generación se ejecuta después del análisis. Si el análisis falla, la
    generación falla al calcular con el mensaje de qué análisis falta."""
    estados = {a.analizador: a.estado for a in analisis.listar_analisis(conexion, video_id)}
    for identificador in ("audio", "video"):
        if estados.get(identificador) not in ("completado", "en_curso"):
            raise Conflicto(f"El análisis de {identificador} no está completo ni en curso.")


def crear(
    conexion: sqlite3.Connection,
    video_id: int,
    perfil_id: str,
    perfiles: dict[str, Perfil],
    esperar_analisis: bool = False,
) -> int:
    """Encola una generación. Valida el video, el perfil y que los análisis estén completos.

    Si ya hay una generación en cola o en curso para el mismo video y perfil, devuelve ese trabajo en lugar de crear
    otro (D-105). Con `esperar_analisis` admite análisis todavía en curso.
    """
    if not videos.existe(conexion, video_id):
        raise NoEncontrado("El video no existe.")
    if perfil_id not in perfiles:
        raise NoEncontrado("El perfil no existe.")
    activo = trabajo_activo(conexion, video_id, perfil_id)
    if activo is not None:
        return activo
    if esperar_analisis:
        _exigir_analisis_completo_o_en_curso(conexion, video_id)
    else:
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


def borrar_archivos_derivados(raiz: RaizDatos, video_id: int) -> int:
    """Borra los archivos de características del video tras confirmar el borrado en la base (D-075).

    Devuelve cuántos borró. Un fallo no se propaga: la fila ya no existe, y el archivo que no se borre queda
    huérfano hasta la limpieza de arranque (`limpiar_derivados_huerfanos`).
    """
    try:
        borrados, fallidos = almacenamiento.borrar_de_video(raiz, video_id)
    except OSError:
        log.warning("No se pudieron revisar los archivos de características del video %s. Quedan para la limpieza de arranque.", video_id)
        return 0
    if fallidos:
        log.warning(
            "No se pudieron borrar %s archivos de características del video %s. Quedan para la limpieza de arranque.",
            fallidos,
            video_id,
        )
    return borrados


def limpiar_derivados_huerfanos(conexion: sqlite3.Connection, raiz: RaizDatos, ahora_s: float | None = None) -> int:
    """Retira archivos de características sin fila en la base. Se llama al arrancar el backend (D-075).

    Borra los de videos que ya no existen y, en videos que existen, los que ninguna generación registra y
    llevan más de una hora sin modificarse. Nunca toca un original. Devuelve cuántos archivos borró.
    """
    existentes = videos.ids_existentes(conexion)
    registrados = repository.archivos_registrados(conexion)
    try:
        borrados, fallidos = almacenamiento.barrer_huerfanos(
            raiz, existentes, registrados, time.time() if ahora_s is None else ahora_s
        )
    except OSError:
        log.warning("No se pudo completar la limpieza de archivos de características huérfanos.")
        return 0
    if fallidos:
        log.warning("%s archivos de características huérfanos no se pudieron borrar. Se reintentará al arrancar.", fallidos)
    return borrados


def _integridad(raiz: RaizDatos, fila) -> str:
    """Compara el SHA-256 del archivo almacenado con el de la base. No descomprime."""
    if fila["archivo_relativo"] is None:
        return "sin_archivo"
    ruta = raiz.resolver(fila["archivo_relativo"])
    if not ruta.exists():
        return "ausente"
    return "ok" if almacenamiento.sha256(ruta.read_bytes()) == fila["archivo_sha256"] else "alterado"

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
        "huella_logica": fila["huella_logica"],
        "creado": fila["creado"],
        "candidatos_propuestos": conteo["propuesto"],
        "revision": repository.contar_revisiones_de_generacion(conexion, fila["id"]),
        "candidatos_rechazados": _leer_json(fila["rechazos_resumen_json"])["total"],
        "rechazos_guardados_como_muestra": conteo["rechazado"],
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
            "agregacion": _leer_json(fila["agregacion_json"]),
            "rechazos": _leer_json(fila["rechazos_resumen_json"]),
            "pesos_efectivos": _leer_json(fila["pesos_efectivos_json"]),
            "normalizacion": _leer_json(fila["normalizacion_json"]),
            "archivo_relativo": fila["archivo_relativo"],
            "archivo_sha256": fila["archivo_sha256"],
            "integridad": _integridad(raiz, fila),
            "entradas_vigentes": _entradas_vigentes(conexion, fila["video_id"], fila["entradas_digest"]),
        }
    )
    return datos


def candidato_a_dict(fila) -> dict[str, Any]:
    return {
        "id": fila["id"],
        "generacion_id": fila["generacion_id"],
        "origen": fila["origen"],
        "motivo_rechazo": fila["motivo_rechazo"],
        "inicio_ms": fila["inicio_ms"],
        "fin_ms": fila["fin_ms"],
        "duracion_ms": fila["fin_ms"] - fila["inicio_ms"],
        "nucleo_inicio_ms": fila["nucleo_inicio_ms"],
        "nucleo_fin_ms": fila["nucleo_fin_ms"],
        "segundos_evento": _leer_json(fila["segundos_evento_json"]),
        "advertencias": _leer_json(fila["advertencias_json"]),
        "puntuacion": fila["puntuacion"],
        "nivel": fila["nivel"],
        "razon": fila["razon"],
        "desglose": _leer_json(fila["desglose_json"]),
        "familias": _leer_json(fila["familias_json"]),
        "eventos": _leer_json(fila["eventos_json"]),
        "estado_revision": fila["estado_revision"],
    }


def candidatos(
    conexion: sqlite3.Connection, generacion_id: int, origen: str | None
) -> list[dict[str, Any]]:
    if repository.obtener_generacion(conexion, generacion_id) is None:
        raise NoEncontrado("La generación no existe.")
    return [candidato_a_dict(fila) for fila in repository.listar_candidatos(conexion, generacion_id, origen)]

def candidato_para_exportacion(conexion: sqlite3.Connection, candidato_id: int) -> dict[str, Any]:
    """Datos de un candidato aceptado, listos para exportar. Lanza Conflicto si no está aceptado (D-078)."""
    fila = repository.obtener_candidato(conexion, candidato_id)
    if fila is None:
        raise NoEncontrado("El candidato no existe.")
    if fila["origen"] != "propuesto":
        raise Conflicto("Solo se exportan candidatos propuestos.")
    if fila["estado_revision"] != "aceptado":
        raise Conflicto("Solo se exportan candidatos aceptados.")
    return {
        "candidato_id": fila["id"],
        "video_id": fila["video_id"],
        "generacion_id": fila["generacion_id"],
        "inicio_ms": fila["inicio_ms"],
        "fin_ms": fila["fin_ms"],
    }


def detalle_candidato(conexion: sqlite3.Connection, candidato_id: int) -> dict[str, Any]:
    """Un candidato con el perfil de su generación. Solo lectura: lo usa el módulo de contenido (D-079)."""
    fila = repository.obtener_candidato(conexion, candidato_id)
    if fila is None:
        raise NoEncontrado("El candidato no existe.")
    generacion = repository.obtener_generacion(conexion, fila["generacion_id"])
    datos = candidato_a_dict(fila)
    datos["video_id"] = fila["video_id"]
    datos["perfil_id"] = generacion["perfil_id"]
    datos["perfil_version"] = generacion["perfil_version"]
    return datos
