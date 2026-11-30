import { solicitarApi } from "./cliente";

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
  creado: string;
};

export type HistorialContenido = {
  candidato_id: number;
  estado_revision: "pendiente" | "aceptado" | "descartado";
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
