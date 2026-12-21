import { solicitarApi } from "./cliente";
import type { LimitesClip } from "./tipos";

export type Plataforma = "tiktok" | "youtube_shorts" | "instagram_reels";

/** Texto de una plataforma. `titulo` solo lo usa YouTube Shorts. */
export type TextoPlataforma = {
  titulo: string | null;
  texto: string | null;
  hashtags: string[];
};

export type TextosPorPlataforma = {
  /** True si salen del texto general y nadie los editó para la plataforma. */
  derivado: boolean;
  /** `derivado`: armado del texto general. `generado` o `manual`: texto guardado de la versión vigente. */
  origen?: "derivado" | "generado" | "manual";
  textos: Record<Plataforma, TextoPlataforma>;
};

/** Versión de texto de un candidato. Las filas nunca se modifican: una edición crea otra versión. */
export type VersionContenido = {
  id: number;
  candidato_id: number;
  numero: number;
  /** `generado` por el generador, o `manual` si la persona lo escribió o lo editó. */
  origen: "generado" | "manual";
  /** `senales`: solo datos medidos. `transcripcion`: reservado. `ninguna`: sin datos suficientes. */
  fuente: "senales" | "transcripcion" | "ninguna";
  generador_id: string | null;
  generador_version: string | null;
  perfil_id: string;
  perfil_version: string;
  idioma: string;
  estado: "borrador" | "contexto_insuficiente";
  titulo: string | null;
  descripcion: string | null;
  copy_social: string | null;
  hashtags: string[];
  avisos: string[];
  senales: string[];
  /** Textos por plataforma escritos a mano en esta versión. Null si no hay. */
  plataformas: Partial<Record<Plataforma, TextoPlataforma>> | null;
  /** Número de la versión de la que esta es copia, si se restauró. */
  restaurada_de?: number | null;
  creado: string;
};

export type HistorialContenido = {
  candidato_id: number;
  estado_revision: "pendiente" | "aceptado" | "descartado";
  /** Límites del clip con los que se calculó el contenido (D-095). */
  limites?: LimitesClip;
  /** Límites de ClipperAI para cada texto. Vienen del backend: no se repiten aquí. */
  limites_texto?: Record<Plataforma, { titulo: number; texto: number; hashtags: number }>;
  /** Textos por plataforma de la versión vigente. Null si todavía no hay texto. */
  plataformas: TextosPorPlataforma | null;
  vigente: VersionContenido | null;
  /** True si los datos medidos cambiaron desde que se generó el texto vigente. */
  desactualizado: boolean;
  versiones: VersionContenido[];
};

export type EdicionContenido = {
  titulo: string;
  descripcion: string | null;
  copy_social: string | null;
  hashtags: string[];
  /** Si falta, se conservan los textos por plataforma de la versión anterior. */
  plataformas?: Partial<Record<Plataforma, TextoPlataforma>>;
};

export function obtenerContenido(candidatoId: number): Promise<HistorialContenido> {
  return solicitarApi<HistorialContenido>(`candidatos/${candidatoId}/contenido`);
}

/** Genera una versión nueva con el generador activo. Sirve para la primera vez y para regenerar. */
export function generarContenido(candidatoId: number): Promise<VersionContenido> {
  return solicitarApi<VersionContenido>(`candidatos/${candidatoId}/contenido/generaciones`, { metodo: "POST" });
}

/** Guarda una versión escrita a mano. Conserva la anterior en el historial. */
export function editarContenido(candidatoId: number, edicion: EdicionContenido): Promise<VersionContenido> {
  return solicitarApi<VersionContenido>(`candidatos/${candidatoId}/contenido/ediciones`, {
    metodo: "POST",
    cuerpo: edicion,
  });
}

/** Crea una versión nueva con el contenido de una anterior. El historial no se modifica. */
export function restaurarContenido(candidatoId: number, numero: number): Promise<VersionContenido> {
  return solicitarApi<VersionContenido>(`candidatos/${candidatoId}/contenido/versiones/${numero}/restaurar`, {
    metodo: "POST",
  });
}

export type EstadoSubtitulos = {
  candidato_id: number;
  inicio_ms: number;
  fin_ms: number;
  disponible: boolean;
  cobertura: "completa" | "parcial" | null;
  bloques: number;
  /** Por qué no hay subtítulos. Null si los hay. */
  motivo: string | null;
};

export function obtenerEstadoSubtitulos(candidatoId: number): Promise<EstadoSubtitulos> {
  return solicitarApi<EstadoSubtitulos>(`candidatos/${candidatoId}/subtitulos`);
}

/** Descarga del SRT con los límites vigentes. Solo responde 200 si hay subtítulos. */
export function urlDescargaSubtitulos(candidatoId: number): string {
  return `/api/backend/candidatos/${candidatoId}/subtitulos/archivo`;
}

export type EstadoRecurso = "listo" | "falta" | "opcional";

export type RecursoPublicacion = {
  id: string;
  etiqueta: string;
  estado: EstadoRecurso;
  detalle: string | null;
};

export type EstadoExportacionClip = {
  estado: "listo" | "en_curso" | "fallido" | "otros_limites" | "sin_exportar";
  exportacion_id: number | null;
  bytes: number | null;
  detalle: string | null;
};

/** Vista consolidada del clip para publicar. Todos los estados salen del backend. */
export type PreparacionClip = {
  candidato_id: number;
  video_id: number;
  estado_revision: "pendiente" | "aceptado" | "descartado";
  limites: LimitesClip;
  perfil_id: string;
  nivel: string | null;
  puntuacion: number;
  contenido: {
    numero: number;
    origen: "generado" | "manual";
    fuente: "senales" | "transcripcion" | "ninguna";
    avisos: string[];
    desactualizado: boolean;
  } | null;
  titulo: string | null;
  descripcion: string | null;
  hashtags: string[];
  plataformas: Record<Plataforma, TextoPlataforma> | null;
  subtitulos: EstadoSubtitulos;
  exportaciones: Record<"original" | "vertical_9_16", EstadoExportacionClip>;
  recursos: RecursoPublicacion[];
  faltantes: string[];
  listo_para_paquete: boolean;
};

export function obtenerPreparacion(candidatoId: number): Promise<PreparacionClip> {
  return solicitarApi<PreparacionClip>(`candidatos/${candidatoId}/preparacion`);
}
