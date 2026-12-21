import type { Paquete, Analisis, Candidato, Exportacion, Generacion } from "@/lib/api/tipos";
import { estadoAnalisis, type EstadoPaso } from "@/lib/procesamiento/estado";
import { exportacionCompletada } from "@/lib/exportacion/estado";

/**
 * Flujo de publicación de un video en ocho pasos. Todo se calcula con datos que el backend ya entrega:
 * no hay estados propios ni guardados. Un paso sin datos suficientes queda "pendiente".
 */
export type PasoFlujo = {
  id: string;
  titulo: string;
  /** Nombre breve para la barra compacta. */
  corto: string;
  estado: EstadoPaso;
  detalle: string;
  /** El paso no bloquea los siguientes. */
  opcional: boolean;
};

export type DatosFlujo = {
  analisis: readonly Analisis[];
  generaciones: readonly Generacion[];
  /** Candidatos propuestos de todas las generaciones del video. */
  candidatos: readonly Candidato[];
  exportaciones: readonly Exportacion[];
  paquetes: readonly Paquete[];
};

function plural(n: number, uno: string, varios: string): string {
  return `${n} ${n === 1 ? uno : varios}`;
}

/** Etapas ya alcanzadas por un clip. El orden es el del flujo. */
export type EtapaClip = "aceptado" | "editado" | "contenido" | "exportado";

export const ETIQUETA_ETAPA_CLIP: Readonly<Record<EtapaClip, string>> = {
  aceptado: "Aceptado",
  editado: "Editado",
  contenido: "Contenido preparado",
  exportado: "Exportado",
};

/** Etapas alcanzadas por un candidato. Un candidato sin aceptar no tiene ninguna. */
export function etapasDeClip(candidato: Candidato, exportaciones: readonly Exportacion[]): EtapaClip[] {
  if (candidato.estado_revision !== "aceptado") return [];
  const etapas: EtapaClip[] = ["aceptado"];
  if (candidato.limites?.editado === true) etapas.push("editado");
  if (candidato.contenido_fuente != null) etapas.push("contenido");
  const limites = candidato.limites ?? { inicio_ms: candidato.inicio_ms, fin_ms: candidato.fin_ms };
  if (exportaciones.some((e) => exportacionCompletada(e, candidato.id, limites))) etapas.push("exportado");
  return etapas;
}

export function calcularFlujo(datos: DatosFlujo): PasoFlujo[] {
  const aceptados = datos.candidatos.filter((c) => c.estado_revision === "aceptado");
  const descartados = datos.candidatos.filter((c) => c.estado_revision === "descartado").length;
  const pendientes = datos.candidatos.filter((c) => c.estado_revision === "pendiente").length;
  const total = datos.candidatos.length;
  const etapas = aceptados.map((c) => etapasDeClip(c, datos.exportaciones));
  const conEtapa = (etapa: EtapaClip) => etapas.filter((e) => e.includes(etapa)).length;

  const analisis = estadoAnalisis(datos.analisis);
  const generado = datos.generaciones.length > 0;

  const revisados = aceptados.length + descartados;
  const estadoRevision: EstadoPaso =
    total > 0 && pendientes === 0 ? "completo" : revisados > 0 ? "en_curso" : "pendiente";

  const editados = conEtapa("editado");
  const conContenido = conEtapa("contenido");
  const exportados = conEtapa("exportado");
  const exportando = datos.exportaciones.some((e) => e.estado === "en_cola" || e.estado === "procesando");

  const paquetesCompletos = datos.paquetes.filter((p) => p.estado === "completado");
  const ultimoPaquete = paquetesCompletos.reduce<Paquete | null>((a, p) => (a === null || p.id > a.id ? p : a), null);
  const empaquetando = datos.paquetes.some((p) => p.estado === "en_cola" || p.estado === "procesando");
  const exportacionPosterior =
    ultimoPaquete !== null &&
    datos.exportaciones.some((e) => e.estado === "completado" && e.actualizado > ultimoPaquete.creado);

  return [
    { id: "importado", titulo: "Video importado", corto: "Importado", estado: "completo", detalle: "El video está en el proyecto.", opcional: false },
    {
      id: "analisis",
      titulo: "Análisis completado",
      corto: "Análisis",
      estado: analisis,
      detalle: analisis === "completo" ? "Audio y video analizados." : "Falta el análisis de audio o de video.",
      opcional: false,
    },
    {
      id: "candidatos",
      titulo: "Candidatos encontrados",
      corto: "Candidatos",
      estado: generado ? "completo" : "pendiente",
      detalle: generado ? plural(total, "candidato propuesto", "candidatos propuestos") + "." : "Aún no se generaron candidatos.",
      opcional: false,
    },
    {
      id: "revision",
      titulo: "Candidatos revisados",
      corto: "Revisión",
      estado: estadoRevision,
      detalle: `${plural(aceptados.length, "aceptado", "aceptados")}, ${plural(descartados, "descartado", "descartados")}, ${plural(pendientes, "pendiente", "pendientes")}.`,
      opcional: false,
    },
    {
      id: "edicion",
      titulo: "Clips editados",
      corto: "Edición",
      estado: editados > 0 ? "completo" : "pendiente",
      detalle: `${editados} de ${plural(aceptados.length, "aceptado", "aceptados")} con límites ajustados. Es opcional.`,
      opcional: true,
    },
    {
      id: "contenido",
      titulo: "Contenido preparado",
      corto: "Contenido",
      estado: aceptados.length > 0 && conContenido === aceptados.length ? "completo" : conContenido > 0 ? "en_curso" : "pendiente",
      detalle: `${conContenido} de ${plural(aceptados.length, "aceptado", "aceptados")} con texto.`,
      opcional: false,
    },
    {
      id: "exportacion",
      titulo: "Exportación",
      corto: "Exportación",
      estado:
        aceptados.length > 0 && exportados === aceptados.length
          ? "completo"
          : exportados > 0 || exportando
            ? "en_curso"
            : "pendiente",
      detalle: `${exportados} de ${plural(aceptados.length, "aceptado", "aceptados")} exportados con sus límites actuales.`,
      opcional: false,
    },
    {
      id: "paquete",
      titulo: "Paquete listo para publicar",
      corto: "Paquete",
      estado: empaquetando ? "en_curso" : ultimoPaquete !== null && !exportacionPosterior ? "completo" : "pendiente",
      detalle: empaquetando
        ? "Generando el ZIP."
        : ultimoPaquete === null
          ? "Aún no hay un ZIP generado."
          : exportacionPosterior
            ? "Hay exportaciones más recientes que el último ZIP. Genere otro."
            : "Hay un ZIP generado.",
      opcional: false,
    },
  ];
}
