"use client";

import { useState } from "react";

import { formatearTiempoMs } from "@/components/revision/revision";
import { formatearBytes, formatearFecha } from "@/components/videos/formato";
import { urlDescargaExportacion } from "@/lib/api/exportacion";
import type { EstadoExportacion, Exportacion, FormatoExportacion, Paquete } from "@/lib/api/tipos";
import { ETIQUETA_ESTADO_EXPORTACION, ETIQUETA_FORMATO, formatearDuracionMs } from "@/lib/exportacion/estado";
import { paquetesDeCandidato } from "@/lib/exportacion/resumen";

type Props = {
  exportaciones: readonly Exportacion[];
  paquetes: readonly Paquete[];
};

function claseEstado(estado: EstadoExportacion): string {
  if (estado === "completado") return "ok";
  if (estado === "fallido") return "error";
  if (estado === "procesando" || estado === "en_cola") return "aviso";
  return "neutral";
}

/** Todas las exportaciones del video, de la más reciente a la más antigua. Solo lectura: nunca borra ni reemplaza nada. */
export function HistorialExportaciones({ exportaciones, paquetes }: Props) {
  const [formato, setFormato] = useState<FormatoExportacion | "todos">("todos");
  const [estado, setEstado] = useState<EstadoExportacion | "todos">("todos");

  if (exportaciones.length === 0) {
    return (
      <div className="vacio-modulo" role="status">
        <h3>Todavía no hay exportaciones</h3>
        <p>Cuando exporte un clip aparecerá aquí con su fecha, formato, tamaño y archivo. El historial se conserva.</p>
      </div>
    );
  }

  const filas = [...exportaciones]
    .filter((e) => (formato === "todos" || e.formato === formato) && (estado === "todos" || e.estado === estado))
    .sort((a, b) => b.id - a.id);

  return (
    <>
      <div className="filtros-historial">
        <label>
          Formato
          <select value={formato} onChange={(e) => setFormato(e.target.value as FormatoExportacion | "todos")}>
            <option value="todos">Todos</option>
            <option value="original">{ETIQUETA_FORMATO.original}</option>
            <option value="vertical_9_16">{ETIQUETA_FORMATO.vertical_9_16}</option>
          </select>
        </label>
        <label>
          Estado
          <select value={estado} onChange={(e) => setEstado(e.target.value as EstadoExportacion | "todos")}>
            <option value="todos">Todos</option>
            {(Object.keys(ETIQUETA_ESTADO_EXPORTACION) as EstadoExportacion[]).map((clave) => (
              <option key={clave} value={clave}>{ETIQUETA_ESTADO_EXPORTACION[clave]}</option>
            ))}
          </select>
        </label>
        <span className="texto-secundario">{filas.length} de {exportaciones.length}</span>
      </div>

      <div className="tabla-contenedor historial-tabla">
        <table className="tabla">
          <thead>
            <tr>
              <th scope="col">Fecha</th>
              <th scope="col">Clip</th>
              <th scope="col">Formato</th>
              <th scope="col">Duración</th>
              <th scope="col">Archivo</th>
              <th scope="col">Estado</th>
              <th scope="col">Paquetes</th>
              <th scope="col"><span className="sr-only">Descarga</span></th>
            </tr>
          </thead>
          <tbody>
            {filas.map((e) => {
              const relacionados = paquetesDeCandidato(paquetes, e.candidato_id);
              return (
                <tr key={e.id}>
                  <td>{formatearFecha(e.creado)}</td>
                  <td>
                    #{e.candidato_id}
                    <div className="texto-secundario">
                      {formatearTiempoMs(e.inicio_ms)}–{formatearTiempoMs(e.fin_ms)}
                    </div>
                  </td>
                  <td>{ETIQUETA_FORMATO[e.formato]}</td>
                  <td>{formatearDuracionMs(e.duracion_ms)}</td>
                  <td>
                    {e.ancho !== null && e.alto !== null ? `${e.ancho} × ${e.alto}` : "—"}
                    {e.archivo_bytes !== null && <div className="texto-secundario">{formatearBytes(e.archivo_bytes)}</div>}
                  </td>
                  <td>
                    <span className={`insignia ${claseEstado(e.estado)}`}>
                      {ETIQUETA_ESTADO_EXPORTACION[e.estado]}
                      {e.estado === "procesando" ? ` ${e.progreso} %` : ""}
                    </span>
                    {e.error !== null && <div className="mensaje-error historial-error">{e.error}</div>}
                  </td>
                  <td>{relacionados.length > 0 ? relacionados.map((id) => `#${id}`).join(", ") : "—"}</td>
                  <td>
                    {e.estado === "completado" ? (
                      <a className="boton secundario pequeno" href={urlDescargaExportacion(e.id)} download>Descargar</a>
                    ) : (
                      "—"
                    )}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </>
  );
}
