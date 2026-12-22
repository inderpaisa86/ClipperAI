"use client";

import Link from "next/link";
import { useCallback, useEffect, useMemo, useRef, useState, type KeyboardEvent, type PointerEvent } from "react";

import {
  guardarAjuste,
  obtenerAjuste,
  obtenerSugerenciasRecorte,
  restaurarAjuste,
  type AjusteClip,
  type OrigenAjuste,
  type SugerenciaRecorte,
  type SugerenciasRecorte,
} from "@/lib/api/ajustes";
import { listarExportaciones, solicitarExportacion, urlDescargaExportacion } from "@/lib/api/exportacion";
import { listarCandidatosPropuestos, listarGeneraciones } from "@/lib/api/revision";
import type { Candidato, Exportacion, FormatoExportacion, Video } from "@/lib/api/tipos";
import { obtenerVideo, urlStreamVideo } from "@/lib/api/videos";
import {
  entraEnZonaProtegida,
  formatearDuracion,
  formatearPrecision,
  instanteDesdeFraccion,
  mismosLimites,
  moverExtremo,
  PASO_FINO_MS,
  PASO_GRUESO_MS,
  porcentajeEnVentana,
  ventanaDeEdicion,
  type Intervalo,
} from "@/lib/editor/tiempo";
import {
  ETIQUETA_ESTADO_EXPORTACION,
  ETIQUETA_FORMATO,
  exportacionVigente,
  hayExportacionesEnCurso,
} from "@/lib/exportacion/estado";
import { PanelContenido } from "@/components/contenido/PanelContenido";
import { BandaContexto } from "@/components/contexto/BandaContexto";
import { EstadoContextoVideo } from "@/components/contexto/EstadoContextoVideo";
import { FlujoPublicacion } from "@/components/flujo/FlujoPublicacion";
import { obtenerContextoVideo, type ContextoVideo } from "@/lib/api/contexto";

/** Intervalo de consulta del estado de las exportaciones (D-010). */
const INTERVALO_MS = 2000;
const MAXIMO_DETALLE = 200;
const FORMATOS: FormatoExportacion[] = ["original", "vertical_9_16"];
const ETIQUETA_ORIGEN: Record<OrigenAjuste, string> = {
  manual: "Manual",
  sugerencia: "Sugerencia aplicada",
  restaurado: "Restaurado al original",
};

type Props = {
  proyectoId: number;
  videoId: number;
  candidatoId: number;
};

type OrigenBorrador = { origen: "manual" | "sugerencia"; detalle: string | null };

export function EditorClip({ proyectoId, videoId, candidatoId }: Props) {
  const [video, setVideo] = useState<Video | null>(null);
  const [candidato, setCandidato] = useState<Candidato | null>(null);
  const [ajuste, setAjuste] = useState<AjusteClip | null>(null);
  const [sugerencias, setSugerencias] = useState<SugerenciasRecorte | null>(null);
  const [errorSugerencias, setErrorSugerencias] = useState<string | null>(null);
  const [exportaciones, setExportaciones] = useState<Exportacion[]>([]);
  const [borrador, setBorrador] = useState<Intervalo | null>(null);
  const [origenBorrador, setOrigenBorrador] = useState<OrigenBorrador>({ origen: "manual", detalle: null });
  const [cursorMs, setCursorMs] = useState(0);
  const [previsualizando, setPrevisualizando] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [mensaje, setMensaje] = useState<string | null>(null);
  const [ocupado, setOcupado] = useState(false);
  const [contenidoAbierto, setContenidoAbierto] = useState(false);
  const [refrescoFlujo, setRefrescoFlujo] = useState(0);
  const [contexto, setContexto] = useState<ContextoVideo | null>(null);
  const contextoDisponible = useRef(false);

  const videoRef = useRef<HTMLVideoElement | null>(null);
  const pistaRef = useRef<HTMLDivElement | null>(null);
  const arrastrando = useRef<{ extremo: "inicio" | "fin"; desplazamientoPx: number } | null>(null);
  const intervaloPrevio = useRef<Intervalo | null>(null);

  // --- Carga: video, candidato, ajuste y sugerencias -----------------------------------------
  const cargarSugerencias = useCallback(async () => {
    try {
      setSugerencias(await obtenerSugerenciasRecorte(candidatoId));
      setErrorSugerencias(null);
    } catch (err) {
      setSugerencias(null);
      setErrorSugerencias(mensajeDe(err));
    }
  }, [candidatoId]);

  useEffect(() => {
    let activo = true;
    async function cargar() {
      const [datosVideo, generaciones, datosAjuste] = await Promise.all([
        obtenerVideo(videoId),
        listarGeneraciones(videoId),
        obtenerAjuste(candidatoId),
      ]);
      const listas = await Promise.all(generaciones.map((g) => listarCandidatosPropuestos(g.id)));
      const encontrado = listas.flat().find((c) => c.id === candidatoId) ?? null;
      if (!activo) return;
      if (encontrado === null) {
        setError("El candidato no existe en este video.");
        return;
      }
      setVideo(datosVideo);
      setCandidato(encontrado);
      setAjuste(datosAjuste);
      setBorrador({ inicio_ms: datosAjuste.inicio_ms, fin_ms: datosAjuste.fin_ms });
    }
    cargar().catch((err: unknown) => {
      if (activo) setError(mensajeDe(err));
    });
    obtenerSugerenciasRecorte(candidatoId)
      .then((datos) => {
        if (!activo) return;
        setSugerencias(datos);
        setErrorSugerencias(null);
      })
      .catch((err: unknown) => {
        if (!activo) return;
        setSugerencias(null);
        setErrorSugerencias(mensajeDe(err));
      });
    listarExportaciones(videoId)
      .then((lista) => {
        if (activo) setExportaciones(lista);
      })
      .catch(() => undefined);
    obtenerContextoVideo(videoId)
      .then((datos) => {
        if (!activo) return;
        contextoDisponible.current = datos.disponible;
        setContexto(datos);
      })
      .catch(() => undefined);
    return () => {
      activo = false;
    };
  }, [videoId, candidatoId]);

  // Contexto visual (D-103): al terminar un análisis se releen los intervalos y las sugerencias.
  const refrescarContexto = useCallback(() => {
    obtenerContextoVideo(videoId)
      .then((datos) => {
        const recienTerminado = datos.disponible && (!contextoDisponible.current || datos.ultimo.estado === "completado");
        contextoDisponible.current = datos.disponible;
        setContexto(datos);
        if (recienTerminado) void cargarSugerencias();
      })
      .catch(() => undefined);
  }, [videoId, cargarSugerencias]);

  const recargarExportaciones = useCallback(async () => {
    setExportaciones(await listarExportaciones(videoId));
  }, [videoId]);

  const enCurso = hayExportacionesEnCurso(exportaciones);
  useEffect(() => {
    if (!enCurso) return;
    const temporizador = window.setInterval(() => {
      recargarExportaciones().catch(() => undefined);
      setRefrescoFlujo((n) => n + 1);
    }, INTERVALO_MS);
    return () => window.clearInterval(temporizador);
  }, [enCurso, recargarExportaciones]);

  // --- Derivados -----------------------------------------------------------------------------
  const vigente: Intervalo | null = ajuste !== null ? { inicio_ms: ajuste.inicio_ms, fin_ms: ajuste.fin_ms } : null;
  const original: Intervalo | null = ajuste !== null ? ajuste.original : null;
  const duracionVideoMs = video?.duracion_segundos != null ? Math.round(video.duracion_segundos * 1000) : null;
  const ventana = useMemo<Intervalo | null>(
    () => (original !== null && vigente !== null ? ventanaDeEdicion(original, vigente, duracionVideoMs) : null),
    // Los objetos se recrean en cada render: la ventana solo depende de estos números.
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [original?.inicio_ms, original?.fin_ms, vigente?.inicio_ms, vigente?.fin_ms, duracionVideoMs],
  );
  const zona: Intervalo | null =
    sugerencias !== null
      ? { inicio_ms: sugerencias.zona_protegida.inicio_ms, fin_ms: sugerencias.zona_protegida.fin_ms }
      : candidato !== null
        ? { inicio_ms: candidato.nucleo_inicio_ms, fin_ms: candidato.nucleo_fin_ms }
        : null;
  const sinGuardar = borrador !== null && vigente !== null && !mismosLimites(borrador, vigente);

  // --- Edición de límites --------------------------------------------------------------------
  function buscar(ms: number) {
    if (videoRef.current !== null) videoRef.current.currentTime = ms / 1000;
  }

  function aplicar(extremo: "inicio" | "fin", ms: number, origen: OrigenBorrador = { origen: "manual", detalle: null }) {
    if (borrador === null || ventana === null) return;
    const siguiente = moverExtremo(borrador, extremo, ms, ventana.inicio_ms, ventana.fin_ms);
    setBorrador(siguiente);
    setOrigenBorrador(origen);
    setMensaje(null);
    // Durante la vista previa no se mueve el video: se reinicia sola, desde el inicio vigente, al dejar de editar.
    if (!previsualizando) buscar(extremo === "inicio" ? siguiente.inicio_ms : siguiente.fin_ms);
  }

  function instanteDeEvento(evento: { clientX: number }, desplazamientoPx = 0): number | null {
    const pista = pistaRef.current;
    if (pista === null || ventana === null) return null;
    const caja = pista.getBoundingClientRect();
    if (caja.width <= 0) return null;
    return instanteDesdeFraccion((evento.clientX - desplazamientoPx - caja.left) / caja.width, ventana);
  }

  function alPulsarAsa(extremo: "inicio" | "fin", evento: PointerEvent<HTMLDivElement>) {
    evento.stopPropagation();
    evento.currentTarget.setPointerCapture(evento.pointerId);
    // La zona interactiva es más ancha que el asa. Se guarda dónde se agarró para que el asa no salte hacia el puntero.
    const caja = evento.currentTarget.getBoundingClientRect();
    arrastrando.current = { extremo, desplazamientoPx: evento.clientX - (caja.left + caja.width / 2) };
  }

  function alMoverAsa(evento: PointerEvent<HTMLDivElement>) {
    if (arrastrando.current === null) return;
    const ms = instanteDeEvento(evento, arrastrando.current.desplazamientoPx);
    if (ms !== null) aplicar(arrastrando.current.extremo, ms);
  }

  function alSoltarAsa(evento: PointerEvent<HTMLDivElement>) {
    arrastrando.current = null;
    if (evento.currentTarget.hasPointerCapture(evento.pointerId)) {
      evento.currentTarget.releasePointerCapture(evento.pointerId);
    }
  }

  function alTeclearAsa(extremo: "inicio" | "fin", evento: KeyboardEvent<HTMLDivElement>) {
    if (borrador === null) return;
    const paso = evento.shiftKey ? PASO_GRUESO_MS : PASO_FINO_MS;
    const actual = extremo === "inicio" ? borrador.inicio_ms : borrador.fin_ms;
    if (evento.key === "ArrowLeft" || evento.key === "ArrowDown") {
      evento.preventDefault();
      aplicar(extremo, actual - paso);
    } else if (evento.key === "ArrowRight" || evento.key === "ArrowUp") {
      evento.preventDefault();
      aplicar(extremo, actual + paso);
    }
  }

  function alPulsarPista(evento: PointerEvent<HTMLDivElement>) {
    const ms = instanteDeEvento(evento);
    if (ms !== null) buscar(ms);
  }

  // --- Vista previa del fragmento ------------------------------------------------------------
  function previsualizar(desdeMs: number) {
    const reproductor = videoRef.current;
    if (reproductor === null || borrador === null) return;
    reproductor.currentTime = desdeMs / 1000;
    intervaloPrevio.current = { ...borrador };
    setPrevisualizando(true);
    reproductor.play().catch(() => setPrevisualizando(false));
  }

  // Si se cambian los límites durante la vista previa, se reinicia con la selección vigente (tras 250 ms sin cambios).
  const inicioBorrador = borrador?.inicio_ms;
  const finBorrador = borrador?.fin_ms;
  useEffect(() => {
    if (!previsualizando || inicioBorrador === undefined || finBorrador === undefined) return;
    const previo = intervaloPrevio.current;
    if (previo !== null && previo.inicio_ms === inicioBorrador && previo.fin_ms === finBorrador) return;
    const espera = window.setTimeout(() => {
      const reproductor = videoRef.current;
      if (reproductor === null) return;
      intervaloPrevio.current = { inicio_ms: inicioBorrador, fin_ms: finBorrador };
      reproductor.currentTime = inicioBorrador / 1000;
      reproductor.play().catch(() => setPrevisualizando(false));
    }, 250);
    return () => window.clearTimeout(espera);
  }, [previsualizando, inicioBorrador, finBorrador]);

  useEffect(() => {
    if (!previsualizando || borrador === null) return;
    let cuadro = 0;
    const revisar = () => {
      const reproductor = videoRef.current;
      if (reproductor === null) return;
      if (reproductor.currentTime * 1000 >= borrador.fin_ms) {
        reproductor.pause();
        reproductor.currentTime = borrador.fin_ms / 1000;
        setPrevisualizando(false);
        return;
      }
      cuadro = window.requestAnimationFrame(revisar);
    };
    cuadro = window.requestAnimationFrame(revisar);
    return () => window.cancelAnimationFrame(cuadro);
  }, [previsualizando, borrador]);

  // --- Acciones ------------------------------------------------------------------------------
  function aplicarSugerencia(sugerencia: SugerenciaRecorte) {
    if (borrador === null) return;
    const ids = origenBorrador.origen === "sugerencia" && origenBorrador.detalle !== null ? origenBorrador.detalle.split("+") : [];
    const detalle = [...new Set([...ids, sugerencia.id])].join("+").slice(0, MAXIMO_DETALLE);
    aplicar(sugerencia.lado, sugerencia.lado === "inicio" ? sugerencia.inicio_ms : sugerencia.fin_ms, {
      origen: "sugerencia",
      detalle,
    });
  }

  async function guardar() {
    if (borrador === null || ajuste === null) return;
    setError(null);
    setOcupado(true);
    try {
      const nuevo = await guardarAjuste(
        candidatoId,
        borrador.inicio_ms,
        borrador.fin_ms,
        origenBorrador.origen,
        origenBorrador.detalle,
        ajuste.numero,
      );
      setAjuste(nuevo);
      setBorrador({ inicio_ms: nuevo.inicio_ms, fin_ms: nuevo.fin_ms });
      setOrigenBorrador({ origen: "manual", detalle: null });
      setMensaje("Ajuste guardado. El video original no se modificó.");
      setRefrescoFlujo((n) => n + 1);
      await cargarSugerencias();
    } catch (err) {
      setError(mensajeDe(err));
    } finally {
      setOcupado(false);
    }
  }

  async function restaurar() {
    if (ajuste === null) return;
    setError(null);
    setOcupado(true);
    try {
      const nuevo = await restaurarAjuste(candidatoId, ajuste.numero);
      setAjuste(nuevo);
      setBorrador({ inicio_ms: nuevo.inicio_ms, fin_ms: nuevo.fin_ms });
      setOrigenBorrador({ origen: "manual", detalle: null });
      setMensaje("Se restauraron los límites originales. El historial se conserva.");
      setRefrescoFlujo((n) => n + 1);
      await cargarSugerencias();
    } catch (err) {
      setError(mensajeDe(err));
    } finally {
      setOcupado(false);
    }
  }

  function descartarCambios() {
    if (vigente === null) return;
    setBorrador({ ...vigente });
    setOrigenBorrador({ origen: "manual", detalle: null });
    setMensaje(null);
  }

  async function exportar(formato: FormatoExportacion) {
    setError(null);
    setOcupado(true);
    try {
      const resultado = await solicitarExportacion(candidatoId, formato);
      setMensaje(
        resultado.existente
          ? `Ya existía una exportación ${ETIQUETA_FORMATO[formato]} con estos límites; no se creó otra.`
          : `Exportación ${ETIQUETA_FORMATO[formato]} en cola con los límites actuales.`,
      );
      await recargarExportaciones();
      setRefrescoFlujo((n) => n + 1);
    } catch (err) {
      setError(mensajeDe(err));
    } finally {
      setOcupado(false);
    }
  }

  // --- Vista ---------------------------------------------------------------------------------
  const base = `/proyectos/${proyectoId}/videos/${videoId}`;
  const cabecera = (
    <div className="encabezado-revision">
      <h2 id="titulo-editor">Editor de clip{video !== null ? `: ${video.nombre}` : ""}</h2>
      <div className="fila-acciones">
        <Link className="boton secundario pequeno" href={`${base}/revision`}>
          Revisión
        </Link>
        <Link className="boton secundario pequeno" href={`${base}/exportacion`}>
          Exportación y paquete
        </Link>
      </div>
    </div>
  );

  if (error !== null && (candidato === null || ajuste === null)) {
    return (
      <section className="tarjeta" aria-labelledby="titulo-editor">
        {cabecera}
        <p className="mensaje-error" role="alert">{error}</p>
      </section>
    );
  }
  if (video === null || candidato === null || ajuste === null || borrador === null || ventana === null || original === null) {
    return (
      <section className="tarjeta" aria-labelledby="titulo-editor">
        {cabecera}
        <p className="texto-secundario">Cargando el editor…</p>
      </section>
    );
  }

  const aceptado = candidato.estado_revision === "aceptado";
  const cortaZona = zona !== null && entraEnZonaProtegida(borrador, zona);
  const posInicio = porcentajeEnVentana(borrador.inicio_ms, ventana);
  const posFin = porcentajeEnVentana(borrador.fin_ms, ventana);
  const duracionBorrador = borrador.fin_ms - borrador.inicio_ms;

  return (
    <section className="tarjeta" aria-labelledby="titulo-editor">
      {cabecera}
      <FlujoPublicacion videoId={videoId} proyectoId={proyectoId} refresco={refrescoFlujo} compacto />

      {error !== null && <p className="mensaje-error" role="alert">{error}</p>}
      {mensaje !== null && <p className="texto-secundario" role="status">{mensaje}</p>}
      {!aceptado && (
        <p className="texto-secundario" role="status">
          Este candidato está {candidato.estado_revision === "descartado" ? "descartado" : "pendiente de revisión"}. Se
          puede ajustar, pero solo se exporta y se le prepara contenido cuando está aceptado.
        </p>
      )}

      <div className="editor-disposicion">
        <div className="editor-principal">
          <video
            ref={videoRef}
            className="editor-reproductor"
            controls
            preload="metadata"
            src={urlStreamVideo(videoId)}
            aria-label="Video completo. Use la línea de tiempo para ajustar el clip."
            onLoadedMetadata={() => buscar(borrador.inicio_ms)}
            onTimeUpdate={(e) => setCursorMs(Math.round(e.currentTarget.currentTime * 1000))}
            onSeeked={(e) => setCursorMs(Math.round(e.currentTarget.currentTime * 1000))}
            onPause={() => setPrevisualizando(false)}
          />

          <div>
            <div ref={pistaRef} className="editor-pista" onPointerDown={alPulsarPista}>
              <div
                className="editor-pista-original"
                style={{
                  left: `${porcentajeEnVentana(original.inicio_ms, ventana)}%`,
                  width: `${porcentajeEnVentana(original.fin_ms, ventana) - porcentajeEnVentana(original.inicio_ms, ventana)}%`,
                }}
              />
              <div className="editor-pista-seleccion" style={{ left: `${posInicio}%`, width: `${posFin - posInicio}%` }} />
              {zona !== null && (
                <div
                  className="editor-pista-nucleo"
                  style={{
                    left: `${porcentajeEnVentana(zona.inicio_ms, ventana)}%`,
                    width: `${porcentajeEnVentana(zona.fin_ms, ventana) - porcentajeEnVentana(zona.inicio_ms, ventana)}%`,
                  }}
                />
              )}
              <div className="editor-cabezal" style={{ left: `${porcentajeEnVentana(cursorMs, ventana)}%` }} />
              <div
                className="editor-asa editor-asa-inicio"
                role="slider"
                tabIndex={0}
                aria-label="Inicio del clip"
                aria-valuemin={ventana.inicio_ms}
                aria-valuemax={borrador.fin_ms - 1000}
                aria-valuenow={borrador.inicio_ms}
                aria-valuetext={formatearPrecision(borrador.inicio_ms)}
                style={{ left: `${posInicio}%` }}
                onPointerDown={(e) => alPulsarAsa("inicio", e)}
                onPointerMove={alMoverAsa}
                onPointerUp={alSoltarAsa}
                onPointerCancel={alSoltarAsa}
                onKeyDown={(e) => alTeclearAsa("inicio", e)}
              />
              <div
                className="editor-asa editor-asa-fin"
                role="slider"
                tabIndex={0}
                aria-label="Final del clip"
                aria-valuemin={borrador.inicio_ms + 1000}
                aria-valuemax={ventana.fin_ms}
                aria-valuenow={borrador.fin_ms}
                aria-valuetext={formatearPrecision(borrador.fin_ms)}
                style={{ left: `${posFin}%` }}
                onPointerDown={(e) => alPulsarAsa("fin", e)}
                onPointerMove={alMoverAsa}
                onPointerUp={alSoltarAsa}
                onPointerCancel={alSoltarAsa}
                onKeyDown={(e) => alTeclearAsa("fin", e)}
              />
            </div>
            <div className="editor-leyenda">
              <span>{formatearPrecision(ventana.inicio_ms)}</span>
              <span className="editor-leyenda-item"><i className="editor-muestra seleccion" aria-hidden="true" />Clip seleccionado</span>
              <span className="editor-leyenda-item"><i className="editor-muestra zona" aria-hidden="true" />Zona protegida (segundos clave del evento)</span>
              <span className="editor-leyenda-item"><i className="editor-muestra original" aria-hidden="true" />Límites originales</span>
              <span>{formatearPrecision(ventana.fin_ms)}</span>
            </div>
            {contexto?.disponible && contexto.intervalos !== undefined && (
              <BandaContexto
                intervalos={contexto.intervalos}
                inicioMs={ventana.inicio_ms}
                finMs={ventana.fin_ms}
                etiqueta="Contexto visual de la ventana de edición"
                formatear={formatearPrecision}
              />
            )}
            <EstadoContextoVideo
              videoId={videoId}
              estado={contexto?.ultimo ?? null}
              disponible={contexto?.disponible ?? false}
              onRefrescar={refrescarContexto}
            />
          </div>

          <p className="texto-secundario">
            Posición del reproductor: {formatearPrecision(cursorMs)}. Arrastre las asas o enfóquelas y use las flechas
            (±0,1 s; con Mayús ±1 s).
          </p>
        </div>

        <div className="editor-panel">
          <div className="editor-extremo editor-resumen">
            <div className="texto-secundario">Duración del clip</div>
            <div className="editor-tiempo editor-duracion">{formatearDuracion(duracionBorrador)}</div>
            <p className="texto-secundario">
              Original: {formatearPrecision(original.inicio_ms)} a {formatearPrecision(original.fin_ms)} (
              {formatearDuracion(ajuste.original.duracion_ms)})
            </p>
            {sinGuardar && <span className="insignia aviso">Cambios sin guardar</span>}
            {!sinGuardar && ajuste.editado && <span className="insignia ok">Ajuste guardado (versión {ajuste.numero})</span>}
            {!sinGuardar && !ajuste.editado && <span className="insignia neutral">Límites originales</span>}
          </div>

          <div className="editor-acciones">
            <button className="boton" type="button" onClick={() => previsualizar(borrador.inicio_ms)} disabled={previsualizando}>
              Previsualizar fragmento
            </button>
            <button
              className="boton secundario"
              type="button"
              onClick={() => previsualizar(Math.max(borrador.inicio_ms, borrador.fin_ms - 3000))}
              disabled={previsualizando}
            >
              Ver los últimos 3 s
            </button>
            <button className="boton aceptar" type="button" disabled={ocupado || !sinGuardar} onClick={() => void guardar()}>
              Guardar ajuste
            </button>
            <button className="boton secundario" type="button" disabled={ocupado || !sinGuardar} onClick={descartarCambios}>
              Descartar cambios
            </button>
            <button
              className="boton secundario editor-acciones-ancha"
              type="button"
              disabled={ocupado || !ajuste.editado}
              onClick={() => void restaurar()}
            >
              Restaurar límites originales
            </button>
          </div>
          {cortaZona && (
            <p className="mensaje-error" role="status">
              El recorte deja fuera parte de los segundos clave del evento. Revise la vista previa.
            </p>
          )}

          {(["inicio", "fin"] as const).map((extremo) => {
            const valor = extremo === "inicio" ? borrador.inicio_ms : borrador.fin_ms;
            const etiqueta = extremo === "inicio" ? "Inicio" : "Final";
            return (
              <div key={extremo} className="editor-extremo">
                <div className="editor-extremo-cabecera">
                  <span className="texto-secundario">{etiqueta}</span>
                  <span className="editor-tiempo">{formatearPrecision(valor)}</span>
                </div>
                <div className="editor-pasos" role="group" aria-label={`Ajuste fino del ${etiqueta.toLowerCase()}`}>
                  {[-PASO_GRUESO_MS, -PASO_FINO_MS, PASO_FINO_MS, PASO_GRUESO_MS].map((delta) => (
                    <button
                      key={delta}
                      className="boton secundario"
                      type="button"
                      onClick={() => aplicar(extremo, valor + delta)}
                    >
                      {delta > 0 ? "+" : "−"}
                      {Math.abs(delta) === PASO_GRUESO_MS ? "1 s" : "0,1 s"}
                    </button>
                  ))}
                </div>
                <button className="boton secundario pequeno" type="button" onClick={() => aplicar(extremo, cursorMs)}>
                  Marcar {extremo === "inicio" ? "inicio" : "final"} en la posición actual
                </button>
              </div>
            );
          })}


        </div>
      </div>
      <h3 className="titulo-historial">Sugerencias de recorte</h3>
      {errorSugerencias !== null && (
        <p className="texto-secundario">No se pudieron calcular sugerencias: {errorSugerencias}</p>
      )}
      {sugerencias !== null && !sugerencias.senales_de_video_disponibles && (
        <p className="texto-secundario">Faltan señales de video: las sugerencias se calculan solo con audio.</p>
      )}
      {sugerencias !== null && sugerencias.sugerencias.length === 0 && (
        <p className="texto-secundario">Las señales guardadas no sugieren ningún recorte para estos límites.</p>
      )}
      {sugerencias?.sugerencias.map((s) => (
        <div key={s.id} className="editor-sugerencia">
          <strong>{s.titulo}</strong> <span className="insignia neutral">{s.lado === "inicio" ? "Inicio" : "Final"}</span>
          {s.tipo === "contexto" && s.confianza !== undefined && (
            <>
              {" "}
              <span className={`insignia ${s.confianza === "alta" ? "ok" : s.confianza === "media" ? "aviso" : "neutral"}`}>
                Contexto visual · confianza {s.confianza}
              </span>
            </>
          )}
          <p className="texto-secundario">
            {s.motivo} Nuevo {s.lado === "inicio" ? "inicio" : "final"}:{" "}
            {formatearPrecision(s.lado === "inicio" ? s.inicio_ms : s.fin_ms)}. Quita {formatearDuracion(s.ahorro_ms)}.
            {s.entra_en_nucleo && " El corte entra en el núcleo del evento: revise la vista previa antes de guardar."}
          </p>
          <button className="boton secundario pequeno" type="button" onClick={() => aplicarSugerencia(s)}>
            Aplicar en el editor
          </button>
        </div>
      ))}
      {sugerencias?.limitaciones.map((l, indice) => (
        <p key={`${l.id}-${indice}`} className="texto-secundario">{l.motivo}</p>
      ))}
      <p className="texto-secundario">
        Las sugerencias no modifican nada hasta que guarde el ajuste, no cambian la puntuación y no descartan el candidato.
      </p>

      <h3 className="titulo-historial">Exportar este clip</h3>
      {sinGuardar && <p className="texto-secundario">Guarde el ajuste para exportar con estos límites.</p>}
      <div className="tabla-contenedor">
        <table className="tabla">
          <thead>
            <tr>
              <th scope="col">Formato</th>
              <th scope="col">Estado con los límites actuales</th>
              <th scope="col"><span className="sr-only">Acción</span></th>
            </tr>
          </thead>
          <tbody>
            {FORMATOS.map((formato) => {
              const exportacion = exportacionVigente(exportaciones, candidatoId, formato, vigente ?? undefined);
              const bloqueada =
                ocupado || sinGuardar || !aceptado || (exportacion !== null && exportacion.estado !== "fallido" && exportacion.estado !== "cancelado");
              return (
                <tr key={formato}>
                  <td>{ETIQUETA_FORMATO[formato]}</td>
                  <td>
                    {exportacion === null ? (
                      <span className="insignia neutral">Sin exportar con estos límites</span>
                    ) : (
                      <span className={`insignia ${exportacion.estado === "completado" ? "ok" : exportacion.estado === "fallido" ? "error" : "aviso"}`}>
                        {ETIQUETA_ESTADO_EXPORTACION[exportacion.estado]}
                      </span>
                    )}
                  </td>
                  <td>
                    {exportacion?.estado === "completado" ? (
                      <a className="boton secundario pequeno" href={urlDescargaExportacion(exportacion.id)} download>
                        Descargar
                      </a>
                    ) : (
                      <button className="boton secundario pequeno" type="button" disabled={bloqueada} onClick={() => void exportar(formato)}>
                        {exportacion !== null && (exportacion.estado === "fallido" || exportacion.estado === "cancelado") ? "Reintentar" : "Exportar"}
                      </button>
                    )}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <p className="texto-secundario">
        Cada exportación usa los límites guardados. Una exportación anterior con otros límites se conserva. El ZIP con
        todos los clips se arma en la pantalla de exportación.
      </p>

      <div className="fila-acciones">
        <button
          className="boton secundario"
          type="button"
          aria-pressed={contenidoAbierto}
          onClick={() => setContenidoAbierto((abierto) => !abierto)}
        >
          {contenidoAbierto ? "Ocultar contenido" : "Preparar títulos y textos"}
        </button>
      </div>
      {contenidoAbierto && (
        <PanelContenido
          candidatoId={candidatoId}
          etiqueta={formatearPrecision(ajuste.inicio_ms)}
          onCerrar={() => {
            setContenidoAbierto(false);
            setRefrescoFlujo((n) => n + 1);
          }}
          alCambiar={() => setRefrescoFlujo((n) => n + 1)}
        />
      )}

      <details>
        <summary>Historial de ajustes ({ajuste.historial.length})</summary>
        {ajuste.historial.length === 0 ? (
          <p className="texto-secundario">Este clip todavía conserva sus límites originales.</p>
        ) : (
          <ol>
            {ajuste.historial.map((registro) => (
              <li key={registro.id}>
                Ajuste {registro.numero}: {ETIQUETA_ORIGEN[registro.origen]}. {formatearPrecision(registro.inicio_ms)} a{" "}
                {formatearPrecision(registro.fin_ms)} ({formatearDuracion(registro.duracion_ms)}).{" "}
                <span className="texto-secundario">
                  {registro.detalle !== null ? `${registro.detalle}. ` : ""}
                  {registro.creado}
                </span>
              </li>
            ))}
          </ol>
        )}
      </details>

      <details>
        <summary>Datos técnicos del candidato</summary>
        <p className="texto-secundario">
          Puntuación {candidato.puntuacion.toFixed(1)} ({candidato.nivel ?? "sin nivel"}). {candidato.razon} Núcleo del
          evento: {formatearPrecision(candidato.nucleo_inicio_ms)} a {formatearPrecision(candidato.nucleo_fin_ms)}.
        </p>
      </details>
    </section>
  );
}

function mensajeDe(error: unknown): string {
  return error instanceof Error ? error.message : "Error inesperado.";
}
