"use client";

import { useEffect, useRef, useState } from "react";

import { solicitarContextoVisual, type EstadoAnalisisContexto } from "@/lib/api/contexto";

/** Intervalo de consulta mientras el análisis está en la cola o en curso (D-010). */
const INTERVALO_MS = 2000;

type Props = {
  videoId: number;
  /** Estado leído por el padre. Cuando cambia a completado, el padre vuelve a leer los intervalos. */
  estado: EstadoAnalisisContexto | null;
  disponible: boolean;
  /** Vuelve a leer el estado del backend. */
  onRefrescar: () => void;
};

/**
 * Estado del análisis de contexto visual de un video y el botón para lanzarlo. El análisis corre en la cola de
 * trabajos: este componente solo lo pide y consulta su avance, nunca bloquea la pantalla.
 */
export function EstadoContextoVideo({ videoId, estado, disponible, onRefrescar }: Props) {
  const [enviando, setEnviando] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const refrescar = useRef(onRefrescar);
  useEffect(() => {
    refrescar.current = onRefrescar;
  }, [onRefrescar]);

  const activo = estado?.estado === "en_cola" || estado?.estado === "procesando";
  useEffect(() => {
    if (!activo) return;
    const temporizador = window.setInterval(() => refrescar.current(), INTERVALO_MS);
    return () => window.clearInterval(temporizador);
  }, [activo]);

  async function lanzar() {
    setError(null);
    setEnviando(true);
    try {
      await solicitarContextoVisual(videoId);
      refrescar.current();
    } catch (err) {
      setError(err instanceof Error ? err.message : "No se pudo iniciar el análisis.");
    } finally {
      setEnviando(false);
    }
  }

  return (
    <div className="estado-contexto" role="status" aria-live="polite">
      {activo ? (
        <span>
          <span className="insignia aviso">{estado?.estado === "en_cola" ? "En cola" : "Analizando"}</span> Contexto
          visual: {estado?.progreso ?? 0} %. Puede seguir trabajando.
        </span>
      ) : (
        <>
          {!disponible && <span className="texto-secundario">El contexto visual de este video todavía no está analizado.</span>}
          {estado?.estado === "fallido" && <span className="mensaje-error">Último análisis fallido: {estado.error}</span>}
          <button className="boton secundario pequeno" type="button" disabled={enviando} onClick={() => void lanzar()}>
            {disponible ? "Volver a analizar el contexto" : "Analizar contexto visual"}
          </button>
        </>
      )}
      {error !== null && <span className="mensaje-error">{error}</span>}
    </div>
  );
}
