import { solicitarApi } from "./cliente";
import type { Paquete, ResumenPaquete } from "./tipos";

/** Lo que incluiría un paquete ahora mismo. No crea nada. `null` incluye todos los clips exportados. */
export function previsualizarPaquete(videoId: number, candidatoIds: number[] | null): Promise<ResumenPaquete> {
  return solicitarApi<ResumenPaquete>(`videos/${videoId}/paquetes/previa`, {
    metodo: "POST",
    cuerpo: { candidato_ids: candidatoIds },
  });
}

/** Encola un paquete. Si ya hay uno en cola o en curso para el video, lo devuelve sin crear otro. */
export function solicitarPaquete(videoId: number, candidatoIds: number[] | null): Promise<Paquete> {
  return solicitarApi<Paquete>(`videos/${videoId}/paquetes`, {
    metodo: "POST",
    cuerpo: { candidato_ids: candidatoIds },
  });
}

export function listarPaquetes(videoId: number): Promise<Paquete[]> {
  return solicitarApi<Paquete[]>(`videos/${videoId}/paquetes`);
}

/** Ruta de descarga a través del proxy. Solo existe cuando el paquete está completado. */
export function urlDescargaPaquete(paqueteId: number): string {
  return `/api/backend/paquetes/${paqueteId}/archivo`;
}
