"use client";

import Link from "next/link";

import type { VideoProduccion } from "@/lib/api/produccion";
import {
  claseInsigniaEtapa,
  CORTO_ETAPA,
  ETIQUETA_DESTINO,
  ETIQUETA_ETAPA,
  formatearFecha,
  urlDeAccion,
} from "@/lib/produccion/estado";

type Props = {
  proyectoId: number;
  video: VideoProduccion;
  /** Fila de puntos con los nombres cortos, sin el detalle de cada etapa. */
  compacto?: boolean;
  /** Si se indica, la acción "procesar" se resuelve con este botón en lugar de abrir otra pantalla. */
  alProcesar?: () => void;
  procesando?: boolean;
};

/** Etapas de producción de un video con su estado real, la siguiente acción y los avisos. Solo presenta datos. */
export function EtapasProduccion({ proyectoId, video, compacto = false, alProcesar, procesando = false }: Props) {
  const accion = video.siguiente_accion;
  const url = urlDeAccion(accion, proyectoId, video.id);
  const procesarAqui = accion.destino === "procesar" && alProcesar !== undefined;

  return (
    <div className="produccion-video">
      {compacto ? (
        <ol className="flujo-chips produccion-chips" aria-label={`Etapas de ${video.nombre}`}>
          {video.etapas.map((etapa) => (
            <li
              key={etapa.id}
              className="flujo-chip produccion-chip"
              data-estado={etapa.estado}
              title={`${etapa.titulo}: ${ETIQUETA_ETAPA[etapa.estado]}. ${etapa.detalle}`}
            >
              <span className="flujo-chip-punto" aria-hidden="true" />
              <span>{CORTO_ETAPA[etapa.id]}</span>
              <span className="sr-only">
                : {ETIQUETA_ETAPA[etapa.estado]}. {etapa.detalle}
              </span>
            </li>
          ))}
        </ol>
      ) : (
        <ol className="produccion-etapas" aria-label={`Etapas de ${video.nombre}`}>
          {video.etapas.map((etapa, indice) => {
            const fecha = formatearFecha(etapa.fecha);
            return (
              <li key={etapa.id} className="produccion-etapa" data-estado={etapa.estado} data-etapa={etapa.id}>
                <div className="produccion-etapa-cabecera">
                  <strong>
                    {indice + 1}. {etapa.titulo}
                  </strong>
                  <span className={claseInsigniaEtapa(etapa.estado)}>
                    {ETIQUETA_ETAPA[etapa.estado]}
                    {etapa.progreso !== null && etapa.estado === "en_progreso" ? ` ${etapa.progreso} %` : ""}
                  </span>
                </div>
                <div className="texto-secundario">{etapa.detalle}</div>
                <div className="texto-secundario produccion-etapa-pie">
                  {etapa.opcional && <span>Opcional</span>}
                  {etapa.estado !== "completado" && etapa.resultado && <span>Hay un resultado anterior disponible</span>}
                  {fecha !== null && <time dateTime={etapa.fecha ?? undefined}>{fecha}</time>}
                </div>
              </li>
            );
          })}
        </ol>
      )}

      <div className="produccion-accion" data-codigo={accion.codigo}>
        <span>
          <strong>Siguiente paso:</strong> {accion.texto}
        </span>
        {procesarAqui ? (
          <button type="button" className="boton pequeno" onClick={alProcesar} disabled={procesando}>
            {procesando ? "Encolando…" : "Procesar ahora"}
          </button>
        ) : (
          url !== null &&
          accion.destino !== null && (
            <Link className="boton pequeno" href={url}>
              {ETIQUETA_DESTINO[accion.destino]}
            </Link>
          )
        )}
      </div>
      {video.avisos.length > 0 && (
        <ul className="produccion-avisos texto-secundario">
          {video.avisos.map((aviso) => (
            <li key={aviso}>{aviso}</li>
          ))}
        </ul>
      )}
    </div>
  );
}
