import { solicitarApi } from "./cliente";

/** Resultado de pedir un análisis. `accion` indica si se inició, ya estaba en curso o no hizo falta. */
export type InicioAnalisis = {
  analizador: string;
  accion: string;
  trabajo_id: number | null;
  estado: string | null;
};

export type PerfilDisponible = {
  id: string;
  nombre: string;
  descripcion: string;
  version: string;
  maximo_candidatos: number;
  familias_activas: string[];
};

export type Trabajo = {
  id: number;
  tipo: string;
  estado: string;
  progreso: number;
  error: string | null;
};

export type TranscripcionVideo = {
  id: number;
  estado: string;
  progreso: number;
  modelo: string;
  segmentos: number;
  inicio_ms: number;
  fin_ms: number;
  error: string | null;
};

/** Inicia el análisis de audio y de video. No repite lo que ya está completo con la versión vigente. */
export function iniciarAnalisis(videoId: number): Promise<InicioAnalisis[]> {
  return solicitarApi<InicioAnalisis[]>(`videos/${videoId}/analisis`, { metodo: "POST" });
}

export function listarPerfiles(): Promise<PerfilDisponible[]> {
  return solicitarApi<PerfilDisponible[]>("perfiles");
}

/** Pide generar candidatos con un perfil. Requiere el análisis de audio y de video completo. */
export function crearGeneracion(videoId: number, perfilId: string): Promise<{ trabajo_id: number; perfil_id: string }> {
  return solicitarApi(`videos/${videoId}/generaciones`, { metodo: "POST", cuerpo: { perfil_id: perfilId } });
}

export function consultarTrabajo(trabajoId: number): Promise<Trabajo> {
  return solicitarApi<Trabajo>(`jobs/${trabajoId}`);
}

/** Transcribe el video completo con el modelo local. Sirve para subtítulos y textos con contexto. */
export function solicitarTranscripcion(videoId: number): Promise<TranscripcionVideo> {
  return solicitarApi<TranscripcionVideo>(`videos/${videoId}/transcripciones`, { metodo: "POST", cuerpo: {} });
}

export function listarTranscripciones(videoId: number): Promise<TranscripcionVideo[]> {
  return solicitarApi<TranscripcionVideo[]>(`videos/${videoId}/transcripciones`);
}
