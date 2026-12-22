import type {
  Bandera,
  CategoriaRecomendacion,
  ClipBiblioteca,
  EstadoEtapa,
  EstadoFormato,
  OrdenBiblioteca,
} from "@/lib/api/biblioteca";
import type { EstadoRevision } from "@/lib/api/tipos";

/** Textos y clases de estado de la biblioteca. Solo traducen lo que calcula el backend: no deducen estados. */

export const ETIQUETA_ETAPA: Readonly<Record<EstadoEtapa, string>> = {
  completado: "Completado",
  en_progreso: "En progreso",
  no_iniciado: "No iniciado",
  no_disponible: "No disponible",
  atencion: "Requiere atención",
};

/** Clase de `.insignia` / `.etapa` para cada estado. */
export const CLASE_ETAPA: Readonly<Record<EstadoEtapa, string>> = {
  completado: "ok",
  en_progreso: "aviso",
  no_iniciado: "neutral",
  no_disponible: "apagado",
  atencion: "error",
};

export const ETIQUETA_REVISION: Readonly<Record<EstadoRevision, string>> = {
  pendiente: "Pendiente de revisión",
  aceptado: "Aceptado",
  descartado: "Descartado",
};

export const CLASE_REVISION: Readonly<Record<EstadoRevision, string>> = {
  pendiente: "aviso",
  aceptado: "ok",
  descartado: "neutral",
};

export const ETIQUETA_FORMATO_ESTADO: Readonly<Record<EstadoFormato, string>> = {
  listo: "Exportado",
  en_curso: "En curso",
  fallido: "Falló",
  otros_limites: "Otros límites",
  sin_exportar: "Sin exportar",
};

export type Etapa = "edicion" | "exportacion" | "contenido" | "subtitulos" | "paquete";

export const ETAPAS: readonly { id: Etapa; nombre: string }[] = [
  { id: "edicion", nombre: "Edición" },
  { id: "exportacion", nombre: "Exportación" },
  { id: "contenido", nombre: "Contenido" },
  { id: "subtitulos", nombre: "Subtítulos" },
  { id: "paquete", nombre: "Paquete" },
];

/** Texto del estado de una etapa en una tarjeta. La edición sin ajustes no es una tarea pendiente: es opcional. */
export function textoEtapa(clip: ClipBiblioteca, etapa: Etapa): string {
  const estado = clip[etapa].estado;
  if (etapa === "edicion") return estado === "completado" ? `Editado (${clip.edicion.ajustes})` : "Límites originales";
  if (etapa === "exportacion" && estado === "completado") {
    const f = clip.exportacion.formatos;
    return [f.original === "listo" ? "Original" : null, f.vertical_9_16 === "listo" ? "9:16" : null]
      .filter((x) => x !== null)
      .join(" + ");
  }
  if (etapa === "contenido" && estado === "completado") return `Versión ${clip.contenido.version}`;
  return ETIQUETA_ETAPA[estado];
}

/** Motivo del estado, si el backend lo dio. Sirve de ayuda al pasar el cursor y en el detalle. */
export function detalleEtapa(clip: ClipBiblioteca, etapa: Etapa): string | null {
  if (etapa === "edicion") return null;
  return clip[etapa].detalle;
}

export const BANDERAS: readonly { id: Bandera; nombre: string }[] = [
  { id: "editado", nombre: "Editados" },
  { id: "exportado", nombre: "Exportados" },
  { id: "contenido", nombre: "Con contenido preparado" },
  { id: "subtitulos", nombre: "Con subtítulos" },
  { id: "paquete", nombre: "Con paquete" },
];

export const ETIQUETA_RECOMENDACION: Readonly<Record<CategoriaRecomendacion, string>> = {
  muy_prometedor: "Muy prometedor",
  prometedor: "Prometedor",
  requiere_revision: "Requiere revisión",
  poco_prometedor: "Poco prometedor",
  informacion_insuficiente: "Información insuficiente",
};

/** Clase de `.insignia`. Verde lo recomendado, amarillo lo dudoso, rojo lo poco prometedor, gris si falta información. */
export const CLASE_RECOMENDACION: Readonly<Record<CategoriaRecomendacion, string>> = {
  muy_prometedor: "ok",
  prometedor: "ok",
  requiere_revision: "aviso",
  poco_prometedor: "error",
  informacion_insuficiente: "neutral",
};

export const CATEGORIAS_RECOMENDACION: readonly CategoriaRecomendacion[] = [
  "muy_prometedor",
  "prometedor",
  "requiere_revision",
  "poco_prometedor",
  "informacion_insuficiente",
];

export const ORDENES: readonly { id: OrdenBiblioteca; nombre: string }[] = [
  { id: "recomendacion", nombre: "Recomendación" },
  { id: "estado", nombre: "Estado" },
  { id: "puntuacion", nombre: "Puntuación" },
  { id: "duracion", nombre: "Duración" },
  { id: "modificado", nombre: "Última modificación" },
  { id: "id", nombre: "Identificador" },
];

/** Rutas de las pantallas existentes. La biblioteca solo navega a ellas: no repite sus controles. */
export function rutasDeClip(proyectoId: number, clip: ClipBiblioteca) {
  const base = `/proyectos/${proyectoId}/videos/${clip.video_id}`;
  return {
    revision: `${base}/revision?generacion=${clip.generacion_id}&candidato=${clip.id}`,
    editor: `${base}/editor?candidato=${clip.id}`,
    exportacion: `${base}/exportacion`,
  };
}
