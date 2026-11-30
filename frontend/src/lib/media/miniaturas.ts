/**
 * Fotograma del análisis más cercano a un instante. Devuelve null si no hay fotogramas.
 * Los fotogramas son representativos, no continuos: el más cercano puede estar a algunos segundos del instante.
 */
export function fotogramaMasCercano(tiempos: readonly number[], objetivoMs: number): number | null {
  let mejor: number | null = null;
  let distancia = Number.POSITIVE_INFINITY;
  for (const tiempo of tiempos) {
    const d = Math.abs(tiempo - objetivoMs);
    if (d < distancia) {
      distancia = d;
      mejor = tiempo;
    }
  }
  return mejor;
}

/** Distancia en ms entre el instante pedido y el fotograma elegido. Sirve para avisar cuando la miniatura está lejos. */
export function distanciaAlFotograma(tiempoFotograma: number, objetivoMs: number): number {
  return Math.abs(tiempoFotograma - objetivoMs);
}