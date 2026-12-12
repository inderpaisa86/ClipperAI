import type {
  Candidato,
  EstadoRevision,
  EstadoTranscripcionCandidato,
  FuenteContenido,
} from "@/lib/api/tipos";

export type Orden = "puntuacion" | "tiempo";

export const ETIQUETA_ESTADO: Record<EstadoRevision, string> = {
  pendiente: "Pendiente",
  aceptado: "Aceptado",
  descartado: "Descartado",
};

const ETIQUETAS_CARACTERISTICA: Record<string, string> = {
  contraste_audio: "audio por encima de su entorno",
  salto_audio: "subida brusca de volumen",
  movimiento_relativo: "movimiento alto",
  episodios_escena: "cambio de escena",
  cambio_brillo: "variación de iluminación",
  contraste_tras_silencio: "audio tras una pausa",
};

const ETIQUETAS_FAMILIA: Record<string, string> = {
  audio: "audio",
  movimiento: "movimiento",
  escena: "escena",
};

export function etiquetaFamilia(familia: string): string {
  return ETIQUETAS_FAMILIA[familia] ?? familia;
}

/** Las dos contribuciones más altas a la puntuación, con una descripción en lenguaje llano. */
export function contribucionesPrincipales(desglose: Record<string, number>): { etiqueta: string; valor: number }[] {
  return Object.entries(desglose)
    .filter(([, valor]) => valor > 0)
    .sort(([, a], [, b]) => b - a)
    .slice(0, 2)
    .map(([clave, valor]) => ({ etiqueta: ETIQUETAS_CARACTERISTICA[clave] ?? clave, valor }));
}

/** Tiempo en mm:ss, o h:mm:ss desde la primera hora. Trunca los milisegundos (no redondea hacia arriba). */
export function formatearTiempoMs(ms: number): string {
  const total = Math.floor(ms / 1000);
  const horas = Math.floor(total / 3600);
  const minutos = Math.floor((total % 3600) / 60);
  const segundos = total % 60;
  const dos = (n: number) => n.toString().padStart(2, "0");
  return horas > 0 ? `${horas}:${dos(minutos)}:${dos(segundos)}` : `${minutos}:${dos(segundos)}`;
}

export function ordenarCandidatos(candidatos: readonly Candidato[], orden: Orden): Candidato[] {
  const copia = [...candidatos];
  if (orden === "tiempo") {
    return copia.sort((a, b) => a.inicio_ms - b.inicio_ms || a.id - b.id);
  }
  return copia.sort((a, b) => b.puntuacion - a.puntuacion || a.inicio_ms - b.inicio_ms || a.id - b.id);
}

/**
 * Id del siguiente candidato pendiente después de `actualId` en la lista ordenada, dando la vuelta si hace falta.
 * Devuelve null si ya no queda ningún pendiente.
 */
export function indiceSiguientePendiente(ordenados: readonly Candidato[], actualId: number): number | null {
  const posicion = ordenados.findIndex((c) => c.id === actualId);
  for (let paso = 1; paso <= ordenados.length; paso += 1) {
    const candidato = ordenados[(posicion + paso) % ordenados.length];
    if (candidato.estado_revision === "pendiente" && candidato.id !== actualId) {
      return candidato.id;
    }
  }
  return null;
}

/**
 * Etiqueta de la transcripción del intervalo del candidato. Null si el backend no envió el dato (respuestas anteriores).
 * Sin transcripción suficiente significa que hay transcripción, pero con menos de cuatro palabras en el intervalo.
 */
export function etiquetaTranscripcion(estado: EstadoTranscripcionCandidato | undefined): string | null {
  if (estado === undefined) return null;
  if (!estado.disponible) return "Sin transcripción";
  if (estado.subtitulos) return "Subtítulos disponibles";
  if (!estado.texto_suficiente) return "Sin transcripción suficiente";
  return estado.cobertura === "parcial" ? "Transcripción parcial" : "Transcripción disponible";
}

/** Origen del texto vigente del candidato. Null si todavía no hay contenido generado. */
export function etiquetaFuenteContenido(fuente: FuenteContenido | null | undefined): string | null {
  if (fuente === undefined || fuente === null) return null;
  if (fuente === "transcripcion") return "Texto de transcripción";
  if (fuente === "senales") return "Texto por señales";
  return "Sin texto automático";
}
