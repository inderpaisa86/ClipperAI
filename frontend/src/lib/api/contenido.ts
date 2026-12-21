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
  creado: string;
};

export type HistorialContenido = {
  candidato_id: number;
  estado_revision: "pendiente" | "aceptado" | "descartado";
  /** Límites del clip con los que se calculó el contenido (D-095). */
  limites?: LimitesClip;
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
