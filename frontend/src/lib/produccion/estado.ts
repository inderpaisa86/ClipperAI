import type { AccionSiguiente, EstadoEtapa, IdEtapa } from "@/lib/api/produccion";
import type { EstadoPaso } from "@/lib/procesamiento/estado";

export const ETIQUETA_ETAPA: Readonly<Record<EstadoEtapa, string>> = {
  completado: "Listo",
  en_progreso: "En curso",
  no_iniciado: "Pendiente",
  no_disponible: "No disponible",
  atencion: "Requiere atención",
  error: "Error",
};

/** Nombre breve de cada etapa para la vista compacta. */
export const CORTO_ETAPA: Readonly<Record<IdEtapa, string>> = {
  importado: "Importado",
  audio: "Audio",
  video: "Video",
  contexto_visual: "Contexto",
  transcripcion: "Transcripción",
  seleccion: "Selección",
  revision: "Revisión",
  edicion: "Edición",
  contenido: "Contenido",
  exportacion: "Exportación",
};

/** Etapas que ocupan la cola de procesamiento del video (no incluye exportaciones ni paquetes). */
export const ETAPAS_DE_PROCESAMIENTO: readonly IdEtapa[] = ["audio", "video", "seleccion", "contexto_visual", "transcripcion"];

/** Estado de una etapa con el vocabulario de cuatro valores del panel de procesamiento. */
export function aEstadoPaso(estado: EstadoEtapa | undefined): EstadoPaso {
  if (estado === "completado") return "completo";
  if (estado === "en_progreso") return "en_curso";
  if (estado === "error") return "error";
  return "pendiente";
}

export function claseInsigniaEtapa(estado: EstadoEtapa): string {
  if (estado === "completado") return "insignia ok";
  if (estado === "en_progreso" || estado === "atencion") return "insignia aviso";
  if (estado === "error") return "insignia error";
  return "insignia neutral";
}

/** Fecha ISO del backend en hora local, corta. */
export function formatearFecha(iso: string | null): string | null {
  if (iso === null) return null;
  const fecha = new Date(iso);
  if (Number.isNaN(fecha.getTime())) return null;
  return fecha.toLocaleString("es", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
}

/** URL de la pantalla que resuelve la acción, o null si solo hay que esperar o no hay pantalla. */
export function urlDeAccion(accion: AccionSiguiente, proyectoId: number, videoId: number): string | null {
  const video = `/proyectos/${proyectoId}/videos/${videoId}`;
  switch (accion.destino) {
    case "procesar":
      return `${video}/revision#titulo-procesamiento`;
    case "revision":
      return `${video}/revision`;
    case "editor":
      // Preparar textos tiene su propia pantalla; el resto de acciones del editor siguen yendo al editor.
      if (accion.codigo === "preparar_contenido") {
        const clip = accion.candidato_id !== null ? `&clip=${accion.candidato_id}` : "";
        return `/contenido?proyecto=${proyectoId}&video=${videoId}${clip}`;
      }
      return accion.candidato_id !== null ? `${video}/editor?candidato=${accion.candidato_id}` : `${video}/revision`;
    case "exportacion":
      return `${video}/exportacion`;
    case "seleccion":
    case "biblioteca":
      return `/biblioteca?proyecto=${proyectoId}&video=${videoId}`;
    default:
      return null;
  }
}

/** Texto del botón de la acción. */
export const ETIQUETA_DESTINO: Readonly<Record<NonNullable<AccionSiguiente["destino"]>, string>> = {
  procesar: "Ir a procesar",
  revision: "Revisar candidatos",
  editor: "Preparar contenido",
  exportacion: "Ir a exportar",
  seleccion: "Ver selección recomendada",
  biblioteca: "Abrir biblioteca",
};
