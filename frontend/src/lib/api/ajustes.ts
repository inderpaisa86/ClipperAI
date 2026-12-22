import { solicitarApi } from "./cliente";
import type { LimitesClip } from "./tipos";

export type OrigenAjuste = "manual" | "sugerencia" | "restaurado";

/** Una fila del historial de ajustes. Nunca se modifica: guardar o restaurar añade otra. */
export type RegistroAjuste = {
  id: number;
  numero: number;
  origen: OrigenAjuste;
  inicio_ms: number;
  fin_ms: number;
  duracion_ms: number;
  detalle: string | null;
  creado: string;
};

export type AjusteClip = LimitesClip & {
  candidato_id: number;
  video_id: number;
  duracion_video_ms: number | null;
  /** Del más reciente al más antiguo. */
  historial: RegistroAjuste[];
};

export type TipoSugerencia = "negro" | "estatico" | "transicion" | "silencio" | "contexto";

export type SugerenciaRecorte = {
  id: string;
  tipo: TipoSugerencia;
  lado: "inicio" | "fin";
  titulo: string;
  motivo: string;
  senales: string[];
  inicio_ms: number;
  fin_ms: number;
  duracion_ms: number;
  ahorro_ms: number;
  /** True si el corte entra en el núcleo del evento (más amplio que la zona protegida). */
  entra_en_nucleo: boolean;
  /** Solo en las sugerencias del contexto visual (D-103). */
  confianza?: "baja" | "media" | "alta";
};

export type SugerenciasRecorte = {
  candidato_id: number;
  inicio_ms: number;
  fin_ms: number;
  /** Segundos clave del evento con un segundo de margen. Ninguna sugerencia entra en ella. */
  zona_protegida: { inicio_ms: number; fin_ms: number };
  nucleo: { inicio_ms: number; fin_ms: number };
  sugerencias: SugerenciaRecorte[];
  limitaciones: { id: string; motivo: string }[];
  senales_de_video_disponibles: boolean;
  /** True si el video tiene análisis de contexto visual (D-103). */
  contexto_visual_disponible?: boolean;
};

export function obtenerAjuste(candidatoId: number): Promise<AjusteClip> {
  return solicitarApi<AjusteClip>(`candidatos/${candidatoId}/ajuste`);
}

/**
 * Guarda límites nuevos. `numeroEsperado` es el número de ajuste que la persona veía: si cambió desde otra
 * pestaña, el backend responde 409 y no se pisa su trabajo.
 */
export function guardarAjuste(
  candidatoId: number,
  inicioMs: number,
  finMs: number,
  origen: Exclude<OrigenAjuste, "restaurado">,
  detalle: string | null,
  numeroEsperado: number,
): Promise<AjusteClip> {
  return solicitarApi<AjusteClip>(`candidatos/${candidatoId}/ajustes`, {
    metodo: "POST",
    cuerpo: {
      inicio_ms: inicioMs,
      fin_ms: finMs,
      origen,
      ...(detalle !== null ? { detalle } : {}),
      numero_esperado: numeroEsperado,
    },
  });
}

/** Vuelve a los límites originales añadiendo un registro al historial. No borra nada. */
export function restaurarAjuste(candidatoId: number, numeroEsperado: number): Promise<AjusteClip> {
  return solicitarApi<AjusteClip>(`candidatos/${candidatoId}/ajustes/restaurar`, {
    metodo: "POST",
    cuerpo: { numero_esperado: numeroEsperado },
  });
}

export function obtenerSugerenciasRecorte(candidatoId: number): Promise<SugerenciasRecorte> {
  return solicitarApi<SugerenciasRecorte>(`candidatos/${candidatoId}/sugerencias-recorte`);
}
