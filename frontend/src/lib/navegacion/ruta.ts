/**
 * Interpretación de la ruta actual para la navegación (submenú del sidebar y migas de la barra superior).
 * Solo conoce las rutas que existen en la aplicación; no consulta el backend, así que no inventa nombres.
 */

export type Miga = {
  etiqueta: string;
  /** Null cuando el nivel no tiene pantalla propia o es la página actual. */
  href: string | null;
};

export type EnlaceProyecto = {
  etiqueta: string;
  href: string;
};

export type ContextoRuta = {
  proyectoId: string | null;
  videoId: string | null;
  migas: Miga[];
  /** Enlaces del proyecto abierto, para el submenú de Proyectos. Vacío fuera de un proyecto. */
  enlacesProyecto: EnlaceProyecto[];
};

const SECCION_VIDEO: Record<string, string> = {
  analisis: "Análisis",
  revision: "Revisión",
  editor: "Editor",
  exportacion: "Exportación",
};

const ENTERO_POSITIVO = /^[1-9]\d{0,9}$/;

export function interpretarRuta(ruta: string | null): ContextoRuta {
  const segmentos = (ruta ?? "/").split("/").filter((s) => s.length > 0);
  const vacio: ContextoRuta = { proyectoId: null, videoId: null, migas: [], enlacesProyecto: [] };

  if (segmentos.length === 0) {
    return { ...vacio, migas: [{ etiqueta: "Inicio", href: null }] };
  }
  if (segmentos[0] === "biblioteca") {
    return { ...vacio, migas: [{ etiqueta: "Inicio", href: "/" }, { etiqueta: "Biblioteca de clips", href: null }] };
  }
  const MODULOS: Record<string, string> = { analisis: "Análisis", exportacion: "Exportación", procesamiento: "Procesamiento", contenido: "Contenido" };
  if (MODULOS[segmentos[0]] !== undefined) {
    const etiqueta = MODULOS[segmentos[0]];
    return { ...vacio, migas: [{ etiqueta: "Inicio", href: "/" }, { etiqueta, href: null }] };
  }
  if (segmentos[0] !== "proyectos") {
    return vacio;
  }

  const inicio: Miga = { etiqueta: "Inicio", href: "/" };
  const proyectos: Miga = { etiqueta: "Proyectos", href: "/proyectos" };
  const proyectoId = segmentos[1] !== undefined && ENTERO_POSITIVO.test(segmentos[1]) ? segmentos[1] : null;

  if (proyectoId === null) {
    return { ...vacio, migas: [inicio, { ...proyectos, href: null }] };
  }

  const hrefProyecto = `/proyectos/${proyectoId}`;
  const videoId =
    segmentos[2] === "videos" && segmentos[3] !== undefined && ENTERO_POSITIVO.test(segmentos[3])
      ? segmentos[3]
      : null;
  const seccion = videoId !== null ? SECCION_VIDEO[segmentos[4] ?? ""] : undefined;

  const enlacesProyecto: EnlaceProyecto[] = [{ etiqueta: "Videos del proyecto", href: hrefProyecto }];
  if (videoId !== null) {
    const base = `${hrefProyecto}/videos/${videoId}`;
    enlacesProyecto.push(
      { etiqueta: "Análisis", href: `${base}/analisis` },
      { etiqueta: "Revisión", href: `${base}/revision` },
      { etiqueta: "Exportación", href: `${base}/exportacion` },
    );
  }

  if (videoId === null || seccion === undefined) {
    return {
      proyectoId,
      videoId,
      enlacesProyecto,
      migas: [inicio, proyectos, { etiqueta: `Proyecto #${proyectoId}`, href: null }],
    };
  }

  return {
    proyectoId,
    videoId,
    enlacesProyecto,
    migas: [
      inicio,
      proyectos,
      { etiqueta: `Proyecto #${proyectoId}`, href: hrefProyecto },
      { etiqueta: `Video #${videoId}`, href: null },
      { etiqueta: seccion, href: null },
    ],
  };
}
