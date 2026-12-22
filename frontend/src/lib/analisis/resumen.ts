import type { CategoriaRecomendacion, ClipBiblioteca } from "@/lib/api/biblioteca";
import type { EstadoEtapa, IdEtapa, VideoProduccion } from "@/lib/api/produccion";
import type { Analisis } from "@/lib/api/tipos";

/**
 * Cálculos de la pantalla de Análisis. Todo sale de datos que el backend ya entrega (producción, análisis, biblioteca):
 * aquí solo se agrupan y se cuentan, no se evalúa ni se puntúa nada.
 */

export type EtapaAnalisis = {
  id: "audio" | "video" | "seleccion" | "contexto_visual" | "transcripcion" | "finalizacion";
  titulo: string;
  estado: EstadoEtapa;
  detalle: string;
  fecha: string | null;
  opcional: boolean;
  /** Solo si el backend informa un progreso real para la etapa en curso. */
  progreso: number | null;
  /** En curso pero esperando su turno en la cola: todavía no se ejecuta. */
  enCola: boolean;
  /** Segundos que tardó la etapa, si hay un dato guardado. */
  segundos: number | null;
};

export const ETIQUETA_ESTADO_ETAPA: Readonly<Record<EstadoEtapa, string>> = {
  completado: "Completada",
  en_progreso: "Procesando",
  no_iniciado: "Pendiente",
  no_disponible: "No disponible",
  atencion: "Requiere atención",
  error: "Error",
};

const TITULOS: Readonly<Record<EtapaAnalisis["id"], string>> = {
  audio: "Análisis de audio",
  video: "Análisis de video",
  seleccion: "Detección de candidatos",
  contexto_visual: "Contexto visual",
  transcripcion: "Transcripción",
  finalizacion: "Finalización",
};

/** Segundos entre la creación y la última actualización de un análisis terminado. Null si no terminó. */
export function segundosDeAnalisis(analisis: Analisis | undefined): number | null {
  if (analisis === undefined || analisis.estado !== "completado") return null;
  const inicio = Date.parse(analisis.creado);
  const fin = Date.parse(analisis.actualizado);
  if (Number.isNaN(inicio) || Number.isNaN(fin) || fin < inicio) return null;
  return (fin - inicio) / 1000;
}

type DatosEtapas = {
  video: VideoProduccion;
  analisis: readonly Analisis[];
  /** Segundos de proceso guardados por el análisis de contexto visual. */
  segundosContexto: number | null;
};

/** Las seis etapas que se muestran, con el estado real de cada una. La finalización se deriva de las demás. */
export function etapasDeAnalisis({ video, analisis, segundosContexto }: DatosEtapas): EtapaAnalisis[] {
  const porId = new Map<IdEtapa, VideoProduccion["etapas"][number]>(video.etapas.map((e) => [e.id, e]));
  const ultimo = (nombre: string) =>
    analisis.filter((a) => a.analizador === nombre).reduce<Analisis | undefined>((m, a) => (m === undefined || a.id > m.id ? a : m), undefined);

  const base = (id: IdEtapa, propia: EtapaAnalisis["id"], segundos: number | null): EtapaAnalisis => {
    const e = porId.get(id);
    return {
      id: propia,
      titulo: TITULOS[propia],
      estado: e?.estado ?? "no_iniciado",
      detalle: e?.detalle ?? "Sin información todavía.",
      fecha: e?.fecha ?? null,
      opcional: e?.opcional ?? false,
      progreso: e?.estado === "en_progreso" ? (e.progreso ?? null) : null,
      enCola: e?.estado === "en_progreso" && e.en_cola === true,
      segundos,
    };
  };

  const etapas: EtapaAnalisis[] = [
    base("audio", "audio", segundosDeAnalisis(ultimo("audio"))),
    base("video", "video", segundosDeAnalisis(ultimo("video"))),
    base("seleccion", "seleccion", null),
    base("contexto_visual", "contexto_visual", segundosContexto),
    base("transcripcion", "transcripcion", null),
  ];

  const obligatorias = etapas.filter((e) => !e.opcional);
  // Una etapa opcional que falla (por ejemplo, transcripción sin voz) no invalida el análisis: se avisa aparte.
  const hayError = obligatorias.some((e) => e.estado === "error");
  const algoEnCurso = etapas.some((e) => e.estado === "en_progreso");
  const obligatoriasListas = obligatorias.every((e) => e.estado === "completado");
  let estado: EstadoEtapa = "no_iniciado";
  let detalle = "Se completa cuando terminan las etapas obligatorias.";
  if (hayError) {
    estado = "error";
    detalle = "Una etapa obligatoria terminó con error.";
  } else if (obligatoriasListas && !algoEnCurso) {
    estado = "completado";
    detalle = etapas.some((e) => e.opcional && e.estado === "error")
      ? "Las etapas obligatorias terminaron. Alguna opcional falló."
      : "Las etapas obligatorias terminaron.";
  }
  etapas.push({ id: "finalizacion", titulo: TITULOS.finalizacion, estado, detalle, fecha: null, opcional: false, progreso: null, enCola: false, segundos: null });
  return etapas;
}

export type EstadoGeneral = { etiqueta: string; clase: "ok" | "aviso" | "error" | "neutral" };

export function estadoGeneral(etapas: readonly EtapaAnalisis[]): EstadoGeneral {
  if (etapas.some((e) => !e.opcional && e.estado === "error")) return { etiqueta: "Con error", clase: "error" };
  if (etapas.some((e) => e.estado === "en_progreso")) return { etiqueta: "Procesando", clase: "aviso" };
  const final = etapas.find((e) => e.id === "finalizacion");
  if (final?.estado === "completado") {
    return etapas.some((e) => e.estado === "error") ? { etiqueta: "Completo con avisos", clase: "aviso" } : { etiqueta: "Completo", clase: "ok" };
  }
  if (etapas.every((e) => e.estado === "no_iniciado" || e.estado === "no_disponible")) return { etiqueta: "Sin analizar", clase: "neutral" };
  return { etiqueta: "Incompleto", clase: "aviso" };
}

/**
 * Tiempo de procesamiento: desde que se pidió el primer análisis de audio o video hasta que terminó el último, más lo
 * que tardó el contexto visual. Se mide en reloj y no se suman los tiempos por etapa, porque el audio y el video se
 * piden a la vez y la cola los ejecuta uno tras otro (sumarlos contaría dos veces la espera). Null si no hay dato.
 */
export function segundosTotales(analisis: readonly Analisis[], segundosContexto: number | null): number | null {
  const terminados = analisis.filter((a) => a.estado === "completado");
  let segundos: number | null = null;
  if (terminados.length > 0) {
    const inicio = Math.min(...terminados.map((a) => Date.parse(a.creado)));
    const fin = Math.max(...terminados.map((a) => Date.parse(a.actualizado)));
    if (!Number.isNaN(inicio) && !Number.isNaN(fin) && fin >= inicio) segundos = (fin - inicio) / 1000;
  }
  if (segundosContexto !== null) segundos = (segundos ?? 0) + segundosContexto;
  return segundos;
}

/** "2 min 14 s", "45 s" o "menos de 1 s". */
export function formatearSegundos(segundos: number): string {
  const total = Math.round(segundos);
  if (total < 1) return "menos de 1 s";
  if (total < 60) return `${total} s`;
  const minutos = Math.floor(total / 60);
  const resto = total % 60;
  if (minutos < 60) return resto === 0 ? `${minutos} min` : `${minutos} min ${resto} s`;
  const horas = Math.floor(minutos / 60);
  return `${horas} h ${minutos % 60} min`;
}

/** La fecha más reciente entre las etapas terminadas. Es la fecha del análisis. */
export function fechaDelAnalisis(etapas: readonly EtapaAnalisis[]): string | null {
  const fechas = etapas
    .filter((e) => e.estado === "completado" && e.fecha !== null)
    .map((e) => e.fecha as string)
    .sort();
  return fechas.length > 0 ? fechas[fechas.length - 1] : null;
}

export const CATEGORIAS_RECOMENDADAS: readonly CategoriaRecomendacion[] = ["muy_prometedor", "prometedor"];

export type EstadisticasClips = {
  total: number;
  porCategoria: Record<CategoriaRecomendacion, number>;
  recomendados: number;
  porRevision: { pendiente: number; aceptado: number; descartado: number };
  duraciones: { minimoMs: number; medianaMs: number; maximoMs: number; tramos: { etiqueta: string; cantidad: number }[] } | null;
  advertencias: { texto: string; cantidad: number }[];
};

/** Tramos de duración en segundos. Los bordes son de presentación y no afectan a ningún criterio de selección. */
const BORDES_TRAMO_S = [15, 30, 45, 60] as const;

export function estadisticasDeClips(clips: readonly ClipBiblioteca[]): EstadisticasClips {
  const porCategoria: Record<CategoriaRecomendacion, number> = {
    muy_prometedor: 0,
    prometedor: 0,
    requiere_revision: 0,
    poco_prometedor: 0,
    informacion_insuficiente: 0,
  };
  const porRevision = { pendiente: 0, aceptado: 0, descartado: 0 };
  const advertencias = new Map<string, number>();
  const sumar = (texto: string) => advertencias.set(texto, (advertencias.get(texto) ?? 0) + 1);

  for (const clip of clips) {
    porCategoria[clip.recomendacion.categoria] += 1;
    porRevision[clip.estado_revision] += 1;
    // Cada texto cuenta una vez por clip aunque se repita en recomendación y contexto.
    const textos = new Set<string>(clip.recomendacion.advertencias);
    if (clip.contexto?.disponible) for (const a of clip.contexto.advertencias) textos.add(a);
    textos.forEach(sumar);
  }

  const duraciones = clips.map((c) => c.limites.duracion_ms).sort((a, b) => a - b);
  let resumenDuraciones: EstadisticasClips["duraciones"] = null;
  if (duraciones.length > 0) {
    const mitad = Math.floor(duraciones.length / 2);
    const mediana = duraciones.length % 2 === 1 ? duraciones[mitad] : (duraciones[mitad - 1] + duraciones[mitad]) / 2;
    const cantidades = new Array<number>(BORDES_TRAMO_S.length + 1).fill(0);
    for (const ms of duraciones) {
      const indice = BORDES_TRAMO_S.findIndex((borde) => ms < borde * 1000);
      cantidades[indice === -1 ? BORDES_TRAMO_S.length : indice] += 1;
    }
    const etiquetas = [
      `menos de ${BORDES_TRAMO_S[0]} s`,
      ...BORDES_TRAMO_S.slice(1).map((b, i) => `${BORDES_TRAMO_S[i]}–${b} s`),
      `${BORDES_TRAMO_S[BORDES_TRAMO_S.length - 1]} s o más`,
    ];
    resumenDuraciones = {
      minimoMs: duraciones[0],
      medianaMs: mediana,
      maximoMs: duraciones[duraciones.length - 1],
      tramos: etiquetas.map((etiqueta, i) => ({ etiqueta, cantidad: cantidades[i] })),
    };
  }

  return {
    total: clips.length,
    porCategoria,
    recomendados: CATEGORIAS_RECOMENDADAS.reduce((s, c) => s + porCategoria[c], 0),
    porRevision,
    duraciones: resumenDuraciones,
    advertencias: [...advertencias.entries()]
      .map(([texto, cantidad]) => ({ texto, cantidad }))
      .sort((a, b) => b.cantidad - a.cantidad || a.texto.localeCompare(b.texto, "es")),
  };
}
