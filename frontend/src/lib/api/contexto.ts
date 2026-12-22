import { solicitarApi } from "./cliente";

/** Contexto visual de un video (D-103). Todo lo calcula el backend con resultados guardados. */
export type CategoriaContexto =
  | "gameplay"
  | "menu"
  | "resultados"
  | "espectador"
  | "transicion"
  | "negro"
  | "transporte"
  | "desconocido";

export type Confianza = "baja" | "media" | "alta";

export type IntervaloContexto = {
  inicio_ms: number;
  fin_ms: number;
  categoria: CategoriaContexto;
  confianza: Confianza;
  incierto: boolean;
  senales: string[];
};

export type EstadoAnalisisContexto = {
  estado: "no_analizado" | "en_cola" | "procesando" | "completado" | "fallido" | "cancelado";
  id: number | null;
  progreso: number;
  error: string | null;
  creado?: string;
  actualizado?: string;
  existente?: boolean;
};

export type ContextoVideo = {
  video_id: number;
  ultimo: EstadoAnalisisContexto;
  disponible: boolean;
  analisis?: EstadoAnalisisContexto & { version_clasificador: string; version_muestreo: string };
  resumen?: {
    tiene_hud: boolean;
    zona_hud: string | null;
    fraccion_hud: number;
    segundos_proceso?: number;
    pico_memoria_python_mb?: number;
    fraccion_por_categoria: Partial<Record<CategoriaContexto, number>>;
  };
  intervalos?: IntervaloContexto[];
};

export type AdvertenciaContexto = { id: string; texto: string; confianza: Confianza };

export type ContextoCandidato = {
  candidato_id: number;
  video_id: number;
  ultimo: EstadoAnalisisContexto;
  disponible: boolean;
  inicio_ms?: number;
  fin_ms?: number;
  predominante?: CategoriaContexto;
  fraccion_gameplay?: number;
  composicion_ms?: Partial<Record<CategoriaContexto, number>>;
  confianza?: Confianza;
  advertencias?: AdvertenciaContexto[];
  sugerencias?: { id: string; lado: "inicio" | "fin"; titulo: string; motivo: string; confianza: Confianza; inicio_ms: number; fin_ms: number }[];
  sin_sugerencia?: string[];
  intervalos?: IntervaloContexto[];
};

export const ETIQUETA_CONTEXTO: Readonly<Record<CategoriaContexto, string>> = {
  gameplay: "Gameplay",
  menu: "Menú",
  resultados: "Resultados o repetición",
  espectador: "Espectador",
  transicion: "Transición",
  negro: "Pantalla negra",
  transporte: "Transporte",
  desconocido: "Desconocido",
};

export function solicitarContextoVisual(videoId: number): Promise<EstadoAnalisisContexto> {
  return solicitarApi<EstadoAnalisisContexto>(`videos/${videoId}/contexto-visual`, { metodo: "POST" });
}

export function obtenerContextoVideo(videoId: number, inicioMs?: number, finMs?: number): Promise<ContextoVideo> {
  const p = new URLSearchParams();
  if (inicioMs !== undefined) p.set("inicio_ms", String(Math.max(0, Math.round(inicioMs))));
  if (finMs !== undefined) p.set("fin_ms", String(Math.max(1, Math.round(finMs))));
  const consulta = p.toString();
  return solicitarApi<ContextoVideo>(`videos/${videoId}/contexto-visual${consulta ? `?${consulta}` : ""}`);
}

export function obtenerContextoCandidato(candidatoId: number): Promise<ContextoCandidato> {
  return solicitarApi<ContextoCandidato>(`candidatos/${candidatoId}/contexto-visual`);
}
