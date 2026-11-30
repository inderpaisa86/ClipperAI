/**
 * Control temporal del reproductor en la revisión (sin DOM, para poder probarlo).
 *
 * Regla. Al reproducir un candidato, el reproductor se detiene una sola vez al llegar al final de su intervalo.
 * La parada solo aplica mientras la reproducción sigue dentro del intervalo. Un salto manual que deja el intervalo
 * desarma la parada: a partir de ahí el usuario controla el video y no se le pausa por cruzar el final.
 * Un salto manual de vuelta dentro del intervalo no vuelve a armarla. Cambiar de candidato la arma de nuevo.
 */

export type EstadoReproduccion = {
  inicioS: number;
  finS: number;
  /** true mientras la parada al final del intervalo sigue pendiente. */
  parada: boolean;
};

/** Tolerancia en segundos para considerar que un salto cae dentro del intervalo. */
const TOLERANCIA_S = 0.25;

export function crearEstado(inicioMs: number, finMs: number): EstadoReproduccion {
  return { inicioS: inicioMs / 1000, finS: finMs / 1000, parada: true };
}

/**
 * Se llama al terminar un salto manual (o al colocar el reproductor en el inicio del intervalo).
 * Si el tiempo cae fuera del intervalo, la parada queda desarmada.
 */
export function alBuscar(estado: EstadoReproduccion, tiempoS: number): EstadoReproduccion {
  const dentro = tiempoS >= estado.inicioS - TOLERANCIA_S && tiempoS <= estado.finS + TOLERANCIA_S;
  if (dentro) return estado;
  return { ...estado, parada: false };
}

/**
 * Se llama en cada actualización de tiempo. Pausa una sola vez, al cruzar el final del intervalo mientras se
 * reproduce. Si el video está en pausa, no hace nada: nunca fuerza una pausa que ya existe.
 */
export function alCambiarTiempo(
  estado: EstadoReproduccion,
  tiempoS: number,
  reproduciendo: boolean,
): { estado: EstadoReproduccion; pausar: boolean } {
  if (!estado.parada || !reproduciendo) {
    return { estado, pausar: false };
  }
  if (tiempoS >= estado.finS) {
    return { estado: { ...estado, parada: false }, pausar: true };
  }
  return { estado, pausar: false };
}
