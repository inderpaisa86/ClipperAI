/** Espejo de los modelos de respuesta de FastAPI. Mantener sincronizado con backend/app/modules. */

export type PlataformaSalud = {
  sistema: string;
  arquitectura: string;
  cpus_logicas: number;
  apple_silicon: boolean;
};

export type HerramientaSalud = {
  disponible: boolean;
  version: string | null;
  mensaje: string | null;
};

export type EstadoSistema = "ok" | "degradado";

export type SaludRespuesta = {
  estado: EstadoSistema;
  plataforma: PlataformaSalud;
  ffmpeg: HerramientaSalud;
  ffprobe: HerramientaSalud;
  base_datos: "ok" | "error";
};

export type ErrorApiRespuesta = {
  detalle: string;
};

export type Proyecto = {
  id: number;
  nombre: string;
  creado: string;
  cantidad_videos: number;
};

export type Video = {
  id: number;
  proyecto_id: number;
  nombre: string;
  /** Nombre del archivo original. El backend nunca envía la ruta absoluta. */
  nombre_archivo: string;
  tamano_bytes: number;
  duracion_segundos: number | null;
  ancho: number;
  alto: number;
  fps: number | null;
  codec_video: string;
  codec_audio: string | null;
  formato: string;
  disponible: boolean;
  creado: string;
};

/** Resultado del selector. Si el usuario cancela, ambos campos son null. La ruta queda en el backend. */
export type SeleccionArchivo = {
  seleccion_id: string | null;
  nombre_archivo: string | null;
};

/** Origen de un video a importar: ruta escrita por el usuario o selección previa del selector. */
export type OrigenVideo = { ruta: string } | { seleccion_id: string };

export type EstadoRevision = "pendiente" | "aceptado" | "descartado";

export type Generacion = {
  id: number;
  video_id: number;
  perfil_id: string;
  perfil_version: string;
  algoritmo_version: string;
  huella_logica: string;
  creado: string;
  candidatos_propuestos: number;
  /** Total real de rechazos. En la base solo se guarda una muestra (D-076). */
  candidatos_rechazados: number;
  revision: Record<EstadoRevision, number>;
};

export type NivelCandidato = "alta" | "media" | "baja";

/** Límites vigentes de un clip y los originales del candidato (D-095). Los originales nunca cambian. */
export type LimitesClip = {
  inicio_ms: number;
  fin_ms: number;
  duracion_ms: number;
  /** True si los límites vigentes difieren de los originales. */
  editado: boolean;
  /** Número del ajuste vigente. 0 si nunca se ajustó. */
  numero: number;
  original: { inicio_ms: number; fin_ms: number; duracion_ms: number };
};

/** Candidato propuesto de una generación. Los rechazos no se revisan y el listado de revisión no los pide. */
export type Candidato = {
  id: number;
  generacion_id: number;
  origen: "propuesto" | "rechazado";
  inicio_ms: number;
  fin_ms: number;
  duracion_ms: number;
  nucleo_inicio_ms: number;
  nucleo_fin_ms: number;
  segundos_evento: number[];
  advertencias: string[];
  puntuacion: number;
  nivel: NivelCandidato | null;
  razon: string;
  desglose: Record<string, number>;
  familias: Record<string, boolean>;
  eventos: { tipo: string; inicio_s: number }[];
  estado_revision: EstadoRevision;
  /** Opcionales: respuestas del backend anteriores a D-088 no los incluyen. */
  transcripcion?: EstadoTranscripcionCandidato;
  contenido_fuente?: FuenteContenido | null;
  /** Límites vigentes. Opcional: respuestas anteriores a D-095 no lo incluyen. */
  limites?: LimitesClip;
};

export type CoberturaTranscripcion = "completa" | "parcial";

/** Estado de la transcripción en el intervalo del candidato, calculado por el backend. */
export type EstadoTranscripcionCandidato = {
  disponible: boolean;
  cobertura: CoberturaTranscripcion | null;
  texto_suficiente: boolean;
  subtitulos: boolean;
};

/** De dónde sale el texto vigente del candidato. */
export type FuenteContenido = "senales" | "transcripcion" | "ninguna";

export type Revision = {
  id: number;
  candidato_id: number;
  decision: EstadoRevision;
  estado_anterior: EstadoRevision;
  comentario: string | null;
  creado: string;
};

export type ResultadoRevision = { candidato: Candidato; revision: Revision };

export type Analisis = {
  id: number;
  video_id: number;
  analizador: string;
  version_analizador: string;
  estado: string;
  error: string | null;
  creado: string;
  actualizado: string;
};

export type FormatoExportacion = "original" | "vertical_9_16";

export type EstadoExportacion = "en_cola" | "procesando" | "completado" | "fallido" | "cancelado";

/** Lo que incluiría o incluyó un paquete ZIP. No contiene rutas del equipo. */
export type ResumenPaquete = {
  listo: boolean;
  clips: number;
  archivos_mp4: number;
  archivos_texto: number;
  archivos_total: number;
  formatos: string[];
  textos: number;
  subtitulos: number;
  bytes_mp4: number;
  omitidos: {
    motivo: string;
    candidato_id: number | null;
    inicio_ms: number | null;
    formato: FormatoExportacion | null;
  }[];
};

export type Paquete = {
  id: number;
  video_id: number;
  trabajo_id: number | null;
  candidatos: number[] | null;
  estado: EstadoExportacion;
  progreso: number;
  error: string | null;
  nombre_descarga: string;
  archivo_disponible: boolean;
  archivo_bytes: number | null;
  archivo_sha256: string | null;
  resumen: Partial<ResumenPaquete>;
  creado: string;
  actualizado: string;
  /** Solo en la respuesta de una petición: true si ya había un paquete en curso. */
  existente?: boolean;
};

export type Exportacion = {
  id: number;
  candidato_id: number;
  generacion_id: number;
  video_id: number;
  proyecto_id: number;
  trabajo_id: number | null;
  formato: FormatoExportacion;
  inicio_ms: number;
  fin_ms: number;
  estado: EstadoExportacion;
  progreso: number;
  error: string | null;
  archivo_disponible: boolean;
  archivo_bytes: number | null;
  archivo_sha256: string | null;
  ancho: number | null;
  alto: number | null;
  fps: number | null;
  duracion_ms: number | null;
  creado: string;
  actualizado: string;
  /** Solo en la respuesta de una petición: true si ya existía una exportación activa o completada. */
  existente?: boolean;
};