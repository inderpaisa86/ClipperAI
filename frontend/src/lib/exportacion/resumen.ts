import type { Exportacion, FormatoExportacion, Paquete } from "@/lib/api/tipos";

/**
 * Cuentas del módulo de Exportación. Solo agrupan filas que el backend ya guardó; no cambian ningún estado.
 */

export type ResumenExportaciones = {
  completadas: number;
  pendientes: number;
  /** Fallidas que no tienen una repetición posterior con los mismos límites y formato. */
  conError: number;
  paquetes: number;
  bytesClips: number;
  bytesPaquetes: number;
};

const esTerminalFallida = (e: Exportacion) => e.estado === "fallido" || e.estado === "cancelado";

export function resumirExportaciones(exportaciones: readonly Exportacion[], paquetes: readonly Paquete[]): ResumenExportaciones {
  const completadas = exportaciones.filter((e) => e.estado === "completado");
  const conError = exportaciones.filter(
    (e) =>
      e.estado === "fallido" &&
      !exportaciones.some(
        (o) =>
          o.id > e.id &&
          o.candidato_id === e.candidato_id &&
          o.formato === e.formato &&
          o.inicio_ms === e.inicio_ms &&
          o.fin_ms === e.fin_ms &&
          !esTerminalFallida(o),
      ),
  ).length;
  const paquetesListos = paquetes.filter((p) => p.estado === "completado");
  return {
    completadas: completadas.length,
    pendientes: exportaciones.filter((e) => e.estado === "en_cola" || e.estado === "procesando").length,
    conError,
    paquetes: paquetesListos.length,
    bytesClips: completadas.reduce((suma, e) => suma + (e.archivo_bytes ?? 0), 0),
    bytesPaquetes: paquetesListos.reduce((suma, p) => suma + (p.archivo_bytes ?? 0), 0),
  };
}

/** Identificadores de los paquetes que incluyen el candidato de forma explícita. Un paquete "de todos" no se infiere. */
export function paquetesDeCandidato(paquetes: readonly Paquete[], candidatoId: number): number[] {
  return paquetes.filter((p) => p.estado === "completado" && p.candidatos !== null && p.candidatos.includes(candidatoId)).map((p) => p.id);
}

export const FORMATOS: readonly FormatoExportacion[] = ["original", "vertical_9_16"];
