"use client";

import Link from "next/link";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import { ErrorApi } from "@/lib/api/cliente";
import {
  historialDeRevisiones,
  listarCandidatosPropuestos,
  listarGeneraciones,
  revisarCandidato,
} from "@/lib/api/revision";
import type { Candidato, EstadoRevision, Generacion, Revision, Video } from "@/lib/api/tipos";
import { obtenerVideo, urlStreamVideo } from "@/lib/api/videos";

import { formatearFecha } from "../videos/formato";
import {
  ETIQUETA_ESTADO,
  contribucionesPrincipales,
  etiquetaFamilia,
  formatearTiempoMs,
  indiceSiguientePendiente,
  ordenarCandidatos,
  type Orden,
} from "./revision";

type Props = {
  proyectoId: number;
  videoId: number;
};

type FiltroEstado = "todos" | EstadoRevision;

export function PanelRevision({ proyectoId, videoId }: Props) {
  const [video, setVideo] = useState<Video | null>(null);
  const [generaciones, setGeneraciones] = useState<Generacion[] | null>(null);
  const [perfil, setPerfil] = useState<string>("todos");
  const [generacionId, setGeneracionId] = useState<number | null>(null);
  const [cargados, setCargados] = useState<{ generacionId: number; lista: Candidato[] } | null>(null);
  const [orden, setOrden] = useState<Orden>("puntuacion");
  const [filtro, setFiltro] = useState<FiltroEstado>("todos");
  const [seleccion, setSeleccion] = useState<{ generacionId: number; id: number } | null>(null);
  const [historialCargado, setHistorialCargado] = useState<{ candidatoId: number; lista: Revision[] } | null>(null);
  const [comentario, setComentario] = useState("");
  const [guardando, setGuardando] = useState(false);
  const [error, aplicarError] = useState<string | null>(null);
  const [errorReproduccion, setErrorReproduccion] = useState<string | null>(null);
  const reproductor = useRef<HTMLVideoElement | null>(null);

  // --- Carga inicial: video y generaciones ---------------------------------------------------
  useEffect(() => {
    let activo = true;
    Promise.all([obtenerVideo(videoId), listarGeneraciones(videoId)])
      .then(([datosVideo, lista]) => {
        if (!activo) return;
        setVideo(datosVideo);
        setGeneraciones(lista);
        if (lista.length > 0) setGeneracionId(lista[0].id);
      })
      .catch((err: unknown) => {
        if (activo) aplicarError(mensajeDe(err));
      });
    return () => {
      activo = false;
    };
  }, [videoId]);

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

  // --- Candidatos de la generación elegida ---------------------------------------------------
  // Los candidatos y la selección guardan a qué generación pertenecen: si cambia la generación, se descartan solos.
  const candidatos = cargados !== null && cargados.generacionId === generacionId ? cargados.lista : null;

  const cargarCandidatos = useCallback(async (id: number): Promise<void> => {
    const lista = await listarCandidatosPropuestos(id);
    setCargados({ generacionId: id, lista });
  }, []);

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

  const elegir = useCallback(
    (id: number) => {
      if (generacionId === null) return;
      setSeleccion({ generacionId, id });
      setComentario("");
    },
    [generacionId],
  );

  // --- Historial del candidato seleccionado --------------------------------------------------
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
  // --- Reproducción del intervalo ------------------------------------------------------------
  const reproducirIntervalo = useCallback((candidato: Candidato) => {
    const elemento = reproductor.current;
    if (elemento === null) return;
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

  function alAvanzarTiempo() {
    const elemento = reproductor.current;
    if (elemento === null || seleccionado === null) return;
    if (elemento.currentTime >= seleccionado.fin_ms / 1000) {
      elemento.pause();
    }
  }

  // --- Decisión ------------------------------------------------------------------------------
  const decidir = useCallback(
    async (decision: EstadoRevision) => {
      if (seleccionado === null || guardando) return;
      setGuardando(true);
      aplicarError(null);
      try {
        const resultado = await revisarCandidato(
          seleccionado.id,
          decision,
          seleccionado.estado_revision,
          comentario,
        );
        const actualizados = (candidatos ?? []).map((c) => (c.id === resultado.candidato.id ? resultado.candidato : c));
        if (generacionId !== null) setCargados({ generacionId, lista: actualizados });
        setHistorialCargado({ candidatoId: seleccionado.id, lista: [...historial, resultado.revision] });
        setComentario("");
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
          await cargarCandidatos(generacionId).catch(() => undefined);
          historialDeRevisiones(seleccionado.id)
            .then((lista) => setHistorialCargado({ candidatoId: seleccionado.id, lista }))
            .catch(() => undefined);
        }
      } finally {
        setGuardando(false);
      }
    },
    [candidatos, cargarCandidatos, comentario, elegir, generacionId, guardando, historial, orden, seleccionado],
  );

  // --- Teclado -------------------------------------------------------------------------------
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

  // --- Presentación --------------------------------------------------------------------------
  return (
    <section className="tarjeta" aria-labelledby="titulo-revision">
      <div className="encabezado-revision">
        <h2 id="titulo-revision">Revisión de candidatos{video !== null ? `: ${video.nombre}` : ""}</h2>
        <Link className="boton secundario pequeno" href={`/proyectos/${proyectoId}`}>
          Volver al proyecto
        </Link>
      </div>

      {error !== null && <p className="mensaje-error" role="alert">{error}</p>}
      {generaciones === null && error === null && <p className="texto-secundario">Cargando…</p>}

      {generaciones !== null && generaciones.length === 0 && (
        <p className="texto-secundario">
          Este video todavía no tiene generaciones de candidatos. Se generan después de analizar el audio y el video.
        </p>
      )}

      {generaciones !== null && generaciones.length > 0 && (
        <>
          <div className="filtros-revision">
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
              Estado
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
            <p className="texto-secundario" aria-live="polite">
              Generación #{generacion.id} ({generacion.perfil_id} {generacion.perfil_version}, algoritmo{" "}
              {generacion.algoritmo_version}): {generacion.revision.pendiente} pendientes,{" "}
              {generacion.revision.aceptado} aceptados, {generacion.revision.descartado} descartados.{" "}
              {generacion.candidatos_rechazados} rechazos estadísticos no se revisan.
            </p>
          )}

          {generacionesVisibles.length === 0 && (
            <p className="texto-secundario">No hay generaciones para ese perfil.</p>
          )}

          {candidatos !== null && candidatos.length === 0 && generacion !== null && (
            <p className="texto-secundario">Esta generación no propuso ningún candidato.</p>
          )}

          {candidatos !== null && candidatos.length > 0 && (
            <div className="revision">
              <ol className="lista-candidatos" aria-label="Candidatos">
                {visibles.length === 0 && <li className="texto-secundario">Ningún candidato con ese estado.</li>}
                {visibles.map((c) => (
                  <li key={c.id}>
                    <button
                      type="button"
                      className={`candidato${c.id === seleccionadoId ? " activo" : ""}`}
                      aria-current={c.id === seleccionadoId ? "true" : undefined}
                      onClick={() => elegir(c.id)}
                    >
                      <span className="candidato-tiempo">
                        {formatearTiempoMs(c.inicio_ms)} – {formatearTiempoMs(c.fin_ms)}
                      </span>
                      <span className="candidato-puntuacion">{c.puntuacion.toFixed(1)}</span>
                      <span className={`insignia ${claseEstado(c.estado_revision)}`}>
                        {ETIQUETA_ESTADO[c.estado_revision]}
                      </span>
                    </button>
                  </li>
                ))}
              </ol>

              {seleccionado !== null && (
                <div className="detalle-revision">
                  {video?.disponible ? (
                    <>
                      <video
                        ref={reproductor}
                        className="reproductor"
                        controls
                        preload="metadata"
                        src={urlStreamVideo(videoId)}
                        onTimeUpdate={alAvanzarTiempo}
                        onError={() =>
                          setErrorReproduccion("El navegador no puede reproducir este archivo.")
                        }
                        onPlaying={() => setErrorReproduccion(null)}
                      />
                      {errorReproduccion !== null && (
                        <p className="texto-secundario" role="status">{errorReproduccion}</p>
                      )}
                      <div className="fila-acciones">
                        <button className="boton secundario pequeno" type="button" onClick={() => reproducirIntervalo(seleccionado)}>
                          Repetir intervalo (R)
                        </button>
                        <span className="texto-secundario">
                          La reproducción se detiene al final del intervalo. Puede moverse libremente por el video.
                        </span>
                      </div>
                    </>
                  ) : (
                    <p className="mensaje-error" role="alert">
                      El archivo original ya no está en su ruta. Puede revisar los datos, pero no reproducir.
                    </p>
                  )}

                  <dl className="detalles">
                    <dt>Puntuación del evento</dt>
                    <dd>
                      {seleccionado.puntuacion.toFixed(1)}{" "}
                      <span className="insignia neutral">{seleccionado.nivel ?? "sin nivel"}</span>
                    </dd>
                    <dt>Intervalo</dt>
                    <dd>
                      {formatearTiempoMs(seleccionado.inicio_ms)} – {formatearTiempoMs(seleccionado.fin_ms)} (
                      {(seleccionado.duracion_ms / 1000).toFixed(0)} s)
                    </dd>
                    <dt>Núcleo del evento</dt>
                    <dd>
                      {formatearTiempoMs(seleccionado.nucleo_inicio_ms)} – {formatearTiempoMs(seleccionado.nucleo_fin_ms)}
                      {seleccionado.advertencias.includes("nucleo_corto") && " (núcleo corto, menos de 5 s)"}
                    </dd>
                    <dt>Señales</dt>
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
                    <dt>Generación</dt>
                    <dd>#{seleccionado.generacion_id}</dd>
                  </dl>

                  <div className="decision">
                    <label htmlFor="comentario-revision">Motivo o comentario (opcional)</label>
                    <textarea
                      id="comentario-revision"
                      value={comentario}
                      maxLength={500}
                      rows={2}
                      onChange={(e) => setComentario(e.target.value)}
                    />
                    <div className="fila-acciones">
                      <button
                        className="boton aceptar"
                        type="button"
                        disabled={guardando || seleccionado.estado_revision === "aceptado"}
                        onClick={() => void decidir("aceptado")}
                      >
                        Aceptar (A)
                      </button>
                      <button
                        className="boton peligro"
                        type="button"
                        disabled={guardando || seleccionado.estado_revision === "descartado"}
                        onClick={() => void decidir("descartado")}
                      >
                        Descartar (D)
                      </button>
                      <button
                        className="boton secundario"
                        type="button"
                        disabled={guardando || seleccionado.estado_revision === "pendiente"}
                        onClick={() => void decidir("pendiente")}
                      >
                        Volver a pendiente (U)
                      </button>
                      <span className="texto-secundario">
                        Estado actual: {ETIQUETA_ESTADO[seleccionado.estado_revision]}. J/K o flechas: siguiente y anterior.
                      </span>
                    </div>
                  </div>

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
                </div>
              )}
            </div>
          )}
        </>
      )}
    </section>
  );
}

function contarRevision(candidatos: Candidato[]): Record<EstadoRevision, number> {
  const conteo: Record<EstadoRevision, number> = { pendiente: 0, aceptado: 0, descartado: 0 };
  for (const c of candidatos) conteo[c.estado_revision] += 1;
  return conteo;
}

function claseEstado(estado: EstadoRevision): string {
  return estado === "aceptado" ? "ok" : estado === "descartado" ? "error" : "neutral";
}

function mensajeDe(error: unknown): string {
  return error instanceof Error ? error.message : "Error inesperado.";
}
