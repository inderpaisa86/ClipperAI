import { solicitarApi } from "./cliente";
import type { Exportacion, FormatoExportacion } from "./tipos";

/** Pide la exportación de un candidato aceptado. Si ya existe una activa o completada, la devuelve. */
export function solicitarExportacion(candidatoId: number, formato: FormatoExportacion): Promise<Exportacion> {
  return solicitarApi<Exportacion>(`candidatos/${candidatoId}/exportaciones`, {
    metodo: "POST",
    cuerpo: { formato },
  });
}

/** Pide varias exportaciones de una vez. Si un candidato no está aceptado, el backend no crea ninguna. */
export function solicitarLoteExportacion(candidatoIds: number[], formato: FormatoExportacion): Promise<Exportacion[]> {
  return solicitarApi<Exportacion[]>("exportaciones/lote", {
    metodo: "POST",
    cuerpo: { candidato_ids: candidatoIds, formato },
  });
}

export function listarExportaciones(videoId: number): Promise<Exportacion[]> {
  return solicitarApi<Exportacion[]>(`videos/${videoId}/exportaciones`);
}

/** Ruta de descarga a través del proxy. Solo existe cuando la exportación está completada. */
export function urlDescargaExportacion(exportacionId: number): string {
  return `/api/backend/exportaciones/${exportacionId}/archivo`;
}