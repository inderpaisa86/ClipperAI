import type { EstadoExportacion, Exportacion, FormatoExportacion } from "@/lib/api/tipos";

export const ETIQUETA_FORMATO: Record<FormatoExportacion, string> = {
  original: "Original",
  vertical_9_16: "Vertical 9:16",
};

export const ETIQUETA_ESTADO_EXPORTACION: Record<EstadoExportacion, string> = {
  en_cola: "En cola",
  procesando: "Procesando",
  completado: "Lista",
  fallido: "Fallida",
  cancelado: "Cancelada",
};

export function estaEnCurso(estado: EstadoExportacion): boolean {
  return estado === "en_cola" || estado === "procesando";
}

/** La exportación más reciente de un candidato en un formato. Null si nunca se pidió. */
export function exportacionVigente(
  exportaciones: readonly Exportacion[],
  candidatoId: number,
  formato: FormatoExportacion,
): Exportacion | null {
  let mejor: Exportacion | null = null;
  for (const exportacion of exportaciones) {
    if (exportacion.candidato_id !== candidatoId || exportacion.formato !== formato) continue;
    if (mejor === null || exportacion.id > mejor.id) mejor = exportacion;
  }
  return mejor;
}

/** Hay alguna exportación sin terminar: la lista debe seguir consultándose. */
export function hayExportacionesEnCurso(exportaciones: readonly Exportacion[]): boolean {
  return exportaciones.some((e) => estaEnCurso(e.estado));
}

/** Duración en mm:ss del clip exportado, sin milisegundos. */
export function formatearDuracionMs(ms: number | null): string {
  if (ms === null) return "—";
  const total = Math.round(ms / 1000);
  const minutos = Math.floor(total / 60);
  const segundos = total % 60;
  return `${minutos}:${segundos.toString().padStart(2, "0")}`;
}
