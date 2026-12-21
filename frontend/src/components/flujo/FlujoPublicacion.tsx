"use client";

import { useCallback, useEffect, useState } from "react";

import { listarAnalisis } from "@/lib/api/inicio";
import { listarExportaciones } from "@/lib/api/exportacion";
import { listarPaquetes } from "@/lib/api/paquetes";
import { listarCandidatosPropuestos, listarGeneraciones } from "@/lib/api/revision";
import { hayExportacionesEnCurso } from "@/lib/exportacion/estado";
import { calcularFlujo, type DatosFlujo } from "@/lib/flujo/estado";
import { ETIQUETA_ESTADO } from "@/lib/procesamiento/estado";

/** Intervalo de consulta mientras haya trabajos en curso (D-010). */
const INTERVALO_MS = 2000;

type Props = {
  videoId: number;
  /** Cambia cuando la pantalla hizo algo que modifica el flujo (guardar, exportar, aceptar). */
  refresco?: number;
};

async function cargarDatos(videoId: number): Promise<DatosFlujo> {
  const [analisis, generaciones, exportaciones, paquetes] = await Promise.all([
    listarAnalisis(videoId),
    listarGeneraciones(videoId),
    listarExportaciones(videoId),
    listarPaquetes(videoId),
  ]);
  const listas = await Promise.all(generaciones.map((g) => listarCandidatosPropuestos(g.id)));
  return { analisis, generaciones, candidatos: listas.flat(), exportaciones, paquetes };
}

/** Los ocho pasos del flujo del video, calculados con los datos reales del backend. */
export function FlujoPublicacion({ videoId, refresco = 0 }: Props) {
  const [datos, setDatos] = useState<DatosFlujo | null>(null);
  const [error, setError] = useState<string | null>(null);

  const recargar = useCallback(async () => {
    setDatos(await cargarDatos(videoId));
  }, [videoId]);

  useEffect(() => {
    let activo = true;
    cargarDatos(videoId)
      .then((d) => {
        if (activo) {
          setDatos(d);
          setError(null);
        }
      })
      .catch((err: unknown) => {
        if (activo) setError(err instanceof Error ? err.message : "No se pudo cargar el flujo.");
      });
    return () => {
      activo = false;
    };
  }, [videoId, refresco]);

  const enCurso =
    datos !== null &&
    (hayExportacionesEnCurso(datos.exportaciones) ||
      datos.paquetes.some((p) => p.estado === "en_cola" || p.estado === "procesando"));
  useEffect(() => {
    if (!enCurso) return;
    const temporizador = window.setInterval(() => {
      recargar().catch(() => undefined);
    }, INTERVALO_MS);
    return () => window.clearInterval(temporizador);
  }, [enCurso, recargar]);

  if (error !== null) return <p className="mensaje-error" role="alert">{error}</p>;
  if (datos === null) return <p className="texto-secundario">Cargando el flujo…</p>;

  const pasos = calcularFlujo(datos);
  return (
    <section aria-label="Flujo de publicación">
      <ol className="flujo-pasos">
        {pasos.map((paso, indice) => (
          <li key={paso.id} className="flujo-paso" data-estado={paso.estado}>
            <strong>
              {indice + 1}. {paso.titulo}
            </strong>
            <span className={`insignia ${paso.estado === "completo" ? "ok" : paso.estado === "en_curso" ? "aviso" : paso.estado === "error" ? "error" : "neutral"}`}>
              {ETIQUETA_ESTADO[paso.estado]}
              {paso.opcional ? " (opcional)" : ""}
            </span>
            <div className="texto-secundario">{paso.detalle}</div>
          </li>
        ))}
      </ol>
    </section>
  );
}
