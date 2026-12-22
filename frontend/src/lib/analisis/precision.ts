import type { CategoriaRecomendacion, ClipBiblioteca } from "@/lib/api/biblioteca";

/**
 * Cruce de la recomendación del selector con las decisiones de revisión de la persona. Solo lee datos guardados:
 * no puntúa, no cambia umbrales y no altera ninguna recomendación. "Aceptado" mide lo que la persona decidió, no
 * una verdad objetiva sobre el clip.
 */

export type FilaPrecision = {
  categoria: CategoriaRecomendacion;
  aceptados: number;
  descartados: number;
  pendientes: number;
  decididos: number;
  /** Aceptados entre decididos, de 0 a 1. Null si todavía no hay decisiones. */
  tasaAceptacion: number | null;
};

export type InformePrecision = {
  filas: FilaPrecision[];
  totalClips: number;
  decididos: number;
  /** Aceptados entre decididos en todos los clips, sin mirar la recomendación. Es la referencia: lo que se acertaría al azar. */
  tasaBase: number | null;
  recomendados: FilaPrecision;
  /** Descartados que el selector había marcado como poco prometedores, sobre todos los descartados. */
  descartesAnticipados: { anticipados: number; descartados: number };
  /** Aceptados que el selector no había recomendado, sobre todos los aceptados. */
  aceptadosNoRecomendados: { noRecomendados: number; aceptados: number };
  /** Con menos decisiones que esto, las proporciones no son concluyentes. */
  minimoConcluyente: number;
  concluyente: boolean;
};

const CATEGORIAS: readonly CategoriaRecomendacion[] = [
  "muy_prometedor",
  "prometedor",
  "requiere_revision",
  "poco_prometedor",
  "informacion_insuficiente",
];
const RECOMENDADAS: readonly CategoriaRecomendacion[] = ["muy_prometedor", "prometedor"];
export const MINIMO_CONCLUYENTE = 30;

function fila(categoria: CategoriaRecomendacion, clips: readonly ClipBiblioteca[]): FilaPrecision {
  const aceptados = clips.filter((c) => c.estado_revision === "aceptado").length;
  const descartados = clips.filter((c) => c.estado_revision === "descartado").length;
  const decididos = aceptados + descartados;
  return {
    categoria,
    aceptados,
    descartados,
    pendientes: clips.length - decididos,
    decididos,
    tasaAceptacion: decididos > 0 ? aceptados / decididos : null,
  };
}

export function informePrecision(clips: readonly ClipBiblioteca[]): InformePrecision {
  const filas = CATEGORIAS.map((c) => fila(c, clips.filter((x) => x.recomendacion.categoria === c)));
  const recomendados = fila("muy_prometedor", clips.filter((x) => RECOMENDADAS.includes(x.recomendacion.categoria)));
  const global = fila("muy_prometedor", clips);
  const descartados = clips.filter((c) => c.estado_revision === "descartado");
  const aceptados = clips.filter((c) => c.estado_revision === "aceptado");
  return {
    filas,
    totalClips: clips.length,
    decididos: global.decididos,
    tasaBase: global.tasaAceptacion,
    recomendados,
    descartesAnticipados: {
      anticipados: descartados.filter((c) => c.recomendacion.categoria === "poco_prometedor").length,
      descartados: descartados.length,
    },
    aceptadosNoRecomendados: {
      noRecomendados: aceptados.filter((c) => !RECOMENDADAS.includes(c.recomendacion.categoria)).length,
      aceptados: aceptados.length,
    },
    minimoConcluyente: MINIMO_CONCLUYENTE,
    concluyente: global.decididos >= MINIMO_CONCLUYENTE,
  };
}
