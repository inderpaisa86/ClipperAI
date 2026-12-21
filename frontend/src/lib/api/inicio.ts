import { solicitarApi } from "./cliente";
import { listarExportaciones } from "./exportacion";
import { listarProyectos } from "./proyectos";
import { listarGeneraciones } from "./revision";
import type { Analisis } from "./tipos";
import { listarVideos } from "./videos";
import {
  analisisCompleto,
  candidatosDeVideo,
  estadoDeProyecto,
  exportacionesCompletadas,
  generacionRevisable,
  revisionDeVideo,
  type ResumenInicio,
  type ResumenProyecto,
  type ResumenVideo,
} from "@/lib/inicio/resumen";

export function listarAnalisis(videoId: number): Promise<Analisis[]> {
  return solicitarApi<Analisis[]>(`videos/${videoId}/analisis`);
}

/**
 * Lee lo necesario para el inicio con los endpoints existentes. No hay un endpoint de resumen, así que
 * se hacen una lista de proyectos y, por proyecto, una lista de videos, y por video sus análisis y sus
 * generaciones. Un fallo en una consulta no detiene el resto: se cuenta y la cifra afectada queda incompleta.
 */
export async function cargarResumenInicio(): Promise<ResumenInicio> {
  const proyectos = await listarProyectos();
  let consultasFallidas = 0;

  const resumenes: ResumenProyecto[] = await Promise.all(
    proyectos.map(async (proyecto): Promise<ResumenProyecto> => {
      const lista = await listarVideos(proyecto.id).catch(() => {
        consultasFallidas += 1;
        return null;
      });
      if (lista === null) {
        return { proyecto, videos: null, estado: "desconocido", candidatos: null };
      }

      const videos: ResumenVideo[] = await Promise.all(
        lista.map(async (video): Promise<ResumenVideo> => {
          const [analisis, generaciones, exportaciones] = await Promise.allSettled([
            listarAnalisis(video.id),
            listarGeneraciones(video.id),
            listarExportaciones(video.id),
          ]);
          if (analisis.status === "rejected") consultasFallidas += 1;
          if (generaciones.status === "rejected") consultasFallidas += 1;
          if (exportaciones.status === "rejected") consultasFallidas += 1;
          return {
            video,
            analizado: analisis.status === "fulfilled" ? analisisCompleto(analisis.value) : null,
            candidatos: generaciones.status === "fulfilled" ? candidatosDeVideo(generaciones.value) : null,
            generacionRevisable:
              generaciones.status === "fulfilled" ? generacionRevisable(generaciones.value) : null,
            revision: generaciones.status === "fulfilled" ? revisionDeVideo(generaciones.value) : null,
            exportaciones:
              exportaciones.status === "fulfilled" ? exportacionesCompletadas(exportaciones.value) : null,
          };
        }),
      );

      const candidatos = videos.some((v) => v.candidatos === null)
        ? null
        : videos.reduce((suma, v) => suma + (v.candidatos ?? 0), 0);
      return { proyecto, videos, estado: estadoDeProyecto(videos), candidatos };
    }),
  );

  return { proyectos: resumenes, consultasFallidas };
}