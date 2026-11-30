import { solicitarApi } from "./cliente";

export type FotogramaAnalisis = { tiempo_ms: number };

/** Instantes con fotograma en el análisis de video. Un video sin ese análisis responde error y la interfaz lo tolera. */
export function listarFotogramasVideo(videoId: number): Promise<FotogramaAnalisis[]> {
  return solicitarApi<FotogramaAnalisis[]>(`videos/${videoId}/analisis/video/fotogramas?limite=500`);
}

/** URL de la miniatura de un fotograma concreto, a través del proxy. Solo existe en los instantes listados. */
export function urlMiniaturaVideo(videoId: number, tiempoMs: number): string {
  return `/api/backend/videos/${videoId}/analisis/video/fotogramas/${tiempoMs}/miniatura`;
}