"""Flujo de producción de clips (D-105): estado de cada video y arranque del procesamiento completo.

El estado se calcula al leer con lo que ya guardan los demás módulos (análisis, contexto visual, transcripción,
generaciones, revisión, ajustes, contenido, exportaciones y paquetes). No guarda nada ni crea otra fuente de verdad.
Los clips y sus estados salen de la biblioteca (D-102) y la selección recomendada del selector (D-104), así que las
cifras coinciden con las de esas pantallas.

El procesamiento completo encola, en este orden, el análisis de audio y video, la generación de candidatos, el
contexto visual y la transcripción. La cola ejecuta un trabajo a la vez y por orden de id, así que la generación corre
después del análisis aunque se encole antes de que termine. Todo sigue en el servidor aunque se cierre la pantalla y,
tras un reinicio, la recuperación de la cola reanuda lo interrumpido. Nada se encola dos veces.
"""

import sqlite3
from collections.abc import Callable, Mapping
from typing import Any

from app.core.configuracion import Configuracion
from app.core.errores import Conflicto, NoDisponible, SolicitudInvalida
from app.core.rutas import RaizDatos
from app.jobs import repository as trabajos_repositorio
from app.modules.analisis import repository as analisis_repositorio
from app.modules.analisis import service as analisis
from app.modules.biblioteca import repository as repositorio_biblioteca
from app.modules.biblioteca import service as biblioteca
from app.modules.candidates import repository as repositorio_candidatos
from app.modules.candidates import service as candidatos
from app.modules.contexto_visual import repository as repositorio_contexto
from app.modules.contexto_visual import service as contexto_visual
from app.modules.projects import service as proyectos
from app.modules.seleccion.diversidad import Configuracion as ConfiguracionSeleccion
from app.modules.seleccion.diversidad import seleccionar
from app.modules.transcripcion import repository as repositorio_transcripcion
from app.modules.transcripcion import service as transcripcion
from app.modules.videos import repository as repositorio_videos
from app.modules.videos import service as videos
from app.perfiles.modelo import Perfil

COMPLETADO = biblioteca.COMPLETADO
EN_PROGRESO = biblioteca.EN_PROGRESO
NO_INICIADO = biblioteca.NO_INICIADO
NO_DISPONIBLE = biblioteca.NO_DISPONIBLE
ATENCION = biblioteca.ATENCION
ERROR = "error"

ESTADOS_CONTEXTO_ACTIVOS = ("en_cola", "procesando")
# Etapas cuyo "en progreso" significa un trabajo en la cola (la exportación, solo si hay exportaciones o ZIP en curso).
ETAPAS_CON_TRABAJOS = ("audio", "video", "contexto_visual", "transcripcion", "seleccion")
ESTADOS_TERMINADOS_CON_FALLO = ("fallido", "cancelado")
# Una transcripción que acaba a menos de este margen del final cuenta como del video completo.
MARGEN_COBERTURA_MS = 1000


def _etapa(
    id_: str,
    titulo: str,
    estado: str,
    detalle: str,
    fecha: str | None = None,
    *,
    opcional: bool = False,
    resultado: bool | None = None,
    progreso: int | None = None,
    en_cola: bool = False,
) -> dict[str, Any]:
    return {
        "id": id_,
        "titulo": titulo,
        "estado": estado,
        "detalle": detalle,
        "fecha": fecha,
        "opcional": opcional,
        # Hay un resultado utilizable, aunque se esté calculando otro (por ejemplo, un contexto visual repetido).
        "resultado": estado == COMPLETADO if resultado is None else resultado,
        "progreso": progreso,
        # Solo tiene sentido con "en_progreso": True si el trabajo espera en la cola y todavía no se ejecuta.
        "en_cola": en_cola,
    }


def _plural(n: int, uno: str, varios: str) -> str:
    return f"{n} {uno if n == 1 else varios}"


def _max_fecha(fechas: Mapping[int, str]) -> str | None:
    return max(fechas.values()) if fechas else None


# -- Etapas de procesamiento ----------------------------------------------------------------------------------------


def _trabajo(conexion: sqlite3.Connection, trabajo_id: int | None) -> sqlite3.Row | None:
    """Fila de la cola de un trabajo: dice si está en cola o ejecutándose y su avance real."""
    return None if trabajo_id is None else trabajos_repositorio.obtener(conexion, int(trabajo_id))


def _en_espera(trabajo: sqlite3.Row | None) -> bool:
    """El trabajo está en la cola y todavía no se ejecuta."""
    return trabajo is not None and trabajo["estado"] == "en_cola"


def _en_curso(trabajo: sqlite3.Row | None, progreso_propio: int, que: str) -> tuple[str, int]:
    """Detalle y avance de una etapa en curso. Algunos módulos no actualizan su propio avance durante el trabajo; la
    cola sí, así que se usa el mayor de los dos."""
    if trabajo is not None and trabajo["estado"] == "en_cola":
        return "En cola: empieza cuando terminen los trabajos anteriores.", 0
    progreso = max(progreso_propio, int(trabajo["progreso"]) if trabajo is not None else 0)
    return f"{que} ({progreso} %).", progreso


def _etapa_analizador(conexion: sqlite3.Connection, fila: Any, video_id: int, id_: str, titulo: str, que: str) -> dict[str, Any]:
    if fila is None or fila.estado == "pendiente":
        return _etapa(id_, titulo, NO_INICIADO, f"Falta analizar {que}.")
    if fila.estado == "completado":
        return _etapa(id_, titulo, COMPLETADO, f"{que.capitalize()} analizado.", fila.actualizado)
    if fila.estado == "en_curso":
        crudo = analisis_repositorio.obtener_analisis(conexion, video_id, id_)
        trabajo = _trabajo(conexion, crudo["trabajo_id"] if crudo else None)
        detalle, progreso = _en_curso(trabajo, 0, f"Analizando {que}")
        return _etapa(id_, titulo, EN_PROGRESO, detalle, fila.actualizado, progreso=progreso, en_cola=_en_espera(trabajo))
    return _etapa(id_, titulo, ERROR, fila.error or f"El análisis de {que} no terminó.", fila.actualizado)


def _etapa_contexto(conexion: sqlite3.Connection, video_id: int) -> dict[str, Any]:
    titulo = "Análisis de contexto visual"
    ultimo = repositorio_contexto.ultimo_de_video(conexion, video_id)
    completado = repositorio_contexto.completado_de_video(conexion, video_id)
    hay = completado is not None
    if ultimo is not None and ultimo["estado"] in ESTADOS_CONTEXTO_ACTIVOS:
        trabajo = _trabajo(conexion, ultimo["trabajo_id"])
        detalle, progreso = _en_curso(trabajo, int(ultimo["progreso"]), "Analizando la imagen")
        return _etapa("contexto_visual", titulo, EN_PROGRESO, detalle, ultimo["actualizado"], opcional=True,
                      resultado=hay, progreso=progreso, en_cola=_en_espera(trabajo))
    if hay:
        return _etapa("contexto_visual", titulo, COMPLETADO, "Gameplay, menús y pantallas de carga identificados.",
                      completado["actualizado"], opcional=True)
    if ultimo is not None and ultimo["estado"] in ESTADOS_TERMINADOS_CON_FALLO:
        return _etapa("contexto_visual", titulo, ERROR, ultimo["error"] or "El análisis no terminó.",
                      ultimo["actualizado"], opcional=True)
    return _etapa("contexto_visual", titulo, NO_INICIADO,
                  "Opcional. Mejora la selección y avisa de menús y pantallas de carga.", opcional=True)


def transcripcion_completa(fila: sqlite3.Row, duracion_ms: int | None) -> bool:
    """La transcripción cubre todo el video (o no se conoce la duración para comprobarlo)."""
    return int(fila["inicio_ms"]) == 0 and (duracion_ms is None or int(fila["fin_ms"]) >= duracion_ms - MARGEN_COBERTURA_MS)


def _etapa_transcripcion(conexion: sqlite3.Connection, video_id: int, duracion_ms: int | None) -> dict[str, Any]:
    titulo = "Transcripción"
    activa = repositorio_transcripcion.activa_de_video(conexion, video_id)
    completadas = repositorio_transcripcion.completadas_de_video(conexion, video_id)
    completa = next((f for f in completadas if transcripcion_completa(f, duracion_ms)), None)
    if activa is not None:
        trabajo = _trabajo(conexion, activa["trabajo_id"])
        detalle, progreso = _en_curso(trabajo, int(activa["progreso"]), "Transcribiendo")
        return _etapa("transcripcion", titulo, EN_PROGRESO, detalle, activa["actualizado"], opcional=True,
                      resultado=bool(completadas), progreso=progreso, en_cola=_en_espera(trabajo))
    if completa is not None:
        return _etapa("transcripcion", titulo, COMPLETADO, "Hay subtítulos y textos con contexto.",
                      completa["actualizado"], opcional=True)
    if completadas:
        return _etapa("transcripcion", titulo, ATENCION, "Solo se transcribió una parte del video.",
                      completadas[0]["actualizado"], opcional=True, resultado=True)
    ultima = repositorio_transcripcion.listar_de_video(conexion, video_id)
    if ultima and ultima[0]["estado"] in ESTADOS_TERMINADOS_CON_FALLO:
        return _etapa("transcripcion", titulo, ERROR, ultima[0]["error"] or "La transcripción no terminó.",
                      ultima[0]["actualizado"], opcional=True)
    return _etapa("transcripcion", titulo, NO_INICIADO, "Opcional. Sin ella no hay subtítulos.", opcional=True)


def _etapa_seleccion(
    generaciones: list[sqlite3.Row],
    trabajos_gen: list[sqlite3.Row],
    analisis_listo: bool,
    detectados: int,
    recomendados: int,
) -> dict[str, Any]:
    titulo = "Selección recomendada"
    activo = next((t for t in trabajos_gen if t["estado"] in candidatos.ESTADOS_TRABAJO_ACTIVO), None)
    hay = bool(generaciones)
    if activo is not None:
        if activo["estado"] == "ejecutando":
            detalle = "Buscando candidatos."
        elif analisis_listo:
            detalle = "En cola: empieza cuando terminen los trabajos anteriores."
        else:
            detalle = "En cola: se buscarán candidatos al terminar el análisis."
        return _etapa("seleccion", titulo, EN_PROGRESO, detalle, activo["actualizado"], resultado=hay,
                      en_cola=activo["estado"] != "ejecutando")
    ultimo_trabajo = trabajos_gen[0] if trabajos_gen else None
    ultimo_con_generacion = max((int(g["trabajo_id"]) for g in generaciones if g["trabajo_id"] is not None), default=0)
    if (
        ultimo_trabajo is not None
        and ultimo_trabajo["estado"] in ESTADOS_TERMINADOS_CON_FALLO
        and int(ultimo_trabajo["id"]) > ultimo_con_generacion
    ):
        return _etapa("seleccion", titulo, ERROR, ultimo_trabajo["error"] or "La búsqueda de candidatos no terminó.",
                      ultimo_trabajo["actualizado"], resultado=hay)
    if not hay:
        if not analisis_listo:
            return _etapa("seleccion", titulo, NO_DISPONIBLE, "Requiere el análisis de audio y video.")
        return _etapa("seleccion", titulo, NO_INICIADO, "Falta buscar candidatos.")
    detalle = (
        f"{_plural(detectados, 'candidato detectado', 'candidatos detectados')}, "
        f"{_plural(recomendados, 'recomendado', 'recomendados')}."
    )
    return _etapa("seleccion", titulo, COMPLETADO, detalle, generaciones[0]["creado"])


# -- Etapas de trabajo sobre los clips ------------------------------------------------------------------------------


def _etapas_de_clips(conexion: sqlite3.Connection, clips: list[dict[str, Any]]) -> list[dict[str, Any]]:
    ids = [c["id"] for c in clips]
    aceptados = [c for c in clips if c["estado_revision"] == "aceptado"]
    ids_aceptados = [c["id"] for c in aceptados]
    pendientes = sum(1 for c in clips if c["estado_revision"] == "pendiente")
    descartados = sum(1 for c in clips if c["estado_revision"] == "descartado")
    total = len(clips)
    a = len(aceptados)

    if total == 0:
        revision = _etapa("revision", "Revisión", NO_DISPONIBLE, "Aún no hay candidatos que revisar.")
    else:
        estado = COMPLETADO if pendientes == 0 else EN_PROGRESO if a + descartados > 0 else NO_INICIADO
        revision = _etapa(
            "revision", "Revisión", estado,
            f"{_plural(a, 'aceptado', 'aceptados')}, {_plural(descartados, 'descartado', 'descartados')}, "
            f"{_plural(pendientes, 'pendiente', 'pendientes')}.",
            _max_fecha(repositorio_biblioteca.ultimas_fechas(conexion, "revisiones", "creado", ids)),
        )
    if a == 0:
        sin = "Requiere clips aceptados."
        return [
            revision,
            _etapa("edicion", "Edición", NO_DISPONIBLE, sin, opcional=True),
            _etapa("contenido", "Preparación de contenido", NO_DISPONIBLE, sin),
            _etapa("exportacion", "Exportación", NO_DISPONIBLE, sin),
        ]

    editados = sum(1 for c in aceptados if c["edicion"]["estado"] == COMPLETADO)
    edicion = _etapa(
        "edicion", "Edición", COMPLETADO if editados > 0 else NO_INICIADO,
        f"{editados} de {_plural(a, 'aceptado', 'aceptados')} con límites ajustados. Es opcional.",
        _max_fecha(repositorio_biblioteca.ultimas_fechas(conexion, "ajustes_clip", "creado", ids_aceptados)),
        opcional=True,
    )

    preparados = sum(1 for c in aceptados if c["contenido"]["estado"] == COMPLETADO)
    sin_texto = sum(1 for c in aceptados if c["contenido"]["estado"] == ATENCION)
    estado = COMPLETADO if preparados == a else ATENCION if sin_texto else EN_PROGRESO if preparados else NO_INICIADO
    detalle = f"{preparados} de {_plural(a, 'aceptado', 'aceptados')} con título y textos."
    if sin_texto:
        detalle += f" {_plural(sin_texto, 'clip necesita', 'clips necesitan')} texto escrito a mano."
    contenido = _etapa(
        "contenido", "Preparación de contenido", estado, detalle,
        _max_fecha(repositorio_biblioteca.ultimas_fechas(conexion, "contenidos_clip", "creado", ids_aceptados)),
    )

    exportados = sum(1 for c in aceptados if c["exportacion"]["estado"] == COMPLETADO)
    exportando = sum(1 for c in aceptados if c["exportacion"]["estado"] == EN_PROGRESO)
    con_fallo = sum(1 for c in aceptados if c["exportacion"]["estado"] == ATENCION)
    en_paquete = sum(1 for c in aceptados if c["paquete"]["estado"] == COMPLETADO)
    empaquetando = any(c["paquete"]["estado"] == EN_PROGRESO for c in aceptados)
    if exportando or empaquetando:
        estado = EN_PROGRESO
    elif exportados == a:
        estado = COMPLETADO
    elif con_fallo:
        estado = ATENCION
    else:
        estado = EN_PROGRESO if exportados else NO_INICIADO
    detalle = (
        f"{exportados} de {_plural(a, 'aceptado', 'aceptados')} exportados con sus límites actuales; "
        f"{en_paquete} en un paquete ZIP."
    )
    if con_fallo:
        detalle += f" {_plural(con_fallo, 'exportación necesita', 'exportaciones necesitan')} atención."
    fechas_export = [
        f for c in aceptados for f in [c["modificado"]] if c["exportacion"]["estado"] in (COMPLETADO, EN_PROGRESO)
    ]
    exportacion = _etapa("exportacion", "Exportación", estado, detalle, max(fechas_export) if fechas_export else None)
    return [revision, edicion, contenido, exportacion]


# -- Conteos y siguiente acción --------------------------------------------------------------------------------------


def _conteos(clips: list[dict[str, Any]], recomendados: list[int]) -> dict[str, int]:
    por_id = {c["id"]: c for c in clips}
    aceptados = [c for c in clips if c["estado_revision"] == "aceptado"]
    return {
        "detectados": len(clips),
        "recomendados": len(recomendados),
        "recomendados_pendientes": sum(1 for i in recomendados if por_id[i]["estado_revision"] == "pendiente"),
        "pendientes": sum(1 for c in clips if c["estado_revision"] == "pendiente"),
        "aceptados": len(aceptados),
        "descartados": sum(1 for c in clips if c["estado_revision"] == "descartado"),
        "editados": sum(1 for c in aceptados if c["edicion"]["estado"] == COMPLETADO),
        "contenido_preparado": sum(1 for c in aceptados if c["contenido"]["estado"] == COMPLETADO),
        "exportados": sum(1 for c in aceptados if c["exportacion"]["estado"] == COMPLETADO),
        "en_paquete": sum(1 for c in aceptados if c["paquete"]["estado"] == COMPLETADO),
    }


def _accion(codigo: str, texto: str, destino: str | None, candidato: dict[str, Any] | None = None) -> dict[str, Any]:
    """`destino` es una pantalla: procesar, seleccion, revision, editor, exportacion o biblioteca. La URL la arma la
    interfaz con los ids."""
    return {
        "codigo": codigo,
        "texto": texto,
        "destino": destino,
        "candidato_id": candidato["id"] if candidato is not None else None,
        "generacion_id": candidato["generacion_id"] if candidato is not None else None,
    }


def siguiente_accion(
    disponible: bool, etapas: dict[str, dict[str, Any]], clips: list[dict[str, Any]], conteos: dict[str, int]
) -> dict[str, Any]:
    """La acción más útil ahora, por orden del flujo. Las etapas opcionales no bloquean."""
    audio, video, seleccion = etapas["audio"]["estado"], etapas["video"]["estado"], etapas["seleccion"]["estado"]
    if not disponible:
        return _accion("archivo_no_disponible",
                       "El archivo original no está en su ruta. Vuelva a colocarlo para analizar o exportar.", None)
    if ERROR in (audio, video):
        return _accion("reintentar_analisis", "El análisis falló. Vuelva a procesar el video.", "procesar")
    if NO_INICIADO in (audio, video):
        return _accion("procesar", "Procese el video para encontrar los mejores momentos.", "procesar")
    if seleccion == EN_PROGRESO and not clips:
        return _accion("esperar_candidatos",
                       "El video se está procesando. Sigue en segundo plano aunque salga de esta pantalla.", None)
    if EN_PROGRESO in (audio, video):
        return _accion("esperar_analisis",
                       "El análisis sigue en curso. Continúa en segundo plano aunque salga de esta pantalla.", None)
    if seleccion == ERROR and not clips:
        return _accion("reintentar_candidatos", "La búsqueda de candidatos falló. Vuelva a intentarlo.", "procesar")
    if seleccion == NO_INICIADO:
        return _accion("generar_candidatos", "Busque los candidatos del video.", "procesar")
    if not clips:
        return _accion("sin_candidatos", "No se encontraron candidatos con este perfil. Pruebe con otro.", "procesar")

    aceptados = [c for c in clips if c["estado_revision"] == "aceptado"]
    pendientes_rec = conteos["recomendados_pendientes"]
    # Sin nada aceptado, lo primero es revisar lo recomendado. Con clips aceptados se sigue con ellos (texto,
    # exportación, ZIP) y los recomendados que falten se recuerdan como aviso: la persona decide cuántos publicar.
    if pendientes_rec > 0 and not aceptados:
        texto = (
            "Revise el clip recomendado pendiente." if pendientes_rec == 1
            else f"Revise los {pendientes_rec} clips recomendados pendientes."
        )
        return _accion("revisar_recomendados", texto, "seleccion")
    if not aceptados:
        if conteos["pendientes"] > 0:
            return _accion("revisar_candidatos",
                           f"Revise los candidatos: hay {_plural(conteos['pendientes'], 'pendiente', 'pendientes')} y ninguno aceptado.",
                           "revision")
        return _accion("sin_aceptados", "No hay clips aceptados. Revise los descartados o pruebe con otro perfil.",
                       "revision")
    sin_contenido = [c for c in aceptados if c["contenido"]["estado"] != COMPLETADO]
    if sin_contenido:
        return _accion("preparar_contenido",
                       f"Prepare el título y los textos de {_plural(len(sin_contenido), 'clip aceptado', 'clips aceptados')}.",
                       "editor", sin_contenido[0])
    if any(c["exportacion"]["estado"] == EN_PROGRESO or c["paquete"]["estado"] == EN_PROGRESO for c in aceptados):
        return _accion("esperar_exportacion", "La exportación sigue en curso en segundo plano.", "exportacion")
    sin_exportar = [c for c in aceptados if c["exportacion"]["estado"] != COMPLETADO]
    if sin_exportar:
        return _accion("exportar",
                       f"Exporte {_plural(len(sin_exportar), 'clip aceptado', 'clips aceptados')}.", "exportacion")
    if any(c["paquete"]["estado"] != COMPLETADO for c in aceptados):
        return _accion("crear_paquete", "Cree el paquete ZIP con los clips exportados para publicarlos.", "exportacion")
    texto = f"Todo listo: {_plural(len(aceptados), 'clip exportado y empaquetado', 'clips exportados y empaquetados')}."
    if pendientes_rec > 0:
        texto += f" {'Queda' if pendientes_rec == 1 else 'Quedan'} {_plural(pendientes_rec, 'recomendado', 'recomendados')} sin revisar."
    return _accion("listo", texto, "seleccion" if pendientes_rec > 0 else "biblioteca")


def _avisos(etapas: dict[str, dict[str, Any]], hay_clips: bool, conteos: dict[str, int]) -> list[str]:
    avisos = []
    if conteos["aceptados"] > 0 and conteos["recomendados_pendientes"] > 0:
        n = conteos["recomendados_pendientes"]
        avisos.append(f"{'Queda' if n == 1 else 'Quedan'} {_plural(n, 'clip recomendado', 'clips recomendados')} sin revisar.")
    if etapas["contexto_visual"]["estado"] == EN_PROGRESO and hay_clips:
        avisos.append("El contexto visual sigue en curso: la selección recomendada puede cambiar al terminar.")
    if etapas["contexto_visual"]["estado"] in (NO_INICIADO, ERROR) and hay_clips:
        avisos.append("Sin contexto visual la selección no distingue menús ni pantallas de carga.")
    if etapas["transcripcion"]["estado"] in (NO_INICIADO, ERROR):
        avisos.append("Sin transcripción no habrá subtítulos ni textos basados en lo que se dice.")
    return avisos


# -- Estado de un video y del proyecto -------------------------------------------------------------------------------


def _estado_video(conexion: sqlite3.Connection, raiz: RaizDatos, fila: sqlite3.Row, disponible: bool) -> dict[str, Any]:
    video_id = int(fila["id"])
    duracion_ms = int(fila["duracion_segundos"] * 1000) if fila["duracion_segundos"] else None
    por_analizador = {a.analizador: a for a in analisis.listar_analisis(conexion, video_id)}
    audio = _etapa_analizador(conexion, por_analizador.get("audio"), video_id, "audio", "Análisis de audio", "el audio")
    video = _etapa_analizador(conexion, por_analizador.get("video"), video_id, "video", "Análisis de video", "el video")
    analisis_listo = audio["estado"] == COMPLETADO and video["estado"] == COMPLETADO

    clips = biblioteca._clips_de_video(conexion, raiz, fila)
    recomendados = [e["id"] for e in seleccionar(clips, ConfiguracionSeleccion())["seleccion"]] if clips else []
    generaciones = repositorio_candidatos.listar_generaciones(conexion, video_id)
    trabajos_gen = repositorio_candidatos.trabajos_generacion_de_video(conexion, candidatos.TIPO_TRABAJO, video_id)

    importado = _etapa(
        "importado", "Video importado", COMPLETADO if disponible else ATENCION,
        "El video está en el proyecto." if disponible else "El archivo original ya no está en su ruta.",
        fila["creado"], resultado=True,
    )
    lista = [
        importado,
        audio,
        video,
        _etapa_contexto(conexion, video_id),
        _etapa_transcripcion(conexion, video_id, duracion_ms),
        _etapa_seleccion(generaciones, trabajos_gen, analisis_listo, len(clips), len(recomendados)),
        *_etapas_de_clips(conexion, clips),
    ]
    etapas = {e["id"]: e for e in lista}
    conteos = _conteos(clips, recomendados)
    exportando = any(
        c["exportacion"]["estado"] == EN_PROGRESO or c["paquete"]["estado"] == EN_PROGRESO
        for c in clips if c["estado_revision"] == "aceptado"
    )
    return {
        "id": video_id,
        "nombre": fila["nombre"],
        "duracion_segundos": fila["duracion_segundos"],
        "disponible": disponible,
        "etapas": lista,
        "conteos": conteos,
        # Solo etapas con trabajos en la cola. Una revisión a medias o textos a medias no son trabajos en curso.
        "en_curso": [
            e["id"] for e in lista
            if e["estado"] == EN_PROGRESO and (e["id"] in ETAPAS_CON_TRABAJOS or (e["id"] == "exportacion" and exportando))
        ],
        "siguiente_accion": siguiente_accion(disponible, etapas, clips, conteos),
        "avisos": _avisos(etapas, bool(clips), conteos),
    }


def produccion(
    conexion: sqlite3.Connection, raiz: RaizDatos, proyecto_id: int, video_id: int | None = None
) -> dict[str, Any]:
    proyecto = proyectos.obtener(conexion, proyecto_id)
    filas = [v for v in repositorio_videos.listar_por_proyecto(conexion, proyecto_id) if video_id is None or int(v["id"]) == video_id]
    if video_id is not None and not filas:
        raise SolicitudInvalida("El video no pertenece a este proyecto.")
    disponibles = {v.id: v.disponible for v in videos.listar(conexion, proyecto_id)}
    estados = [_estado_video(conexion, raiz, f, disponibles[int(f["id"])]) for f in filas]
    claves = estados[0]["conteos"].keys() if estados else _conteos([], []).keys()
    return {
        "proyecto": {"id": proyecto.id, "nombre": proyecto.nombre},
        "totales": {clave: sum(e["conteos"][clave] for e in estados) for clave in claves},
        "en_curso": any(e["en_curso"] for e in estados),
        "videos": estados,
    }


# -- Procesamiento completo ------------------------------------------------------------------------------------------


def _paso(paso: str, accion: str, detalle: str | None = None, trabajo_id: int | None = None) -> dict[str, Any]:
    """accion: iniciado (trabajo nuevo), en_curso (ya había uno), sin_cambios (ya hecho), omitido o error."""
    return {"paso": paso, "accion": accion, "detalle": detalle, "trabajo_id": trabajo_id}


def procesar(
    conexion: sqlite3.Connection,
    configuracion: Configuracion,
    lanzadores: Mapping[str, Callable],
    configuraciones: Mapping[str, Callable],
    perfiles: dict[str, Perfil],
    video_id: int,
    perfil_id: str,
    con_contexto: bool = True,
    con_transcripcion: bool = True,
) -> dict[str, Any]:
    """Encola todo lo que falta del video. Lo ya hecho o en curso no se repite.

    Un análisis de audio o video que no se puede iniciar (por ejemplo, el archivo no está) corta la petición. Los
    pasos opcionales informan su error sin impedir los demás.
    """
    if perfil_id not in perfiles:
        raise SolicitudInvalida("El perfil no existe.")
    pasos = []
    resultados = analisis.iniciar(conexion, video_id, lanzadores, configuraciones)
    for r in resultados:
        accion = {"iniciado": "iniciado", "en_curso": "en_curso", "sin_cambios": "sin_cambios"}.get(r.accion, ERROR)
        pasos.append(_paso(r.analizador, accion, r.detalle, r.trabajo_id))
    pasos.append(_generacion(conexion, video_id, perfil_id, perfiles, resultados))
    pasos.append(_contexto(conexion, video_id) if con_contexto else _paso("contexto_visual", "omitido"))
    pasos.append(
        _transcripcion(conexion, configuracion, video_id) if con_transcripcion else _paso("transcripcion", "omitido")
    )
    return {"video_id": video_id, "perfil_id": perfil_id, "pasos": pasos}


def _generacion(
    conexion: sqlite3.Connection, video_id: int, perfil_id: str, perfiles: dict[str, Perfil], resultados: list[Any]
) -> dict[str, Any]:
    activo = candidatos.trabajo_activo(conexion, video_id, perfil_id)
    if activo is not None:
        return _paso("candidatos", "en_curso", trabajo_id=activo)
    analizadores = {r.analizador: r.accion for r in resultados}
    if any(analizadores.get(a) not in ("iniciado", "en_curso", "sin_cambios") for a in ("audio", "video")):
        return _paso("candidatos", "omitido", "El análisis de audio o video no se pudo iniciar.")
    sin_reanalisis = all(analizadores[a] == "sin_cambios" for a in ("audio", "video"))
    ya_generado = any(g["perfil_id"] == perfil_id for g in repositorio_candidatos.listar_generaciones(conexion, video_id))
    if sin_reanalisis and ya_generado:
        return _paso("candidatos", "sin_cambios", "Ya hay candidatos con este perfil y el análisis no cambió.")
    try:
        trabajo_id = candidatos.crear(conexion, video_id, perfil_id, perfiles, esperar_analisis=True)
    except (Conflicto, SolicitudInvalida) as error:
        return _paso("candidatos", ERROR, error.mensaje)
    return _paso("candidatos", "iniciado", trabajo_id=trabajo_id)


def _contexto(conexion: sqlite3.Connection, video_id: int) -> dict[str, Any]:
    if repositorio_contexto.completado_de_video(conexion, video_id) is not None:
        return _paso("contexto_visual", "sin_cambios")
    try:
        respuesta = contexto_visual.solicitar(conexion, video_id)
    except SolicitudInvalida as error:
        return _paso("contexto_visual", ERROR, error.mensaje)
    return _paso("contexto_visual", "en_curso" if respuesta["existente"] else "iniciado", trabajo_id=respuesta["trabajo_id"])


def _transcripcion(conexion: sqlite3.Connection, configuracion: Configuracion, video_id: int) -> dict[str, Any]:
    duracion = repositorio_videos.obtener(conexion, video_id)["duracion_segundos"]
    duracion_ms = int(duracion * 1000) if duracion else None
    if any(transcripcion_completa(f, duracion_ms) for f in repositorio_transcripcion.completadas_de_video(conexion, video_id)):
        return _paso("transcripcion", "sin_cambios")
    try:
        respuesta = transcripcion.solicitar(conexion, configuracion, video_id, None, None)
    except (NoDisponible, SolicitudInvalida) as error:
        return _paso("transcripcion", ERROR, error.mensaje)
    return _paso("transcripcion", "en_curso" if respuesta["existente"] else "iniciado", trabajo_id=respuesta["trabajo_id"])
