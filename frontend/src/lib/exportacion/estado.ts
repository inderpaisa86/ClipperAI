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
  limites?: { inicio_ms: number; fin_ms: number },
): Exportacion | null {
  let mejor: Exportacion | null = null;
  for (const exportacion of exportaciones) {
    if (exportacion.candidato_id !== candidatoId || exportacion.formato !== formato) continue;
    // Con límites, solo cuentan las exportaciones hechas con esos mismos límites (D-097).
    if (limites !== undefined && (exportacion.inicio_ms !== limites.inicio_ms || exportacion.fin_ms !== limites.fin_ms)) continue;
    if (mejor === null || exportacion.id > mejor.id) mejor = exportacion;
  }
  return mejor;
}

/** Hay una exportación completada del candidato con esos límites, en cualquier formato. */
export function exportacionCompletada(
  exportacion: Exportacion,
  candidatoId: number,
  limites: { inicio_ms: number; fin_ms: number },
): boolean {
  return (
    exportacion.candidato_id === candidatoId &&
    exportacion.estado === "completado" &&
    exportacion.inicio_ms === limites.inicio_ms &&
    exportacion.fin_ms === limites.fin_ms
  );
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
