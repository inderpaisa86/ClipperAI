"use client";

import Link from "next/link";
import { useCallback, useEffect, useMemo, useState } from "react";

import { listarCandidatosPropuestos, listarGeneraciones } from "@/lib/api/revision";
import {
  listarExportaciones,
  solicitarExportacion,
  solicitarLoteExportacion,
  urlDescargaExportacion,
} from "@/lib/api/exportacion";
import type { Candidato, Exportacion, FormatoExportacion, Generacion, Video } from "@/lib/api/tipos";
import { obtenerVideo } from "@/lib/api/videos";
import {
  ETIQUETA_ESTADO_EXPORTACION,
  ETIQUETA_FORMATO,
  exportacionVigente,
  formatearDuracionMs,
  hayExportacionesEnCurso,
} from "@/lib/exportacion/estado";
import { formatearTiempoMs } from "@/components/revision/revision";
import { PanelContenido } from "@/components/contenido/PanelContenido";
import { PaquetePublicacion } from "@/components/exportacion/PaquetePublicacion";
import { FlujoPublicacion } from "@/components/flujo/FlujoPublicacion";
import { ETIQUETA_ETAPA_CLIP, etapasDeClip } from "@/lib/flujo/estado";

/** Intervalo de consulta del estado de las exportaciones (D-010). */
const INTERVALO_MS = 2000;

type Aceptado = Candidato & { perfil: string };

type Props = {
  proyectoId: number;
  videoId: number;
};

export function PanelExportacion({ proyectoId, videoId }: Props) {
  const [video, setVideo] = useState<Video | null>(null);
  const [aceptados, setAceptados] = useState<Aceptado[] | null>(null);
  const [exportaciones, setExportaciones] = useState<Exportacion[]>([]);
  const [formato, setFormato] = useState<FormatoExportacion>("original");
  const [seleccion, setSeleccion] = useState<Set<number>>(new Set());
  const [error, setError] = useState<string | null>(null);
  const [mensaje, setMensaje] = useState<string | null>(null);
  const [enviando, setEnviando] = useState(false);
  const [contenidoAbierto, setContenidoAbierto] = useState<Aceptado | null>(null);

  // --- Carga inicial: video, generaciones y candidatos aceptados -----------------------------
  useEffect(() => {
    let activo = true;
    async function cargar() {
      const [datosVideo, generaciones] = await Promise.all([obtenerVideo(videoId), listarGeneraciones(videoId)]);
      const listas = await Promise.all(
        generaciones.map((g: Generacion) =>
          listarCandidatosPropuestos(g.id).then((cs) =>
            cs
              .filter((c) => c.estado_revision === "aceptado")
              .map((c): Aceptado => ({ ...c, perfil: g.perfil_id })),
          ),
        ),
      );
      if (!activo) return;
      setVideo(datosVideo);
      setAceptados(listas.flat().sort((a, b) => a.inicio_ms - b.inicio_ms || a.id - b.id));
    }
    cargar().catch((err: unknown) => {
      if (activo) setError(mensajeDe(err));
    });
    return () => {
      activo = false;
    };
  }, [videoId]);

  // --- Exportaciones del video, con consulta mientras haya trabajos en curso --------------------
  const recargarExportaciones = useCallback(async () => {
    const lista = await listarExportaciones(videoId);
    setExportaciones(lista);
  }, [videoId]);

  useEffect(() => {
    let activo = true;
    listarExportaciones(videoId)
      .then((lista) => {
        if (activo) setExportaciones(lista);
      })
      .catch((err: unknown) => {
        if (activo) setError(mensajeDe(err));
      });
    return () => {
      activo = false;
    };
  }, [videoId]);

  const enCurso = hayExportacionesEnCurso(exportaciones);
  useEffect(() => {
    if (!enCurso) return;
    const temporizador = window.setInterval(() => {
      recargarExportaciones().catch(() => undefined);
    }, INTERVALO_MS);
    return () => window.clearInterval(temporizador);
  }, [enCurso, recargarExportaciones]);

  // --- Acciones ------------------------------------------------------------------------------
  async function exportarUno(candidato: Aceptado) {
    setError(null);
    setMensaje(null);
    setEnviando(true);
    try {
      const exportacion = await solicitarExportacion(candidato.id, formato);
      setMensaje(
        exportacion.existente
          ? `El candidato ${formatearTiempoMs(candidato.inicio_ms)} ya tenía esta exportación; no se creó otra.`
          : `Exportación en cola para ${formatearTiempoMs(candidato.inicio_ms)}.`,
      );
      await recargarExportaciones();
    } catch (err) {
      setError(mensajeDe(err));
    } finally {
      setEnviando(false);
    }
  }

  async function exportarSeleccion() {
    if (seleccion.size === 0) return;
    setError(null);
    setMensaje(null);
    setEnviando(true);
    try {
      const filas = await solicitarLoteExportacion([...seleccion], formato);
      const nuevas = filas.filter((f) => !f.existente).length;
      setMensaje(
        `${nuevas} exportaciones nuevas en cola. ${filas.length - nuevas} ya existían y no se repitieron.`,
      );
      setSeleccion(new Set());
      await recargarExportaciones();
    } catch (err) {
      setError(mensajeDe(err));
    } finally {
      setEnviando(false);
    }
  }

  function alternar(id: number) {
    setSeleccion((actual) => {
      const siguiente = new Set(actual);
      if (siguiente.has(id)) siguiente.delete(id);
      else siguiente.add(id);
      return siguiente;
    });
  }

  const nombresCandidato = useMemo(() => {
    const mapa = new Map<number, string>();
    for (const c of aceptados ?? []) mapa.set(c.id, formatearTiempoMs(c.inicio_ms));
    return mapa;
  }, [aceptados]);

  return (
    <section className="tarjeta" aria-labelledby="titulo-exportacion">
      <div className="encabezado-revision">
        <h2 id="titulo-exportacion">Exportación de clips{video !== null ? `: ${video.nombre}` : ""}</h2>
        <Link className="boton secundario pequeno" href={`/proyectos/${proyectoId}`}>
          Volver al proyecto
        </Link>
      </div>

      <p className="texto-secundario">
        Cada clip usa los límites vigentes de su candidato aceptado: los originales o los que ajustó en el editor. El video original no se modifica.
        Los archivos se guardan en la carpeta de exportaciones del proyecto.
      </p>

      <FlujoPublicacion videoId={videoId} refresco={exportaciones.filter((e) => e.estado === "completado").length} />

      {error !== null && <p className="mensaje-error" role="alert">{error}</p>}
      {mensaje !== null && <p className="texto-secundario" role="status">{mensaje}</p>}

      {aceptados === null && error === null && <p className="texto-secundario">Cargando…</p>}

      {aceptados !== null && aceptados.length === 0 && (
        <p className="texto-secundario">
          No hay candidatos aceptados. Acepte candidatos en la revisión para poder exportarlos.
        </p>
      )}

      {aceptados !== null && aceptados.length > 0 && (
        <>
          <div className="filtros-revision">
            <label>
              Formato
              <select value={formato} onChange={(e) => setFormato(e.target.value as FormatoExportacion)}>
                <option value="original">{ETIQUETA_FORMATO.original}: resolución y proporción de la fuente</option>
                <option value="vertical_9_16">{ETIQUETA_FORMATO.vertical_9_16}: 1080 x 1920, para Shorts, Reels o TikTok</option>
              </select>
            </label>
            <div className="fila-acciones">
              <button
                className="boton"
                type="button"
                disabled={enviando || seleccion.size === 0}
                onClick={() => void exportarSeleccion()}
              >
                Exportar seleccionados ({seleccion.size})
              </button>
            </div>
          </div>

          <div className="tabla-contenedor">
            <table className="tabla">
              <thead>
                <tr>
                  <th scope="col"><span className="sr-only">Seleccionar</span></th>
                  <th scope="col">Perfil</th>
                  <th scope="col">Intervalo</th>
                  <th scope="col">Etapas del clip</th>
                  <th scope="col">Puntuación</th>
                  <th scope="col">Exportación ({ETIQUETA_FORMATO[formato]})</th>
                  <th scope="col"><span className="sr-only">Acción</span></th>
                </tr>
              </thead>
              <tbody>
                {aceptados.map((candidato) => {
                  const vigente = exportacionVigente(exportaciones, candidato.id, formato, candidato.limites);
                  const etapas = etapasDeClip(candidato, exportaciones);
                  return (
                    <tr key={candidato.id}>
                      <td>
                        <input
                          type="checkbox"
                          aria-label={`Seleccionar candidato ${formatearTiempoMs(candidato.inicio_ms)}`}
                          checked={seleccion.has(candidato.id)}
                          onChange={() => alternar(candidato.id)}
                          disabled={enviando}
                        />
                      </td>
                      <td>{candidato.perfil}</td>
                      <td>
                        {formatearTiempoMs(candidato.limites?.inicio_ms ?? candidato.inicio_ms)} – {formatearTiempoMs(candidato.limites?.fin_ms ?? candidato.fin_ms)}
                      </td>
                      <td>
                        {etapas.map((etapa) => (
                          <span key={etapa} className={`insignia ${etapa === "exportado" ? "ok" : "neutral"}`}>
                            {ETIQUETA_ETAPA_CLIP[etapa]}
                          </span>
                        ))}
                      </td>
                      <td>{candidato.puntuacion.toFixed(1)}</td>
                      <td>
                        {vigente === null ? (
                          <span className="insignia neutral">Sin exportar</span>
                        ) : (
                          <span className={`insignia ${claseEstado(vigente)}`}>
                            {ETIQUETA_ESTADO_EXPORTACION[vigente.estado]}
                          </span>
                        )}
                      </td>
                      <td>
                        {vigente?.estado === "completado" ? (
                          <a className="boton secundario pequeno" href={urlDescargaExportacion(vigente.id)} download>
                            Descargar
                          </a>
                        ) : (
                          <button
                            className="boton secundario pequeno"
                            type="button"
                            disabled={enviando || (vigente !== null && vigente.estado !== "fallido" && vigente.estado !== "cancelado")}
                            onClick={() => void exportarUno(candidato)}
                          >
                            {vigente !== null && (vigente.estado === "fallido" || vigente.estado === "cancelado") ? "Reintentar" : "Exportar"}
                          </button>
                        )}{" "}
                        <Link
                          className="boton secundario pequeno"
                          href={`/proyectos/${proyectoId}/videos/${videoId}/editor?candidato=${candidato.id}`}
                        >
                          Editar
                        </Link>{" "}
                        <button
                          className="boton secundario pequeno"
                          type="button"
                          aria-pressed={contenidoAbierto?.id === candidato.id}
                          onClick={() =>
                            setContenidoAbierto((actual) => (actual?.id === candidato.id ? null : candidato))
                          }
                        >
                          Contenido
                        </button>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>

          {contenidoAbierto !== null && (
            <PanelContenido
              key={contenidoAbierto.id}
              candidatoId={contenidoAbierto.id}
              etiqueta={formatearTiempoMs(contenidoAbierto.inicio_ms)}
              onCerrar={() => setContenidoAbierto(null)}
            />
          )}
        </>
      )}

      <PaquetePublicacion videoId={videoId} seleccion={[...seleccion]} exportaciones={exportaciones} />

      <h3 className="titulo-historial">Exportaciones de este video</h3>
      {exportaciones.length === 0 ? (
        <p className="texto-secundario">Todavía no hay exportaciones.</p>
      ) : (
        <div className="tabla-contenedor">
          <table className="tabla">
            <thead>
              <tr>
                <th scope="col">Candidato</th>
                <th scope="col">Formato</th>
                <th scope="col">Estado</th>
                <th scope="col">Duración</th>
                <th scope="col">Resolución</th>
                <th scope="col">Archivo</th>
              </tr>
            </thead>
            <tbody>
              {exportaciones.map((e) => (
                <tr key={e.id}>
                  <td>
                    {nombresCandidato.get(e.candidato_id) ?? `#${e.candidato_id}`}
                    <div className="texto-secundario">
                      {formatearTiempoMs(e.inicio_ms)} a {formatearTiempoMs(e.fin_ms)}
                    </div>
                  </td>
                  <td>{ETIQUETA_FORMATO[e.formato]}</td>
                  <td>
                    <span className={`insignia ${claseEstado(e)}`}>{ETIQUETA_ESTADO_EXPORTACION[e.estado]}</span>
                    {e.error !== null && <div className="texto-secundario">{e.error}</div>}
                  </td>
                  <td>{formatearDuracionMs(e.duracion_ms)}</td>
                  <td>{e.ancho !== null && e.alto !== null ? `${e.ancho} x ${e.alto}` : "—"}</td>
                  <td>
                    {e.estado === "completado" ? (
                      <a className="boton secundario pequeno" href={urlDescargaExportacion(e.id)} download>
                        Descargar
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

function claseEstado(exportacion: Exportacion | { estado: Exportacion["estado"] }): string {
  if (exportacion.estado === "completado") return "ok";
  if (exportacion.estado === "fallido") return "error";
  if (exportacion.estado === "procesando" || exportacion.estado === "en_cola") return "aviso";
  return "neutral";
}

function mensajeDe(error: unknown): string {
  return error instanceof Error ? error.message : "Error inesperado.";
}
