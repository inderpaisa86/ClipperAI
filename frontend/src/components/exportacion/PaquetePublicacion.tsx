"use client";

import { useCallback, useEffect, useState } from "react";
import { listarPaquetes, previsualizarPaquete, solicitarPaquete, urlDescargaPaquete } from "@/lib/api/paquetes";
import type { Exportacion, Paquete, ResumenPaquete } from "@/lib/api/tipos";
import { ETIQUETA_ESTADO_EXPORTACION, ETIQUETA_FORMATO } from "@/lib/exportacion/estado";
import { formatearTiempoMs } from "@/components/revision/revision";

/** Intervalo de consulta del estado del paquete (D-010). */
const INTERVALO_MS = 2000;

type Props = {
  videoId: number;
  /** Candidatos marcados en la tabla de exportación. */
  seleccion: number[];
  exportaciones: Exportacion[];
  /** Se llama cuando cambia la lista de paquetes, para que la pantalla actualice su resumen. */
  onCambio?: () => void;
};

type Alcance = "todos" | "seleccion";

export function PaquetePublicacion({ videoId, seleccion, exportaciones, onCambio }: Props) {
  const [alcance, setAlcance] = useState<Alcance>("todos");
  const [previa, setPrevia] = useState<ResumenPaquete | null>(null);
  const [paquetes, setPaquetes] = useState<Paquete[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [mensaje, setMensaje] = useState<string | null>(null);
  const [enviando, setEnviando] = useState(false);

  // Si se vacía la selección, el alcance vuelve a "todos" sin cambiar el estado guardado.
  const seleccionOrdenada = [...seleccion].sort((a, b) => a - b);
  const usaSeleccion = alcance === "seleccion" && seleccionOrdenada.length > 0;
  const idsClave = usaSeleccion ? seleccionOrdenada.join(",") : "todos";
  // Cambia cuando termina una exportación: la vista previa debe reflejarlo.
  const claveExportaciones = exportaciones
    .filter((e) => e.estado === "completado")
    .map((e) => e.id)
    .join(",");

  useEffect(() => {
    let activo = true;
    const ids = idsClave === "todos" ? null : idsClave.split(",").map(Number);
    previsualizarPaquete(videoId, ids)
      .then((resumen) => {
        if (activo) setPrevia(resumen);
      })
      .catch((err: unknown) => {
        if (activo) setError(mensajeDe(err));
      });
    return () => {
      activo = false;
    };
  }, [videoId, idsClave, claveExportaciones]);

  const recargar = useCallback(async () => {
    setPaquetes(await listarPaquetes(videoId));
    onCambio?.();
  }, [videoId, onCambio]);

  useEffect(() => {
    let activo = true;
    listarPaquetes(videoId)
      .then((lista) => {
        if (activo) setPaquetes(lista);
      })
      .catch((err: unknown) => {
        if (activo) setError(mensajeDe(err));
      });
    return () => {
      activo = false;
    };
  }, [videoId]);

  const enCurso = paquetes.find((p) => p.estado === "en_cola" || p.estado === "procesando") ?? null;
  const ultimoListo = paquetes.find((p) => p.estado === "completado") ?? null;
  const ultimoFallido = paquetes.find((p) => p.estado === "fallido" || p.estado === "cancelado") ?? null;
  const reintentar = ultimoFallido !== null && (ultimoListo === null || ultimoFallido.id > ultimoListo.id);

  useEffect(() => {
    if (enCurso === null) return;
    const temporizador = window.setInterval(() => {
      recargar().catch(() => undefined);
    }, INTERVALO_MS);
    return () => window.clearInterval(temporizador);
  }, [enCurso, recargar]);

  async function crear() {
    setError(null);
    setMensaje(null);
    setEnviando(true);
    try {
      const paquete = await solicitarPaquete(videoId, usaSeleccion ? seleccionOrdenada : null);
      setMensaje(
        paquete.existente
          ? "Ya hay un paquete en preparación. No se creó otro."
          : "Paquete en cola. El ZIP aparecerá aquí cuando esté listo.",
      );
      await recargar();
    } catch (err) {
      setError(mensajeDe(err));
    } finally {
      setEnviando(false);
    }
  }

  const bloqueado = enviando || enCurso !== null || previa === null || !previa.listo;

  return (
    <section className="paquete-publicacion" aria-labelledby="titulo-paquete">
      <h2 className="modulo-subtitulo" id="titulo-paquete">Paquetes de publicación (ZIP)</h2>
      <p className="texto-secundario">
        Reúne los MP4 exportados, sus textos de publicación por plataforma, los subtítulos disponibles, los metadatos de cada clip, un índice y un README. No incluye candidatos descartados ni
        exportaciones que no hayan terminado.
      </p>

      <div className="filtros-revision">
        <label>
          <input
            type="radio"
            name="alcance-paquete"
            checked={!usaSeleccion}
            onChange={() => setAlcance("todos")}
          />{" "}
          Todos los clips exportados
        </label>
        <label>
          <input
            type="radio"
            name="alcance-paquete"
            checked={usaSeleccion}
            disabled={seleccionOrdenada.length === 0}
            onChange={() => setAlcance("seleccion")}
          />{" "}
          Solo los seleccionados ({seleccionOrdenada.length})
        </label>
      </div>

      {error !== null && <p className="mensaje-error" role="alert">{error}</p>}
      {mensaje !== null && <p className="texto-secundario" role="status">{mensaje}</p>}

      {previa !== null && (
        <>
          {!previa.listo && (
            <p className="texto-secundario">
              No hay clips exportados y aceptados que incluir. Exporte al menos un clip para crear el paquete.
            </p>
          )}
          <div className="tabla-contenedor">
            <table className="tabla">
              <tbody>
                <tr>
                  <th scope="row">Clips incluidos</th>
                  <td>{previa.clips}</td>
                </tr>
                <tr>
                  <th scope="row">Archivos MP4</th>
                  <td>{previa.archivos_mp4}</td>
                </tr>
                <tr>
                  <th scope="row">Formatos</th>
                  <td>{previa.formatos.length > 0 ? previa.formatos.join(", ") : "—"}</td>
                </tr>
                <tr>
                  <th scope="row">Textos de publicación</th>
                  <td>{previa.textos > 0 ? `${previa.textos} de ${previa.clips} clips` : "No hay textos disponibles"}</td>
                </tr>
                <tr>
                  <th scope="row">Subtítulos</th>
                  <td>{previa.subtitulos > 0 ? previa.subtitulos : "No hay subtítulos disponibles"}</td>
                </tr>
                <tr>
                  <th scope="row">Archivos en el ZIP</th>
                  <td>{previa.archivos_total} (incluye indice_general.txt y README.txt)</td>
                </tr>
                <tr>
                  <th scope="row">Tamaño aproximado</th>
                  <td>{formatearTamano(previa.bytes_mp4)}</td>
                </tr>
              </tbody>
            </table>
          </div>
          {previa.omitidos.length > 0 && (
            <details>
              <summary className="texto-secundario">Clips o formatos no incluidos ({previa.omitidos.length})</summary>
              <ul>
                {previa.omitidos.map((o, indice) => (
                  <li key={indice} className="texto-secundario">
                    {o.inicio_ms !== null
                      ? `Clip ${formatearTiempoMs(o.inicio_ms)}`
                      : `Candidato ${o.candidato_id ?? ""}`}
                    {o.formato !== null ? ` (${ETIQUETA_FORMATO[o.formato]})` : ""}: {o.motivo}
                  </li>
                ))}
              </ul>
            </details>
          )}
        </>
      )}

      <div className="fila-acciones">
        {ultimoListo !== null && (
          <a className="boton secundario" href={urlDescargaPaquete(ultimoListo.id)} download>
            Descargar último ZIP ({formatearTamano(ultimoListo.archivo_bytes ?? 0)})
          </a>
        )}
        {reintentar && ultimoFallido !== null && (
          <span className="insignia error">Último intento {ETIQUETA_ESTADO_EXPORTACION[ultimoFallido.estado]}</span>
        )}
        <button className="boton" type="button" disabled={bloqueado} onClick={() => void crear()}>
          {ultimoFallido !== null && reintentar ? "Reintentar paquete" : "Crear paquete ZIP"}
        </button>
      </div>

      {enCurso !== null && (
        <p className="texto-secundario" role="status">
          <span className={`insignia ${enCurso.estado === "procesando" ? "aviso" : "neutral"}`}>
            {ETIQUETA_ESTADO_EXPORTACION[enCurso.estado]}
          </span>{" "}
          Preparando el ZIP: {enCurso.progreso} %
        </p>
      )}
      {ultimoFallido !== null && reintentar && ultimoFallido.error !== null && (
        <p className="mensaje-error" role="alert">{ultimoFallido.error}</p>
      )}

      {paquetes.length > 0 && (
        <div className="tabla-contenedor">
          <table className="tabla">
            <thead>
              <tr>
                <th scope="col">Creado</th>
                <th scope="col">Estado</th>
                <th scope="col">Contenido</th>
                <th scope="col">Archivo</th>
              </tr>
            </thead>
            <tbody>
              {paquetes.map((p) => (
                <tr key={p.id}>
                  <td>
                    #{p.id} · {new Date(p.creado).toLocaleString("es")}
                    <div className="texto-secundario">
                      {p.candidatos === null ? "Todos los clips exportados" : `${p.candidatos.length} clips elegidos`}
                    </div>
                  </td>
                  <td>
                    <span className={`insignia ${claseEstado(p.estado)}`}>{ETIQUETA_ESTADO_EXPORTACION[p.estado]}</span>
                    {p.error !== null && <div className="mensaje-error historial-error">{p.error}</div>}
                  </td>
                  <td>
                    {p.resumen.clips !== undefined ? (
                      <>
                        {p.resumen.clips} clips · {p.resumen.archivos_mp4 ?? 0} MP4
                        {p.resumen.formatos !== undefined && p.resumen.formatos.length > 0 ? ` (${p.resumen.formatos.join(", ")})` : ""}
                        <div className="texto-secundario">
                          {p.resumen.textos ?? 0} textos · {p.resumen.subtitulos ?? 0} subtítulos · {p.resumen.archivos_total ?? 0} archivos en el ZIP
                        </div>
                        {(p.resumen.omitidos?.length ?? 0) > 0 && (
                          <details>
                            <summary className="texto-secundario">No incluidos ({p.resumen.omitidos?.length})</summary>
                            <ul>
                              {p.resumen.omitidos?.map((o, indice) => (
                                <li key={indice} className="texto-secundario">
                                  {o.inicio_ms !== null ? `Clip ${formatearTiempoMs(o.inicio_ms)}` : `Candidato ${o.candidato_id ?? ""}`}
                                  {o.formato !== null ? ` (${ETIQUETA_FORMATO[o.formato]})` : ""}: {o.motivo}
                                </li>
                              ))}
                            </ul>
                          </details>
                        )}
                      </>
                    ) : (
                      "—"
                    )}
                  </td>
                  <td>
                    {p.estado === "completado" ? (
                      <a className="boton secundario pequeno" href={urlDescargaPaquete(p.id)} download>
                        Descargar{p.archivo_bytes !== null ? ` (${formatearTamano(p.archivo_bytes)})` : ""}
                      </a>
                    ) : (
                      "—"
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}

function claseEstado(estado: Paquete["estado"]): string {
  if (estado === "completado") return "ok";
  if (estado === "fallido") return "error";
  if (estado === "procesando" || estado === "en_cola") return "aviso";
  return "neutral";
}

function formatearTamano(bytes: number): string {
  if (bytes < 1024 * 1024) return `${Math.max(1, Math.round(bytes / 1024))} KB`;
  if (bytes < 1024 * 1024 * 1024) return `${(bytes / (1024 * 1024)).toFixed(1).replace(".", ",")} MB`;
  return `${(bytes / (1024 * 1024 * 1024)).toFixed(2).replace(".", ",")} GB`;
}

function mensajeDe(error: unknown): string {
  return error instanceof Error ? error.message : "Error inesperado.";
}
