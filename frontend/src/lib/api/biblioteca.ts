import { solicitarApi } from "./cliente";
import type { CategoriaContexto } from "./contexto";
import type { EstadoRevision, LimitesClip } from "./tipos";

/** Estado de una etapa del clip. Lo calcula el backend con datos guardados (D-102). */
export type EstadoEtapa = "completado" | "en_progreso" | "no_iniciado" | "no_disponible" | "atencion";

export type EstadoFormato = "listo" | "en_curso" | "fallido" | "otros_limites" | "sin_exportar";

export type ClipBiblioteca = {
  id: number;
  video_id: number;
  video_nombre: string;
  generacion_id: number;
  perfil_id: string;
  puntuacion: number;
  nivel: string | null;
  estado_revision: EstadoRevision;
  limites: LimitesClip;
  /** Instante del fotograma del análisis usado como miniatura. Null si el video no tiene análisis de video. */
  fotograma_ms: number | null;
  edicion: { estado: EstadoEtapa; ajustes: number };
  exportacion: { estado: EstadoEtapa; formatos: Record<"original" | "vertical_9_16", EstadoFormato>; detalle: string | null };
  contenido: {
    estado: EstadoEtapa;
    version: number | null;
    origen: "generado" | "manual" | null;
    fuente: "senales" | "transcripcion" | "ninguna" | null;
    plataformas_propias: number;
    detalle: string | null;
  };
  subtitulos: { estado: EstadoEtapa; cobertura: "completa" | "parcial" | null; detalle: string | null };
  paquete: { estado: EstadoEtapa; paquete_id: number | null; creado: string | null; detalle: string | null };
  modificado: string;
  /** Contexto visual del clip con sus límites vigentes (D-103). `disponible: false` si el video no está analizado. */
  contexto?: ResumenContextoClip;
  /** Evaluación del selector inteligente (D-104). Se calcula al leer con datos ya guardados. */
  recomendacion: Recomendacion;
};

export type CategoriaRecomendacion =
  | "muy_prometedor"
  | "prometedor"
  | "requiere_revision"
  | "poco_prometedor"
  | "informacion_insuficiente";

export type Recomendacion = {
  version: string;
  categoria: CategoriaRecomendacion;
  /** Índice orientativo 0-100 en pasos de 5: sirve para ordenar, no es una medida precisa. */
  indice: number;
  /** Cuánta evidencia hay, no si el clip es bueno. */
  confianza: "baja" | "media" | "alta";
  razones: string[];
  advertencias: string[];
  falta: string[];
  notas: string[];
  siguiente_paso: string;
};

export type ResumenContextoClip =
  | { disponible: false }
  | {
      disponible: true;
      predominante: CategoriaContexto;
      fraccion_gameplay: number;
      confianza: "baja" | "media" | "alta";
      advertencias: string[];
      sugerencias: number;
    };

export type IndicadoresBiblioteca = {
  total: number;
  pendientes: number;
  aceptados: number;
  descartados: number;
  editados: number;
  exportados: number;
  contenido_preparado: number;
  con_subtitulos: number;
  con_paquete: number;
  requieren_atencion: number;
  por_recomendacion: Record<CategoriaRecomendacion, number>;
};

export type RespuestaBiblioteca = {
  proyecto: { id: number; nombre: string };
  videos: { id: number; nombre: string }[];
  perfiles: string[];
  /** Del proyecto completo: no dependen de los filtros. */
  indicadores: IndicadoresBiblioteca;
  /** Clips que cumplen los filtros (todas las páginas). */
  total: number;
  pagina: number;
  tamano: number;
  paginas: number;
  clips: ClipBiblioteca[];
};

export type OrdenBiblioteca = "id" | "duracion" | "puntuacion" | "modificado" | "estado" | "recomendacion";
export type Bandera = "editado" | "exportado" | "contenido" | "subtitulos" | "paquete";

export type ConsultaBiblioteca = {
  revision: EstadoRevision | null;
  recomendacion: CategoriaRecomendacion | null;
  banderas: Bandera[];
  videoId: number | null;
  perfil: string | null;
  buscar: string;
  orden: OrdenBiblioteca;
  descendente: boolean;
  pagina: number;
  tamano: number;
};

/** Cadena de consulta con solo los parámetros que tienen valor. El proxy rechaza cualquier otro. */
export function parametrosBiblioteca(consulta: ConsultaBiblioteca): string {
  const p = new URLSearchParams();
  if (consulta.revision !== null) p.set("revision", consulta.revision);
  if (consulta.recomendacion !== null) p.set("recomendacion", consulta.recomendacion);
  for (const bandera of consulta.banderas) p.set(bandera, "true");
  if (consulta.videoId !== null) p.set("video_id", String(consulta.videoId));
  if (consulta.perfil !== null) p.set("perfil", consulta.perfil);
  // El proxy solo admite enteros positivos sin ceros a la izquierda.
  const buscar = consulta.buscar.replace(/\D/g, "").replace(/^0+/, "");
  if (buscar !== "") p.set("buscar", buscar);
  p.set("orden", consulta.orden);
  p.set("direccion", consulta.descendente ? "desc" : "asc");
  p.set("pagina", String(consulta.pagina));
  p.set("tamano", String(consulta.tamano));
  return p.toString();
}

export type ElegidoSeleccion = {
  puesto: number;
  id: number;
  /** Por qué va por encima del siguiente de la selección. Null en el último. */
  comparacion: string | null;
  alternativas: { id: number; relacion: "mismo_momento" | "cercano"; categoria: CategoriaRecomendacion; indice: number; motivo: string }[];
  clip: ClipBiblioteca;
};

export type RespuestaSeleccion = {
  proyecto: { id: number; nombre: string };
  version_selector: string;
  candidatos_evaluados: number;
  por_categoria: Record<CategoriaRecomendacion, number>;
  milisegundos: number;
  seleccion: ElegidoSeleccion[];
  para_revisar: ClipBiblioteca[];
  fuera_por_tramo: number[];
  /** Presente si hay menos de 5 recomendados: no se rellena con candidatos peores. */
  aviso: string | null;
};

/** Selección diversa recomendada (D-104). `maximo` entre 1 y 50. */
export function obtenerSeleccion(proyectoId: number, maximo: number, videoId: number | null, signal?: AbortSignal): Promise<RespuestaSeleccion> {
  const p = new URLSearchParams({ maximo: String(maximo) });
  if (videoId !== null) p.set("video_id", String(videoId));
  return solicitarApi<RespuestaSeleccion>(`proyectos/${proyectoId}/seleccion?${p.toString()}`, { signal });
}

export function obtenerBiblioteca(
  proyectoId: number,
  consulta: ConsultaBiblioteca,
  signal?: AbortSignal,
): Promise<RespuestaBiblioteca> {
  return solicitarApi<RespuestaBiblioteca>(`proyectos/${proyectoId}/biblioteca?${parametrosBiblioteca(consulta)}`, {
    signal,
  });
}
