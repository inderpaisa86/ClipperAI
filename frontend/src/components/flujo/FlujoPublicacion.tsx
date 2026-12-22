"use client";

import Link from "next/link";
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
  /** Barra de una línea con los detalles plegados. Sin ella se muestran las ocho tarjetas. */
  compacto?: boolean;
  /** Con el proyecto, cada paso de la barra compacta es un enlace a la pantalla donde se hace. */
  proyectoId?: number;
};

/** Pantalla donde se trabaja cada paso. Null si no tiene una propia. */
function urlDelPaso(id: string, proyectoId: number, videoId: number): string | null {
  const q = `proyecto=${proyectoId}&video=${videoId}`;
  switch (id) {
    case "importado":
      return `/proyectos/${proyectoId}`;
    case "analisis":
      return `/procesamiento?${q}`;
    case "candidatos":
      return `/analisis?${q}`;
    case "revision":
    case "edicion":
      return `/proyectos/${proyectoId}/videos/${videoId}/revision`;
    case "contenido":
      return `/contenido?${q}`;
    case "exportacion":
    case "paquete":
      return `/exportacion?${q}`;
    default:
      return null;
  }
}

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
export function FlujoPublicacion({ videoId, refresco = 0, compacto = false, proyectoId }: Props) {
  const [datos, setDatos] = useState<DatosFlujo | null>(null);
  const [detallesAbiertos, setDetallesAbiertos] = useState(false);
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
  const claseInsignia = (estado: string) =>
    estado === "completo" ? "ok" : estado === "en_curso" ? "aviso" : estado === "error" ? "error" : "neutral";
  const listos = pasos.filter((p) => p.estado === "completo").length;
  const tarjetas = (
    <ol className="flujo-pasos" id="flujo-detalles">
      {pasos.map((paso, indice) => (
        <li key={paso.id} className="flujo-paso" data-estado={paso.estado}>
          <strong>
            {indice + 1}. {paso.titulo}
          </strong>
          <span className={`insignia ${claseInsignia(paso.estado)}`}>
            {ETIQUETA_ESTADO[paso.estado]}
            {paso.opcional ? " (opcional)" : ""}
          </span>
          <div className="texto-secundario">{paso.detalle}</div>
        </li>
      ))}
    </ol>
  );

  if (compacto) {
    return (
      <section aria-label="Flujo de publicación" className="flujo-compacto">
        <div className="flujo-barra">
          <ol className="flujo-chips">
            {pasos.map((paso, indice) => {
              const url = proyectoId !== undefined ? urlDelPaso(paso.id, proyectoId, videoId) : null;
              const contenido = (
                <>
                  <span className="flujo-chip-punto" aria-hidden="true" />
                  <span>
                    {indice + 1}. {paso.corto}
                  </span>
                  <span className="sr-only">
                    : {ETIQUETA_ESTADO[paso.estado]}
                    {paso.opcional ? " (opcional)" : ""}. {paso.detalle}
                  </span>
                </>
              );
              return (
                <li
                  key={paso.id}
                  className="flujo-chip"
                  data-estado={paso.estado}
                  data-enlace={url !== null ? "true" : undefined}
                  title={`${paso.titulo}: ${ETIQUETA_ESTADO[paso.estado]}${paso.opcional ? " (opcional)" : ""}. ${paso.detalle}`}
                >
                  {url !== null ? <Link href={url} className="flujo-chip-enlace">{contenido}</Link> : contenido}
                </li>
              );
            })}
          </ol>
          <button
            className="boton secundario pequeno"
            type="button"
            aria-expanded={detallesAbiertos}
            aria-controls="flujo-detalles"
            onClick={() => setDetallesAbiertos((abierto) => !abierto)}
          >
            {detallesAbiertos ? "Ocultar detalles" : "Ver detalles"} ({listos} de {pasos.length} listos)
          </button>
        </div>
        {detallesAbiertos && tarjetas}
      </section>
    );
  }

  return <section aria-label="Flujo de publicación">{tarjetas}</section>;
}
