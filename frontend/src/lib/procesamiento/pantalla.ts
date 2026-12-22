import type { EtapaAnalisis } from "@/lib/analisis/resumen";
import type { Analisis } from "@/lib/api/tipos";

/**
 * Presentación de la pantalla de procesamiento. Solo traduce el estado que ya calcula el backend: no inventa
 * etapas, porcentajes ni tiempos, y una etapa opcional que nadie pidió se muestra como no solicitada.
 */

export type EstadoVisible = "pendiente" | "en_cola" | "procesando" | "completada" | "parcial" | "error" | "no_solicitada";

export const ETIQUETA_VISIBLE: Readonly<Record<EstadoVisible, string>> = {
  pendiente: "Pendiente",
  en_cola: "En cola",
  procesando: "En proceso",
  completada: "Completada",
  parcial: "Completada en parte",
  error: "Error",
  no_solicitada: "No solicitada",
};

/** Qué hace cada etapa, en una línea. Coincide con lo que el backend informa en su detalle. */
export const QUE_HACE: Readonly<Record<EtapaAnalisis["id"], string>> = {
  audio: "Estudia el audio del video.",
  video: "Estudia los fotogramas del video.",
  seleccion: "Propone y evalúa candidatos con el perfil elegido.",
  contexto_visual: "Distingue gameplay, menús y pantallas de carga.",
  transcripcion: "Convierte la voz en texto y subtítulos.",
  finalizacion: "El análisis queda listo para revisar.",
};

export function estadoVisible(etapa: EtapaAnalisis): EstadoVisible {
  switch (etapa.estado) {
    case "completado":
      return "completada";
    case "atencion":
      return "parcial";
    case "error":
      return "error";
    case "en_progreso":
      return etapa.enCola ? "en_cola" : "procesando";
    case "no_iniciado":
      // Lo opcional que no se pidió no es una espera: el procesamiento encola todo lo solicitado de una vez.
      return etapa.opcional ? "no_solicitada" : "pendiente";
    default:
      return "pendiente";
  }
}

/** Porcentaje solo si el backend lo informa, la etapa se está ejecutando y ya avanzó. Si no, indeterminado. */
export function progresoReal(etapa: EtapaAnalisis): number | null {
  if (etapa.estado !== "en_progreso" || etapa.enCola) return null;
  return etapa.progreso !== null && etapa.progreso > 0 ? Math.min(100, etapa.progreso) : null;
}

export type SituacionGeneral = "sin_iniciar" | "en_cola" | "procesando" | "completado" | "completado_avisos" | "error";

export const ETIQUETA_SITUACION: Readonly<Record<SituacionGeneral, string>> = {
  sin_iniciar: "Sin iniciar",
  en_cola: "En cola",
  procesando: "Procesando",
  completado: "Completado",
  completado_avisos: "Completado con avisos",
  error: "Con error",
};

export function situacionGeneral(etapas: readonly EtapaAnalisis[]): SituacionGeneral {
  const reales = etapas.filter((e) => e.id !== "finalizacion");
  const visibles = reales.map(estadoVisible);
  if (visibles.includes("procesando")) return "procesando";
  if (visibles.includes("en_cola")) return "en_cola";
  if (reales.some((e) => !e.opcional && estadoVisible(e) === "error")) return "error";
  const final = etapas.find((e) => e.id === "finalizacion");
  if (final?.estado === "completado") return visibles.includes("error") ? "completado_avisos" : "completado";
  return "sin_iniciar";
}

/** La etapa que se ejecuta ahora; si ninguna, la primera que espera en la cola. */
export function etapaActual(etapas: readonly EtapaAnalisis[]): EtapaAnalisis | null {
  return (
    etapas.find((e) => estadoVisible(e) === "procesando") ?? etapas.find((e) => estadoVisible(e) === "en_cola") ?? null
  );
}

/** Etapas con trabajo real, sin las opcionales que no se pidieron ni la finalización derivada. */
export function etapasSolicitadas(etapas: readonly EtapaAnalisis[]): EtapaAnalisis[] {
  return etapas.filter((e) => e.id !== "finalizacion" && estadoVisible(e) !== "no_solicitada");
}

/**
 * Instante en que se pidió el procesamiento que sigue en curso: el análisis de audio o video más antiguo que todavía
 * está en curso. Null si ningún análisis de audio o video está en curso y no se conoce otro inicio.
 */
export function inicioEnCursoMs(analisis: readonly Analisis[], inicioContextoIso: string | null): number | null {
  const iniciosAnalisis = analisis
    .filter((a) => a.estado === "en_curso" || a.estado === "pendiente")
    .map((a) => Date.parse(a.creado))
    .filter((ms) => !Number.isNaN(ms));
  if (iniciosAnalisis.length > 0) return Math.min(...iniciosAnalisis);
  if (inicioContextoIso !== null) {
    const ms = Date.parse(inicioContextoIso);
    if (!Number.isNaN(ms)) return ms;
  }
  return null;
}

/** "3:07" o "1:03:07". */
export function formatearTranscurrido(ms: number): string {
  const total = Math.max(0, Math.floor(ms / 1000));
  const h = Math.floor(total / 3600);
  const m = Math.floor((total % 3600) / 60);
  const s = total % 60;
  const dos = (n: number) => n.toString().padStart(2, "0");
  return h > 0 ? `${h}:${dos(m)}:${dos(s)}` : `${m}:${dos(s)}`;
}
