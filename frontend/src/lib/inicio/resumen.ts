import type { Analisis, Generacion, Proyecto, Video } from "@/lib/api/tipos";

/**
 * Estado de un proyecto para el inicio:
 * - sin_videos: no tiene videos todavía.
 * - analizado: todos sus videos tienen audio y video analizados.
 * - pendiente: al menos un video no tiene los dos análisis completos.
 * - desconocido: no se pudo leer algún dato del proyecto.
 */
export type EstadoProyecto = "sin_videos" | "analizado" | "pendiente" | "desconocido";

export type ResumenVideo = {
  video: Video;
  /** null si no se pudieron leer sus análisis. */
  analizado: boolean | null;
  /** Suma de candidatos propuestos de la última generación de cada perfil. null si no se pudo leer. */
  candidatos: number | null;
  /** Generación más reciente que tiene candidatos propuestos, para enlazar la revisión. */
  generacionRevisable: number | null;
};

export type ResumenProyecto = {
  proyecto: Proyecto;
  /** null si no se pudo leer la lista de videos del proyecto. */
  videos: ResumenVideo[] | null;
  estado: EstadoProyecto;
  candidatos: number | null;
};

export type ResumenInicio = {
  proyectos: ResumenProyecto[];
  /** Número de consultas que fallaron. Las métricas que dependen de ellas se marcan como incompletas. */
  consultasFallidas: number;
};

/** El análisis completo exige audio y video completados. */
export function analisisCompleto(analisis: readonly Analisis[]): boolean {
  const completado = (analizador: string) =>
    analisis.some((a) => a.analizador === analizador && a.estado === "completado");
  return completado("audio") && completado("video");
}

/** La generación más reciente de cada perfil. Se ordena por id porque es el orden de creación. */
export function ultimasPorPerfil(generaciones: readonly Generacion[]): Generacion[] {
  const ordenadas = [...generaciones].sort((a, b) => b.id - a.id);
  const vistos = new Set<string>();
  const salida: Generacion[] = [];
  for (const generacion of ordenadas) {
    if (!vistos.has(generacion.perfil_id)) {
      vistos.add(generacion.perfil_id);
      salida.push(generacion);
    }
  }
  return salida;
}

/** Candidatos propuestos de un video, contando solo la última generación de cada perfil. */
export function candidatosDeVideo(generaciones: readonly Generacion[]): number {
  return ultimasPorPerfil(generaciones).reduce((suma, g) => suma + g.candidatos_propuestos, 0);
}

/** Generación de la que se puede abrir la revisión: la más reciente con candidatos propuestos. */
export function generacionRevisable(generaciones: readonly Generacion[]): number | null {
  const conCandidatos = [...generaciones]
    .filter((g) => g.candidatos_propuestos > 0)
    .sort((a, b) => b.id - a.id);
  return conCandidatos[0]?.id ?? null;
}

export function estadoDeProyecto(videos: readonly ResumenVideo[] | null): EstadoProyecto {
  if (videos === null) return "desconocido";
  if (videos.length === 0) return "sin_videos";
  if (videos.some((v) => v.analizado === null)) return "desconocido";
  return videos.every((v) => v.analizado === true) ? "analizado" : "pendiente";
}

export type Metricas = {
  proyectos: number;
  videos: number;
  videosAnalizados: number;
  /** null si ningún dato de candidatos se pudo leer. */
  candidatos: number | null;
  /** true si alguna consulta falló y las cifras pueden estar por debajo del total real. */
  incompletas: boolean;
};

export function calcularMetricas(resumen: ResumenInicio): Metricas {
  let videos = 0;
  let videosAnalizados = 0;
  let candidatos: number | null = null;
  let candidatosIncompletos = false;

  for (const proyecto of resumen.proyectos) {
    if (proyecto.videos === null) {
      candidatosIncompletos = true;
      continue;
    }
    for (const video of proyecto.videos) {
      videos += 1;
      if (video.analizado === true) videosAnalizados += 1;
      if (video.candidatos === null) {
        candidatosIncompletos = true;
      } else {
        candidatos = (candidatos ?? 0) + video.candidatos;
      }
    }
  }

  return {
    proyectos: resumen.proyectos.length,
    videos,
    videosAnalizados,
    candidatos,
    incompletas: resumen.consultasFallidas > 0 || candidatosIncompletos,
  };
}

/** Proyectos de más reciente a más antiguo, sin cambiar el original. */
export function proyectosRecientes(proyectos: readonly ResumenProyecto[]): ResumenProyecto[] {
  return [...proyectos].sort((a, b) => {
    const ta = Date.parse(a.proyecto.creado);
    const tb = Date.parse(b.proyecto.creado);
    return (Number.isNaN(tb) ? 0 : tb) - (Number.isNaN(ta) ? 0 : ta) || b.proyecto.id - a.proyecto.id;
  });
}
