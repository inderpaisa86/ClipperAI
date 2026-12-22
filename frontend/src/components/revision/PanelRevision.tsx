"use client";

import Link from "next/link";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import { ErrorApi } from "@/lib/api/cliente";
import { listarFotogramasVideo, urlMiniaturaVideo } from "@/lib/api/analisis";
import { obtenerBiblioteca, type ClipBiblioteca } from "@/lib/api/biblioteca";
import { CLASE_RECOMENDACION, ETIQUETA_RECOMENDACION } from "@/lib/biblioteca/estado";
import {
  listarExportaciones,
  solicitarExportacion,
  urlDescargaExportacion,
} from "@/lib/api/exportacion";
import {
  historialDeRevisiones,
  listarCandidatosPropuestos,
  listarGeneraciones,
  revisarCandidato,
} from "@/lib/api/revision";
import type {
  Candidato,
  EstadoRevision,
  Exportacion,
  FormatoExportacion,
  Generacion,
  Revision,
  Video,
} from "@/lib/api/tipos";
import { obtenerVideo, urlStreamVideo } from "@/lib/api/videos";
import {
  ETIQUETA_ESTADO_EXPORTACION,
  ETIQUETA_FORMATO,
  exportacionVigente,
  formatearDuracionMs,
  hayExportacionesEnCurso,
} from "@/lib/exportacion/estado";
import { fotogramaMasCercano } from "@/lib/media/miniaturas";
import {
  alBuscar,
  alCambiarTiempo,
  crearEstado,
  type EstadoReproduccion,
} from "@/lib/revision/reproduccion";

import { formatearFecha } from "../videos/formato";
import {
  ETIQUETA_ESTADO,
  contribucionesPrincipales,
  etiquetaFamilia,
  etiquetaFuenteContenido,
  etiquetaTranscripcion,
  formatearTiempoMs,
  indiceSiguientePendiente,
  ordenarCandidatos,
  type Orden,
} from "./revision";

type Props = {
  proyectoId: number;
  videoId: number;
  /** Generación y candidato que se abren al cargar, si existen. Los usa la biblioteca. */
  generacionInicial?: number | null;
  candidatoInicial?: number | null;
  /** Se llama tras guardar una decisión, para que el estado de producción se actualice. */
  alRevisar?: () => void;
};

type FiltroEstado = "todos" | EstadoRevision;

/** Intervalo de consulta del estado de las exportaciones (D-010). */
const INTERVALO_MS = 2000;

export function PanelRevision({
  proyectoId,
  videoId,
  generacionInicial = null,
  candidatoInicial = null,
  alRevisar,
}: Props) {
  const [video, setVideo] = useState<Video | null>(null);
  const [generaciones, setGeneraciones] = useState<Generacion[] | null>(null);
  const [perfil, setPerfil] = useState<string>("todos");
  const [generacionId, setGeneracionId] = useState<number | null>(null);
  const [cargados, setCargados] = useState<{ generacionId: number; lista: Candidato[] } | null>(null);
  const [orden, setOrden] = useState<Orden>("puntuacion");
  const [filtro, setFiltro] = useState<FiltroEstado>("todos");
  // Preselección desde la biblioteca (D-102): si la generación existe, se abre en ese candidato.
  const [seleccion, setSeleccion] = useState<{ generacionId: number; id: number } | null>(
    generacionInicial !== null && candidatoInicial !== null ? { generacionId: generacionInicial, id: candidatoInicial } : null,
  );
  const [historialCargado, setHistorialCargado] = useState<{ candidatoId: number; lista: Revision[] } | null>(null);
  const [comentario, setComentario] = useState("");
  const [guardando, setGuardando] = useState(false);
  const [error, aplicarError] = useState<string | null>(null);
  const [errorReproduccion, setErrorReproduccion] = useState<string | null>(null);
  const [fotogramas, setFotogramas] = useState<number[]>([]);
  const [exportaciones, setExportaciones] = useState<Exportacion[]>([]);
  const [formato, setFormato] = useState<FormatoExportacion>("original");
  const [exportando, setExportando] = useState(false);
  const [mensajeExport, setMensajeExport] = useState<string | null>(null);
  const reproductor = useRef<HTMLVideoElement | null>(null);
  const controlReproduccion = useRef<EstadoReproduccion | null>(null);
  // Recomendación del selector (D-104) y gameplay de cada candidato, leídos de la biblioteca (solo lectura).
  const [recomendaciones, setRecomendaciones] = useState<ReadonlyMap<number, ClipBiblioteca>>(new Map());
  const [decisiones, setDecisiones] = useState(0);

  useEffect(() => {
    const control = new AbortController();
    obtenerBiblioteca(
      proyectoId,
      {
        revision: null, recomendacion: null, banderas: [], videoId, perfil: null, buscar: "",
        orden: "id", descendente: false, pagina: 1, tamano: 100,
      },
      control.signal,
    )
      .then((r) => setRecomendaciones(new Map(r.clips.map((c) => [c.id, c]))))
      // Sin estos datos la revisión sigue funcionando; solo no se muestra la línea de recomendación.
      .catch(() => undefined);
    return () => control.abort();
  }, [proyectoId, videoId, decisiones]);

  // --- Carga inicial: video, generaciones, fotogramas para miniaturas y exportaciones --------------
  useEffect(() => {
    let activo = true;
    Promise.all([obtenerVideo(videoId), listarGeneraciones(videoId)])
      .then(([datosVideo, lista]) => {
        if (!activo) return;
        setVideo(datosVideo);
        setGeneraciones(lista);
        const inicial = lista.find((g) => g.id === generacionInicial);
        if (lista.length > 0) setGeneracionId(inicial?.id ?? lista[0].id);
      })
      .catch((err: unknown) => {
        if (activo) aplicarError(mensajeDe(err));
      });
    listarFotogramasVideo(videoId)
      .then((lista) => {
        if (activo) setFotogramas(lista.map((f) => f.tiempo_ms));
      })
      .catch(() => {
        // Sin análisis de video no hay miniaturas. Se muestra un marcador en su lugar.
      });
    listarExportaciones(videoId)
      .then((lista) => {
        if (activo) setExportaciones(lista);
      })
      .catch(() => undefined);
    return () => {
      activo = false;
    };
  }, [videoId, generacionInicial]);

  const perfiles = useMemo(() => [...new Set((generaciones ?? []).map((g) => g.perfil_id))].sort(), [generaciones]);
  const generacionesVisibles = useMemo(
    () => (generaciones ?? []).filter((g) => perfil === "todos" || g.perfil_id === perfil),
    [generaciones, perfil],
  );
  const generacion = generaciones?.find((g) => g.id === generacionId) ?? null;

  function elegirPerfil(nuevo: string) {
    setPerfil(nuevo);
    const primera = (generaciones ?? []).find((g) => nuevo === "todos" || g.perfil_id === nuevo);
    setGeneracionId(primera?.id ?? null);
  }

  // --- Candidatos de la generación elegida. Se descartan solos si cambia la generación. -----------
  useEffect(() => {
    if (generacionId === null) return;
    let activo = true;
    listarCandidatosPropuestos(generacionId)
      .then((lista) => {
        if (activo) setCargados({ generacionId, lista });
      })
      .catch((err: unknown) => {
        if (activo) aplicarError(mensajeDe(err));
      });
    return () => {
      activo = false;
    };
  }, [generacionId]);

  const candidatos = cargados !== null && cargados.generacionId === generacionId ? cargados.lista : null;
  const ordenados = useMemo(() => ordenarCandidatos(candidatos ?? [], orden), [candidatos, orden]);
  const visibles = useMemo(
    () => ordenados.filter((c) => filtro === "todos" || c.estado_revision === filtro),
    [ordenados, filtro],
  );
  const porDefecto = ordenados.find((c) => c.estado_revision === "pendiente") ?? ordenados[0] ?? null;
  const seleccionadoId =
    seleccion !== null && seleccion.generacionId === generacionId && candidatos?.some((c) => c.id === seleccion.id)
      ? seleccion.id
      : (porDefecto?.id ?? null);
  const seleccionado = candidatos?.find((c) => c.id === seleccionadoId) ?? null;
  const recomendacionSeleccionada = seleccionado !== null ? recomendaciones.get(seleccionado.id) : undefined;

  const elegir = useCallback(
    (id: number) => {
      if (generacionId === null) return;
      setSeleccion({ generacionId, id });
      setComentario("");
      setMensajeExport(null);
    },
    [generacionId],
  );

  // --- Historial del candidato seleccionado --------------------------------------------------------
  const historial = useMemo(
    () => (historialCargado !== null && historialCargado.candidatoId === seleccionadoId ? historialCargado.lista : []),
    [historialCargado, seleccionadoId],
  );

  useEffect(() => {
    if (seleccionadoId === null) return;
    let activo = true;
    historialDeRevisiones(seleccionadoId)
      .then((lista) => {
        if (activo) setHistorialCargado({ candidatoId: seleccionadoId, lista });
      })
      .catch((err: unknown) => {
        if (activo) aplicarError(mensajeDe(err));
      });
    return () => {
      activo = false;
    };
  }, [seleccionadoId]);

  // --- Exportaciones: consulta mientras haya trabajos en curso --------------------------------------
  const enCurso = hayExportacionesEnCurso(exportaciones);
  useEffect(() => {
    if (!enCurso) return;
    const temporizador = window.setInterval(() => {
      listarExportaciones(videoId)
        .then(setExportaciones)
        .catch(() => undefined);
    }, INTERVALO_MS);
    return () => window.clearInterval(temporizador);
  }, [enCurso, videoId]);

  async function exportarSeleccionado(formatoElegido: FormatoExportacion) {
    if (seleccionado === null) return;
    setExportando(true);
    aplicarError(null);
    setMensajeExport(null);
    try {
      const exportacion = await solicitarExportacion(seleccionado.id, formatoElegido);
      setMensajeExport(
        exportacion.existente
          ? `Ya existía una exportación ${ETIQUETA_FORMATO[formatoElegido].toLowerCase()} de este candidato; no se creó otra.`
          : `Exportación ${ETIQUETA_FORMATO[formatoElegido].toLowerCase()} en cola.`,
      );
      setExportaciones(await listarExportaciones(videoId));
    } catch (err) {
      aplicarError(mensajeDe(err));
    } finally {
      setExportando(false);
    }
  }

  // --- Reproducción del intervalo ------------------------------------------------------------------
  const reproducirIntervalo = useCallback((candidato: Candidato) => {
    const elemento = reproductor.current;
    if (elemento === null) return;
    controlReproduccion.current = crearEstado(candidato.inicio_ms, candidato.fin_ms);
    const ir = () => {
      elemento.currentTime = candidato.inicio_ms / 1000;
      elemento.play().catch(() => {
        // El navegador puede bloquear la reproducción automática. La persona puede pulsar el botón.
      });
    };
    if (elemento.readyState >= 1) {
      ir();
    } else {
      elemento.addEventListener("loadedmetadata", ir, { once: true });
    }
  }, []);

  useEffect(() => {
    if (seleccionado !== null && video?.disponible) {
      reproducirIntervalo(seleccionado);
    }
    // Solo al cambiar de candidato, no cuando cambia su estado de revisión.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [seleccionadoId, video?.disponible]);

  // La pausa al final del intervalo se aplica una sola vez y solo mientras se reproduce dentro de él.
  // Un salto manual fuera del intervalo la desarma (reglas en lib/revision/reproduccion.ts).
  function alAvanzarTiempo() {
    const elemento = reproductor.current;
    const estado = controlReproduccion.current;
    if (elemento === null || estado === null) return;
    const resultado = alCambiarTiempo(estado, elemento.currentTime, !elemento.paused);
    controlReproduccion.current = resultado.estado;
    if (resultado.pausar) elemento.pause();
  }

  function alBuscarVideo() {
    const elemento = reproductor.current;
    const estado = controlReproduccion.current;
    if (elemento === null || estado === null) return;
    controlReproduccion.current = alBuscar(estado, elemento.currentTime);
  }

  // --- Decisión ------------------------------------------------------------------------------------
  const decidir = useCallback(
    async (decision: EstadoRevision) => {
      if (seleccionado === null || guardando) return;
      setGuardando(true);
      aplicarError(null);
      try {
        const resultado = await revisarCandidato(seleccionado.id, decision, seleccionado.estado_revision, comentario);
        const actualizados = (candidatos ?? []).map((c) => (c.id === resultado.candidato.id ? resultado.candidato : c));
        if (generacionId !== null) setCargados({ generacionId, lista: actualizados });
        setHistorialCargado({ candidatoId: seleccionado.id, lista: [...historial, resultado.revision] });
        setComentario("");
        setDecisiones((n) => n + 1);
        alRevisar?.();
        setGeneraciones((actuales) =>
          (actuales ?? []).map((g) => (g.id === generacionId ? { ...g, revision: contarRevision(actualizados) } : g)),
        );
        if (decision !== "pendiente") {
          const siguiente = indiceSiguientePendiente(ordenarCandidatos(actualizados, orden), seleccionado.id);
          if (siguiente !== null) elegir(siguiente);
        }
      } catch (err) {
        aplicarError(mensajeDe(err));
        if (err instanceof ErrorApi && err.estado === 409 && generacionId !== null) {
          // Otro cambio se adelantó: se muestra el estado real antes de continuar.
          const lista = await listarCandidatosPropuestos(generacionId).catch(() => null);
          if (lista !== null) setCargados({ generacionId, lista });
          historialDeRevisiones(seleccionado.id)
            .then((h) => setHistorialCargado({ candidatoId: seleccionado.id, lista: h }))
            .catch(() => undefined);
        }
      } finally {
        setGuardando(false);
      }
    },
    [alRevisar, candidatos, comentario, elegir, generacionId, guardando, historial, orden, seleccionado],
  );

  // --- Teclado -------------------------------------------------------------------------------------
  useEffect(() => {
    function alPulsar(evento: KeyboardEvent) {
      const destino = evento.target as HTMLElement | null;
      const etiqueta = destino?.tagName ?? "";
      if (etiqueta === "TEXTAREA" || etiqueta === "INPUT" || etiqueta === "SELECT") return;
      if (evento.ctrlKey || evento.metaKey || evento.altKey) return;
      const tecla = evento.key.toLowerCase();
      const posicion = visibles.findIndex((c) => c.id === seleccionadoId);
      if (tecla === "a") void decidir("aceptado");
      else if (tecla === "d") void decidir("descartado");
      else if (tecla === "u") void decidir("pendiente");
      else if (tecla === "r" && seleccionado !== null) reproducirIntervalo(seleccionado);
      else if (tecla === "j" || tecla === "arrowdown") {
        if (posicion >= 0 && posicion < visibles.length - 1) elegir(visibles[posicion + 1].id);
      } else if (tecla === "k" || tecla === "arrowup") {
        if (posicion > 0) elegir(visibles[posicion - 1].id);
      } else return;
      evento.preventDefault();
    }
    window.addEventListener("keydown", alPulsar);
    return () => window.removeEventListener("keydown", alPulsar);
  }, [decidir, elegir, reproducirIntervalo, seleccionado, seleccionadoId, visibles]);

  // --- Presentación --------------------------------------------------------------------------------
  const conteo = generacion?.revision ?? { pendiente: 0, aceptado: 0, descartado: 0 };
  const exportacionesSeleccion = seleccionado !== null
    ? (["original", "vertical_9_16"] as FormatoExportacion[]).map((f) => ({
        formato: f,
        vigente: exportacionVigente(exportaciones, seleccionado.id, f),
      }))
    : [];

  return (
    <section className="revision-pantalla" aria-labelledby="titulo-revision">
      <header className="revision-barra">
        <div className="revision-titulo">
          <Link className="volver" href={`/proyectos/${proyectoId}`}>← Proyecto</Link>
          <h1 id="titulo-revision">{video?.nombre ?? "Revisión de candidatos"}</h1>
        </div>
        <div className="revision-filtros">
          <label>
            Perfil
            <select value={perfil} onChange={(e) => elegirPerfil(e.target.value)}>
              <option value="todos">Todos</option>
              {perfiles.map((p) => (
                <option key={p} value={p}>{p}</option>
              ))}
            </select>
          </label>
          <label>
            Generación
            <select
              value={generacionId ?? ""}
              onChange={(e) => setGeneracionId(Number(e.target.value))}
              disabled={generacionesVisibles.length === 0}
            >
              {generacionesVisibles.map((g) => (
                <option key={g.id} value={g.id}>
                  #{g.id} · {g.perfil_id} · {formatearFecha(g.creado)} · {g.candidatos_propuestos} candidatos
                </option>
              ))}
            </select>
          </label>
          <label>
            Mostrar
            <select value={filtro} onChange={(e) => setFiltro(e.target.value as FiltroEstado)}>
              <option value="todos">Todos</option>
              <option value="pendiente">Pendientes</option>
              <option value="aceptado">Aceptados</option>
              <option value="descartado">Descartados</option>
            </select>
          </label>
          <label>
            Orden
            <select value={orden} onChange={(e) => setOrden(e.target.value as Orden)}>
              <option value="puntuacion">Mayor puntuación</option>
              <option value="tiempo">Orden en el video</option>
            </select>
          </label>
        </div>
        {generacion !== null && (
          <p className="revision-conteo" aria-live="polite">
            <span className="insignia neutral">{conteo.pendiente} pendientes</span>
            <span className="insignia ok">{conteo.aceptado} aceptados</span>
            <span className="insignia error">{conteo.descartado} descartados</span>
          </p>
        )}
      </header>

      {error !== null && <p className="mensaje-error" role="alert">{error}</p>}

      {generaciones === null && error === null && <p className="texto-secundario">Cargando…</p>}

      {generaciones !== null && generaciones.length === 0 && (
        <p className="texto-secundario">
          Este video todavía no tiene generaciones de candidatos. Se generan después de analizar el audio y el video.
        </p>
      )}

      {generaciones !== null && generaciones.length > 0 && candidatos !== null && candidatos.length === 0 && (
        <p className="texto-secundario">Esta generación no propuso ningún candidato.</p>
      )}

      {candidatos !== null && candidatos.length > 0 && (
        <div className="revision-cuerpo">
          <ol className="revision-lista" aria-label="Candidatos">
            {visibles.length === 0 && <li className="texto-secundario">Ningún candidato con ese estado.</li>}
            {visibles.map((c) => {
              const activo = c.id === seleccionadoId;
              const tiempo = fotogramaMasCercano(fotogramas, c.inicio_ms);
              return (
                <li key={c.id}>
                  <button
                    type="button"
                    className={`candidato-item${activo ? " activo" : ""}`}
                    aria-current={activo ? "true" : undefined}
                    onClick={() => elegir(c.id)}
                  >
                    <span className="candidato-miniatura">
                      {tiempo !== null ? (
                        // Fotograma del análisis más cercano al inicio del candidato, servido por el proxy.
                        // eslint-disable-next-line @next/next/no-img-element
                        <img src={urlMiniaturaVideo(videoId, tiempo)} alt="" loading="lazy" />
                      ) : (
                        <span className="miniatura-vacia">Sin miniatura</span>
                      )}
                    </span>
                    <span className="candidato-datos">
                      <span className="candidato-tiempo">
                        {formatearTiempoMs(c.inicio_ms)} – {formatearTiempoMs(c.fin_ms)}
                      </span>
                      <span className="candidato-meta">
                        <span className="candidato-puntuacion">{c.puntuacion.toFixed(1)}</span>
                        <span className={`chip-estado ${c.estado_revision}`}>{ETIQUETA_ESTADO[c.estado_revision]}</span>
                        {etiquetaTranscripcion(c.transcripcion) !== null && (
                          <span className="chip-transcripcion">{etiquetaTranscripcion(c.transcripcion)}</span>
                        )}
                        {etiquetaFuenteContenido(c.contenido_fuente) !== null && (
                          <span className="chip-transcripcion">{etiquetaFuenteContenido(c.contenido_fuente)}</span>
                        )}
                      </span>
                    </span>
                  </button>
                </li>
              );
            })}
          </ol>

          {seleccionado !== null && (
            <div className="revision-principal">
              <figure className="reproductor-marco">
                {video?.disponible ? (
                  <video
                    ref={reproductor}
                    controls
                    preload="metadata"
                    src={urlStreamVideo(videoId)}
                    onTimeUpdate={alAvanzarTiempo}
                    onSeeking={alBuscarVideo}
                    onError={() => setErrorReproduccion("El navegador no puede reproducir este archivo.")}
                    onPlaying={() => setErrorReproduccion(null)}
                  />
                ) : (
                  <p className="mensaje-error" role="alert">
                    El archivo original ya no está en su ruta. Puede revisar los datos, pero no reproducir.
                  </p>
                )}
                {errorReproduccion !== null && <figcaption role="status">{errorReproduccion}</figcaption>}
              </figure>

              <div className="candidato-resumen">
                <div className="tiempos">
                  <span className="tiempo-grande">
                    {formatearTiempoMs(seleccionado.inicio_ms)} – {formatearTiempoMs(seleccionado.fin_ms)}
                  </span>
                  <span className="texto-secundario">
                    Duración {(seleccionado.duracion_ms / 1000).toFixed(0)} s · Núcleo {formatearTiempoMs(seleccionado.nucleo_inicio_ms)}–{formatearTiempoMs(seleccionado.nucleo_fin_ms)}
                    {seleccionado.advertencias.includes("nucleo_corto") && " (núcleo corto)"}
                  </span>
                </div>
                <div className="puntuacion-bloque">
                  <span className="puntuacion-valor">{seleccionado.puntuacion.toFixed(1)}</span>
                  <span className="texto-secundario" title="Orden relativo dentro de este video, no una probabilidad">
                    Puntuación del evento · nivel relativo {seleccionado.nivel ?? "sin nivel"}
                  </span>
                </div>
                <span className={`chip-estado grande ${seleccionado.estado_revision}`}>
                  {ETIQUETA_ESTADO[seleccionado.estado_revision]}
                </span>
                {recomendacionSeleccionada !== undefined && (
                  <div className="recomendacion-revision" data-categoria={recomendacionSeleccionada.recomendacion.categoria}>
                    <span className={`insignia ${CLASE_RECOMENDACION[recomendacionSeleccionada.recomendacion.categoria]}`}>
                      {ETIQUETA_RECOMENDACION[recomendacionSeleccionada.recomendacion.categoria]}
                    </span>
                    <span className="texto-secundario">
                      Índice {recomendacionSeleccionada.recomendacion.indice} ·{" "}
                      {recomendacionSeleccionada.contexto?.disponible
                        ? `${Math.round(recomendacionSeleccionada.contexto.fraccion_gameplay * 100)} % gameplay`
                        : "gameplay sin analizar"}
                    </span>
                  </div>
                )}
              </div>

              <div className="acciones-revision">
                <button
                  className="boton aceptar"
                  type="button"
                  disabled={guardando || seleccionado.estado_revision === "aceptado"}
                  onClick={() => void decidir("aceptado")}
                >
                  Aceptar <kbd>A</kbd>
                </button>
                <button
                  className="boton peligro"
                  type="button"
                  disabled={guardando || seleccionado.estado_revision === "descartado"}
                  onClick={() => void decidir("descartado")}
                >
                  Descartar <kbd>D</kbd>
                </button>
                <button
                  className="boton secundario"
                  type="button"
                  disabled={guardando || seleccionado.estado_revision === "pendiente"}
                  onClick={() => void decidir("pendiente")}
                >
                  Volver a pendiente <kbd>U</kbd>
                </button>
                <button className="boton secundario" type="button" onClick={() => reproducirIntervalo(seleccionado)}>
                  Repetir intervalo <kbd>R</kbd>
                </button>
                <Link
                  className="boton secundario"
                  href={`/proyectos/${proyectoId}/videos/${videoId}/editor?candidato=${seleccionado.id}`}
                >
                  Editar clip
                </Link>
              </div>

              <div className="comentario-revision">
                <label htmlFor="comentario-revision">Motivo o comentario (opcional)</label>
                <textarea
                  id="comentario-revision"
                  value={comentario}
                  maxLength={500}
                  rows={2}
                  onChange={(e) => setComentario(e.target.value)}
                />
              </div>

              {seleccionado.estado_revision === "aceptado" ? (
                <section className="exportar-candidato" aria-labelledby="titulo-exportar-candidato">
                  <h2 id="titulo-exportar-candidato">Exportar este clip</h2>
                  <div className="exportar-formatos">
                    <label>
                      Formato
                      <select value={formato} onChange={(e) => setFormato(e.target.value as FormatoExportacion)}>
                        <option value="original">Original (resolución de la fuente)</option>
                        <option value="vertical_9_16">Vertical 9:16 (1080 x 1920)</option>
                      </select>
                    </label>
                    <button
                      className="boton"
                      type="button"
                      disabled={exportando || exportacionVigente(exportaciones, seleccionado.id, formato)?.estado === "completado" || enCursoCandidato(exportaciones, seleccionado.id, formato)}
                      onClick={() => void exportarSeleccionado(formato)}
                    >
                      Exportar {ETIQUETA_FORMATO[formato].toLowerCase()}
                    </button>
                  </div>
                  <ul className="exportar-estados">
                    {exportacionesSeleccion.map(({ formato: f, vigente }) => (
                      <li key={f}>
                        <span>{ETIQUETA_FORMATO[f]}</span>
                        <EstadoExportacionFila exportacion={vigente} />
                      </li>
                    ))}
                  </ul>
                  {mensajeExport !== null && <p className="texto-secundario" role="status">{mensajeExport}</p>}
                  <p className="texto-secundario">
                    Los clips usan exactamente el intervalo de este candidato. El video original no se modifica.{" "}
                    <Link href={`/proyectos/${proyectoId}/videos/${videoId}/exportacion`}>Ver todas las exportaciones</Link>
                  </p>
                </section>
              ) : (
                <p className="texto-secundario">Acepte este candidato para poder exportarlo.</p>
              )}

              <details className="detalles-candidato">
                <summary>Detalles, señales e historial</summary>
                <dl className="detalles">
                  <dt>Señales activas</dt>
                  <dd>
                    {Object.entries(seleccionado.familias)
                      .filter(([, activa]) => activa)
                      .map(([familia]) => etiquetaFamilia(familia))
                      .join(", ") || "Ninguna"}
                  </dd>
                  <dt>Aportan más</dt>
                  <dd>
                    {contribucionesPrincipales(seleccionado.desglose)
                      .map((c) => `${c.etiqueta} (${c.valor.toFixed(1)})`)
                      .join("; ") || "Sin contribución relevante"}
                  </dd>
                  <dt>Cambios de escena</dt>
                  <dd>{seleccionado.eventos.length}</dd>
                  <dt>Miniatura</dt>
                  <dd>
                    {fotogramaMasCercano(fotogramas, seleccionado.inicio_ms) !== null
                      ? `Fotograma del análisis en ${formatearTiempoMs(fotogramaMasCercano(fotogramas, seleccionado.inicio_ms) ?? 0)}`
                      : "Sin análisis de video"}
                  </dd>
                  <dt>Generación</dt>
                  <dd>#{seleccionado.generacion_id}</dd>
                </dl>
                <h3 className="titulo-historial">Historial de revisiones</h3>
                {historial.length === 0 ? (
                  <p className="texto-secundario">Sin revisiones todavía.</p>
                ) : (
                  <ul className="historial">
                    {[...historial].reverse().map((h) => (
                      <li key={h.id}>
                        <strong>{ETIQUETA_ESTADO[h.estado_anterior]} → {ETIQUETA_ESTADO[h.decision]}</strong>{" "}
                        <span className="texto-secundario">{formatearFecha(h.creado)}</span>
                        {h.comentario !== null && <div>{h.comentario}</div>}
                      </li>
                    ))}
                  </ul>
                )}
              </details>
            </div>
          )}
        </div>
      )}
    </section>
  );
}

/** Estado de una exportación en una fila de la lista del clip, con su descarga si ya está lista. */
function EstadoExportacionFila({ exportacion }: { exportacion: Exportacion | null }) {
  if (exportacion === null) return <span className="texto-secundario">Sin exportar</span>;
  if (exportacion.estado === "completado") {
    return (
      <span className="estado-exportacion">
        <span className="insignia ok">{ETIQUETA_ESTADO_EXPORTACION.completado}</span>
        <span className="texto-secundario">{formatearDuracionMs(exportacion.duracion_ms)}</span>
        <a className="boton secundario pequeno" href={urlDescargaExportacion(exportacion.id)} download>
          Descargar
        </a>
      </span>
    );
  }
  if (exportacion.estado === "fallido") {
    return (
      <span className="estado-exportacion">
        <span className="insignia error">{ETIQUETA_ESTADO_EXPORTACION.fallido}</span>
        <span className="texto-secundario">{exportacion.error ?? "Sin detalle"}</span>
      </span>
    );
  }
  return (
    <span className="estado-exportacion">
      <span className="insignia aviso">{ETIQUETA_ESTADO_EXPORTACION[exportacion.estado]}</span>
    </span>
  );
}

function enCursoCandidato(exportaciones: readonly Exportacion[], candidatoId: number, formato: FormatoExportacion): boolean {
  const vigente = exportacionVigente(exportaciones, candidatoId, formato);
  return vigente !== null && (vigente.estado === "en_cola" || vigente.estado === "procesando");
}

function contarRevision(candidatos: Candidato[]): Record<EstadoRevision, number> {
  const conteo: Record<EstadoRevision, number> = { pendiente: 0, aceptado: 0, descartado: 0 };
  for (const c of candidatos) conteo[c.estado_revision] += 1;
  return conteo;
}

function mensajeDe(error: unknown): string {
  return error instanceof Error ? error.message : "Error inesperado.";
}
