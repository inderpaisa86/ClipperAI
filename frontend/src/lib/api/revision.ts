import { solicitarApi } from "./cliente";
import type { Candidato, EstadoRevision, Generacion, ResultadoRevision, Revision } from "./tipos";

export function listarGeneraciones(videoId: number): Promise<Generacion[]> {
  return solicitarApi<Generacion[]>(`videos/${videoId}/generaciones`);
}

/** Solo candidatos propuestos: los rechazos son estadísticos y no se revisan. */
export function listarCandidatosPropuestos(generacionId: number): Promise<Candidato[]> {
  return solicitarApi<Candidato[]>(`generaciones/${generacionId}/candidatos?origen=propuesto`);
}

export function historialDeRevisiones(candidatoId: number): Promise<Revision[]> {
  return solicitarApi<Revision[]>(`candidatos/${candidatoId}/revisiones`);
}

/**
 * `estadoEsperado` es el estado que la persona tenía a la vista. Si cambió, el backend responde 409
 * y no se pisa una decisión hecha desde otra pestaña.
 */
export function revisarCandidato(
  candidatoId: number,
  decision: EstadoRevision,
  estadoEsperado: EstadoRevision,
  comentario: string,
): Promise<ResultadoRevision> {
  return solicitarApi<ResultadoRevision>(`candidatos/${candidatoId}/revisiones`, {
    metodo: "POST",
    cuerpo: {
      decision,
      estado_esperado: estadoEsperado,
      ...(comentario.trim() !== "" ? { comentario: comentario.trim() } : {}),
    },
  });
}