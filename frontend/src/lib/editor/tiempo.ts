/** Funciones puras del editor de clips: formato de tiempos, pasos de precisión y límites válidos. */

export const DURACION_MINIMA_MS = 1_000;
export const PASO_FINO_MS = 100;
export const PASO_GRUESO_MS = 1_000;
/** Los controles de arrastre y de teclado trabajan en décimas de segundo. */
export const RESOLUCION_MS = 100;

/** m:ss,d con una décima. Con horas: h:mm:ss,d. */
export function formatearPrecision(ms: number): string {
  const decimas = Math.max(0, Math.round(ms / 100));
  const totalSegundos = Math.floor(decimas / 10);
  const decima = decimas % 10;
  const horas = Math.floor(totalSegundos / 3600);
  const minutos = Math.floor((totalSegundos % 3600) / 60);
  const segundos = totalSegundos % 60;
  const ss = segundos.toString().padStart(2, "0");
  if (horas > 0) return `${horas}:${minutos.toString().padStart(2, "0")}:${ss},${decima}`;
  return `${minutos}:${ss},${decima}`;
}

/** Duración corta: "12,3 s" o "1 min 05,0 s". */
export function formatearDuracion(ms: number): string {
  const segundos = Math.max(0, ms) / 1000;
  if (segundos < 60) return `${segundos.toFixed(1).replace(".", ",")} s`;
  const minutos = Math.floor(segundos / 60);
  const resto = (segundos - minutos * 60).toFixed(1).replace(".", ",").padStart(4, "0");
  return `${minutos} min ${resto} s`;
}

export function redondearAResolucion(ms: number): number {
  return Math.round(ms / RESOLUCION_MS) * RESOLUCION_MS;
}

export type Intervalo = { inicio_ms: number; fin_ms: number };

/**
 * Aplica un cambio a un extremo y devuelve un intervalo válido: dentro de [minimo, maximo] y con al menos
 * DURACION_MINIMA_MS entre inicio y fin. El extremo que no se mueve no cambia.
 */
export function moverExtremo(
  actual: Intervalo,
  extremo: "inicio" | "fin",
  nuevoMs: number,
  minimoMs: number,
  maximoMs: number,
): Intervalo {
  const valor = redondearAResolucion(nuevoMs);
  if (extremo === "inicio") {
    const tope = actual.fin_ms - DURACION_MINIMA_MS;
    return { inicio_ms: Math.min(Math.max(valor, minimoMs), Math.max(tope, minimoMs)), fin_ms: actual.fin_ms };
  }
  const piso = actual.inicio_ms + DURACION_MINIMA_MS;
  return { inicio_ms: actual.inicio_ms, fin_ms: Math.max(Math.min(valor, maximoMs), Math.min(piso, maximoMs)) };
}

/** Posición de un instante en una pista, de 0 a 100 %. Fuera de la ventana se acota. */
export function porcentajeEnVentana(ms: number, ventana: Intervalo): number {
  const ancho = ventana.fin_ms - ventana.inicio_ms;
  if (ancho <= 0) return 0;
  return Math.min(100, Math.max(0, ((ms - ventana.inicio_ms) / ancho) * 100));
}

/** Instante que corresponde a una posición horizontal (0 a 1) de la pista. */
export function instanteDesdeFraccion(fraccion: number, ventana: Intervalo): number {
  const acotada = Math.min(1, Math.max(0, fraccion));
  return redondearAResolucion(ventana.inicio_ms + acotada * (ventana.fin_ms - ventana.inicio_ms));
}

/**
 * Ventana visible de la pista: lo ajustado y lo original con un margen a cada lado, sin salir del video.
 * No depende del borrador, así la pista no se desplaza mientras se arrastra.
 */
export function ventanaDeEdicion(
  original: Intervalo,
  vigente: Intervalo,
  duracionVideoMs: number | null,
  margenMs = 30_000,
): Intervalo {
  const inicio = Math.max(0, Math.min(original.inicio_ms, vigente.inicio_ms) - margenMs);
  const fin = Math.max(original.fin_ms, vigente.fin_ms) + margenMs;
  return { inicio_ms: inicio, fin_ms: duracionVideoMs !== null ? Math.min(fin, duracionVideoMs) : fin };
}

/** True si el recorte deja fuera parte de la zona que el análisis marcó como importante. */
export function entraEnZonaProtegida(borrador: Intervalo, zona: Intervalo): boolean {
  return borrador.inicio_ms > zona.inicio_ms || borrador.fin_ms < zona.fin_ms;
}

export function mismosLimites(a: Intervalo, b: Intervalo): boolean {
  return a.inicio_ms === b.inicio_ms && a.fin_ms === b.fin_ms;
}
