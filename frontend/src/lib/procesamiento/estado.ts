import type { TranscripcionVideo } from "@/lib/api/procesamiento";
import type { Analisis, Generacion } from "@/lib/api/tipos";

export type EstadoPaso = "pendiente" | "en_curso" | "completo" | "error";

/** Analizadores que el scoring necesita. Coinciden con los que registra el backend. */
const ANALIZADORES_REQUERIDOS = ["audio", "video"] as const;

/** El análisis está completo solo cuando audio y video lo están. */
export function estadoAnalisis(analisis: readonly Analisis[]): EstadoPaso {
  const porNombre = new Map(analisis.map((a) => [a.analizador, a.estado]));
  if (ANALIZADORES_REQUERIDOS.every((n) => porNombre.get(n) === "completado")) return "completo";
  if (ANALIZADORES_REQUERIDOS.some((n) => porNombre.get(n) === "fallido")) return "error";
  if (ANALIZADORES_REQUERIDOS.some((n) => porNombre.get(n) === "en_curso" || porNombre.get(n) === "pendiente")) {
    return "en_curso";
  }
  return "pendiente";
}

/** Con una transcripción completada hay subtítulos y textos con contexto. Un fallo solo cuenta si no hay ninguna. */
export function estadoTranscripcion(transcripciones: readonly TranscripcionVideo[]): EstadoPaso {
  if (transcripciones.some((t) => t.estado === "completado")) return "completo";
  if (transcripciones.some((t) => t.estado === "en_cola" || t.estado === "procesando")) return "en_curso";
  const ultima = transcripciones.reduce<TranscripcionVideo | null>((a, t) => (a === null || t.id > a.id ? t : a), null);
  if (ultima !== null && ultima.estado === "fallido") return "error";
  return "pendiente";
}

/** Candidatos: completo si el video ya tiene al menos una generación. */
export function estadoCandidatos(generaciones: readonly Generacion[]): EstadoPaso {
  return generaciones.length > 0 ? "completo" : "pendiente";
}

export const ETIQUETA_ESTADO: Readonly<Record<EstadoPaso, string>> = {
  pendiente: "Pendiente",
  en_curso: "En curso",
  completo: "Listo",
  error: "Con error",
};

/** Perfil que se propone por defecto: `gaming` si existe, si no el primero de la lista. */
export function perfilPorDefecto(ids: readonly string[]): string {
  return ids.includes("gaming") ? "gaming" : (ids[0] ?? "");
}
