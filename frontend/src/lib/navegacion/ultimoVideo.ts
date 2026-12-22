/**
 * Último proyecto y video que se abrieron en Análisis o Exportación. Se guarda en localStorage del navegador (no en el
 * backend) para que el menú lateral vuelva al mismo video en vez de saltar al más reciente.
 */

const CLAVE = "clipperai.modulos.ultimoVideo";

export type UltimoVideo = { proyectoId: number; videoId: number };

export function leerUltimoVideo(): UltimoVideo | null {
  try {
    const bruto = window.localStorage.getItem(CLAVE);
    if (bruto === null) return null;
    const dato = JSON.parse(bruto) as Partial<UltimoVideo>;
    if (Number.isSafeInteger(dato.proyectoId) && Number.isSafeInteger(dato.videoId)) {
      return { proyectoId: dato.proyectoId as number, videoId: dato.videoId as number };
    }
  } catch {
    // Almacenamiento bloqueado o contenido inválido: se ignora y se usa el video más reciente.
  }
  return null;
}

export function guardarUltimoVideo(valor: UltimoVideo): void {
  try {
    window.localStorage.setItem(CLAVE, JSON.stringify(valor));
  } catch {
    // Sin almacenamiento no hay memoria del último video; el resto funciona igual.
  }
}
