"use client";

import { useCallback, useEffect, useState } from "react";

import { EtapasProduccion } from "@/components/produccion/EtapasProduccion";
import { obtenerProduccion, type VideoProduccion } from "@/lib/api/produccion";

/** Intervalo de consulta mientras haya trabajos en curso (D-010). */
const INTERVALO_MS = 2000;

type Props = {
  proyectoId: number;
  videoId: number;
  /** Cambia cuando la pantalla hizo algo que modifica el flujo (procesar, revisar). */
  refresco?: number;
};

/** Etapas de producción de un video, plegadas en una fila de puntos con la siguiente acción siempre visible. */
export function PanelProduccion({ proyectoId, videoId, refresco = 0 }: Props) {
  const [video, setVideo] = useState<VideoProduccion | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [abierto, setAbierto] = useState(false);

  const cargar = useCallback(
    (signal?: AbortSignal) =>
      obtenerProduccion(proyectoId, videoId, signal).then((r) => {
        setVideo(r.videos[0] ?? null);
        setError(null);
      }),
    [proyectoId, videoId],
  );

  useEffect(() => {
    const control = new AbortController();
    cargar(control.signal).catch((e: unknown) => {
      if (!control.signal.aborted) setError(e instanceof Error ? e.message : "No se pudo cargar el estado.");
    });
    return () => control.abort();
  }, [cargar, refresco]);

  const enCurso = (video?.en_curso.length ?? 0) > 0;
  useEffect(() => {
    if (!enCurso) return;
    const temporizador = window.setInterval(() => {
      cargar().catch(() => undefined);
    }, INTERVALO_MS);
    return () => window.clearInterval(temporizador);
  }, [enCurso, cargar]);

  if (error !== null) return <p className="mensaje-error" role="alert">{error}</p>;
  if (video === null) return <p className="texto-secundario">Cargando el estado de producción…</p>;
  const listas = video.etapas.filter((e) => e.estado === "completado").length;

  return (
    <section className="bloque produccion-panel" aria-labelledby="titulo-produccion-video">
      <div className="produccion-cabecera">
        <h2 id="titulo-produccion-video" className="titulo-seccion">Producción de este video</h2>
        <button
          type="button"
          className="boton secundario pequeno"
          aria-expanded={abierto}
          onClick={() => setAbierto((a) => !a)}
        >
          {abierto ? "Ocultar etapas" : "Ver etapas"} ({listas} de {video.etapas.length} listas)
        </button>
      </div>
      <EtapasProduccion proyectoId={proyectoId} video={video} compacto={!abierto} />
    </section>
  );
}
