/**
 * Preferencia local del sidebar compacto. Se guarda en localStorage del navegador (no en el backend) y se expone
 * como store para useSyncExternalStore, de modo que el primer render coincide con el del servidor.
 */

const CLAVE = "clipperai.sidebar.compacto";
const oyentes = new Set<() => void>();
/** Respaldo en memoria para cuando el navegador bloquea el almacenamiento. */
let enMemoria: boolean | null = null;

export function suscribirCompacto(oyente: () => void): () => void {
  oyentes.add(oyente);
  window.addEventListener("storage", oyente);
  return () => {
    oyentes.delete(oyente);
    window.removeEventListener("storage", oyente);
  };
}

export function leerCompacto(): boolean {
  if (enMemoria !== null) return enMemoria;
  try {
    return window.localStorage.getItem(CLAVE) === "1";
  } catch {
    return false;
  }
}

export function leerCompactoServidor(): boolean {
  return false;
}

export function guardarCompacto(valor: boolean): void {
  enMemoria = valor;
  try {
    window.localStorage.setItem(CLAVE, valor ? "1" : "0");
  } catch {
    // Sin almacenamiento la preferencia vale solo mientras la pestaña siga abierta.
  }
  oyentes.forEach((oyente) => oyente());
}
