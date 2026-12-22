import { solicitarApi } from "./cliente";

/** Flujo de producción (D-105). El backend calcula cada estado con los datos reales; aquí solo se muestran. */
export type EstadoEtapa = "completado" | "en_progreso" | "no_iniciado" | "no_disponible" | "atencion" | "error";

export type IdEtapa =
  | "importado"
  | "audio"
  | "video"
  | "contexto_visual"
  | "transcripcion"
  | "seleccion"
  | "revision"
  | "edicion"
  | "contenido"
  | "exportacion";

export type EtapaProduccion = {
  id: IdEtapa;
  titulo: string;
  estado: EstadoEtapa;
  detalle: string;
  fecha: string | null;
  opcional: boolean;
  /** Hay un resultado utilizable aunque se esté calculando otro. */
  resultado: boolean;
  progreso: number | null;
  /** Con "en_progreso": el trabajo espera en la cola y todavía no se ejecuta. Opcional: respuestas anteriores no lo incluyen. */
  en_cola?: boolean;
};

export type DestinoAccion = "procesar" | "seleccion" | "revision" | "editor" | "exportacion" | "biblioteca";

export type AccionSiguiente = {
  codigo: string;
  texto: string;
  destino: DestinoAccion | null;
  candidato_id: number | null;
  generacion_id: number | null;
};

export type ConteosProduccion = {
  detectados: number;
  recomendados: number;
  recomendados_pendientes: number;
  pendientes: number;
  aceptados: number;
  descartados: number;
  editados: number;
  contenido_preparado: number;
  exportados: number;
  en_paquete: number;
};

export type VideoProduccion = {
  id: number;
  nombre: string;
  duracion_segundos: number | null;
  disponible: boolean;
  etapas: EtapaProduccion[];
  conteos: ConteosProduccion;
  en_curso: IdEtapa[];
  siguiente_accion: AccionSiguiente;
  avisos: string[];
};

export type RespuestaProduccion = {
  proyecto: { id: number; nombre: string };
  totales: ConteosProduccion;
  en_curso: boolean;
  videos: VideoProduccion[];
};

export type AccionPaso = "iniciado" | "en_curso" | "sin_cambios" | "omitido" | "error";

export type PasoProcesamiento = {
  paso: "audio" | "video" | "candidatos" | "contexto_visual" | "transcripcion";
  accion: AccionPaso;
  detalle: string | null;
  trabajo_id: number | null;
};

export type OpcionesProcesamiento = { contexto_visual: boolean; transcripcion: boolean };

export function obtenerProduccion(
  proyectoId: number,
  videoId: number | null = null,
  signal?: AbortSignal,
): Promise<RespuestaProduccion> {
  const consulta = videoId !== null ? `?video_id=${videoId}` : "";
  return solicitarApi<RespuestaProduccion>(`proyectos/${proyectoId}/produccion${consulta}`, { signal });
}

/** Encola lo que falta del video en el servidor. Lo ya hecho o en curso no se repite. */
export function procesarVideo(
  videoId: number,
  perfilId: string,
  opciones: OpcionesProcesamiento,
): Promise<{ video_id: number; perfil_id: string; pasos: PasoProcesamiento[] }> {
  return solicitarApi(`videos/${videoId}/produccion`, {
    metodo: "POST",
    cuerpo: { perfil_id: perfilId, ...opciones },
  });
}
