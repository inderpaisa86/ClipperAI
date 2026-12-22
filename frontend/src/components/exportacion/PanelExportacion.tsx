"use client";

import Link from "next/link";
import { useCallback, useEffect, useMemo, useState } from "react";

import { PanelContenido } from "@/components/contenido/PanelContenido";
import { SelectorVideo } from "@/components/comun/SelectorVideo";
import { HistorialExportaciones } from "@/components/exportacion/HistorialExportaciones";
import { PaquetePublicacion } from "@/components/exportacion/PaquetePublicacion";
import { FlujoPublicacion } from "@/components/flujo/FlujoPublicacion";
import { formatearTiempoMs } from "@/components/revision/revision";
import { formatearBytes, formatearFps, formatearResolucion } from "@/components/videos/formato";
import { urlMiniaturaVideo } from "@/lib/api/analisis";
import { obtenerBiblioteca, type ClipBiblioteca, type RespuestaBiblioteca } from "@/lib/api/biblioteca";
import { listarExportaciones, solicitarExportacion, solicitarLoteExportacion, urlDescargaExportacion } from "@/lib/api/exportacion";
import { listarPaquetes } from "@/lib/api/paquetes";
import type { Exportacion, FormatoExportacion, Paquete, Video } from "@/lib/api/tipos";
import { obtenerVideo } from "@/lib/api/videos";
import { CLASE_REVISION, ETIQUETA_REVISION, rutasDeClip, textoEtapa } from "@/lib/biblioteca/estado";
import { formatearDuracion } from "@/lib/editor/tiempo";
import {
  ETIQUETA_ESTADO_EXPORTACION,
  ETIQUETA_FORMATO,
  exportacionVigente,
  hayExportacionesEnCurso,
} from "@/lib/exportacion/estado";
import { FORMATOS, resumirExportaciones } from "@/lib/exportacion/resumen";
import { guardarUltimoVideo } from "@/lib/navegacion/ultimoVideo";

/** Intervalo de consulta del estado de las exportaciones (D-010). */
const INTERVALO_MS = 2000;
/** Máximo que admite el backend por página de biblioteca. */
const TAMANO_CLIPS = 100;

type Props = {
  proyectoId: number;
  videoId: number;
};

type Lote = FormatoExportacion | "ambos";

function mensajeDe(error: unknown): string {
  return error instanceof Error ? error.message : "Error inesperado.";
}

function claseEstado(estado: Exportacion["estado"]): string {
  if (estado === "completado") return "ok";
  if (estado === "fallido") return "error";
  if (estado === "procesando" || estado === "en_cola") return "aviso";
  return "neutral";
}

export function PanelExportacion({ proyectoId, videoId }: Props) {
  const [video, setVideo] = useState<Video | null>(null);
  const [biblioteca, setBiblioteca] = useState<RespuestaBiblioteca | null>(null);
  const [exportaciones, setExportaciones] = useState<Exportacion[]>([]);
  const [paquetes, setPaquetes] = useState<Paquete[]>([]);
  const [lote, setLote] = useState<Lote>("original");
  const [seleccion, setSeleccion] = useState<Set<number>>(new Set());
  const [error, setError] = useState<string | null>(null);
  const [mensaje, setMensaje] = useState<string | null>(null);
  const [enviando, setEnviando] = useState(false);
  const [contenidoAbierto, setContenidoAbierto] = useState<ClipBiblioteca | null>(null);

  // --- Carga inicial: video y clips aceptados (los únicos exportables) -----------------------------
  useEffect(() => {
    const control = new AbortController();
    Promise.all([
      obtenerVideo(videoId),
      obtenerBiblioteca(
        proyectoId,
        {
          revision: "aceptado",
          recomendacion: null,
          banderas: [],
          videoId,
          perfil: null,
          buscar: "",
          orden: "id",
          descendente: false,
          pagina: 1,
          tamano: TAMANO_CLIPS,
        },
        control.signal,
      ),
    ])
      .then(([datosVideo, datosBiblioteca]) => {
        setVideo(datosVideo);
        setBiblioteca(datosBiblioteca);
      })
      .catch((err: unknown) => {
        if (!control.signal.aborted) setError(mensajeDe(err));
      });
    return () => control.abort();
  }, [proyectoId, videoId]);

  const cargado = video !== null;
  useEffect(() => {
    if (cargado) guardarUltimoVideo({ proyectoId, videoId });
  }, [cargado, proyectoId, videoId]);

  // --- Exportaciones y paquetes del video, con consulta mientras haya trabajos en curso ------------
  const recargar = useCallback(async () => {
    const [lista, listaPaquetes] = await Promise.all([listarExportaciones(videoId), listarPaquetes(videoId)]);
    setExportaciones(lista);
    setPaquetes(listaPaquetes);
  }, [videoId]);

  useEffect(() => {
    let activo = true;
    Promise.all([listarExportaciones(videoId), listarPaquetes(videoId)])
      .then(([lista, listaPaquetes]) => {
        if (!activo) return;
        setExportaciones(lista);
        setPaquetes(listaPaquetes);
      })
      .catch((err: unknown) => {
        if (activo) setError(mensajeDe(err));
      });
    return () => {
      activo = false;
    };
  }, [videoId]);

  const alCambiarPaquetes = useCallback(() => {
    recargar().catch(() => undefined);
  }, [recargar]);

  const enCurso = hayExportacionesEnCurso(exportaciones);
  useEffect(() => {
    if (!enCurso) return;
    const temporizador = window.setInterval(() => {
      recargar().catch(() => undefined);
    }, INTERVALO_MS);
    return () => window.clearInterval(temporizador);
  }, [enCurso, recargar]);

  // --- Acciones (las mismas llamadas que ya existían) -------------------------------------------
  async function exportarUno(clip: ClipBiblioteca, formato: FormatoExportacion) {
    setError(null);
    setMensaje(null);
    setEnviando(true);
    try {
      const exportacion = await solicitarExportacion(clip.id, formato);
      setMensaje(
        exportacion.existente
          ? `El clip #${clip.id} ya tenía esta exportación (${ETIQUETA_FORMATO[formato]}); no se creó otra.`
          : `Exportación ${ETIQUETA_FORMATO[formato]} en cola para el clip #${clip.id}.`,
      );
      await recargar();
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
      const formatos: FormatoExportacion[] = lote === "ambos" ? [...FORMATOS] : [lote];
      let nuevas = 0;
      let existentes = 0;
      for (const formato of formatos) {
        const filas = await solicitarLoteExportacion([...seleccion], formato);
        nuevas += filas.filter((f) => !f.existente).length;
        existentes += filas.filter((f) => f.existente).length;
      }
      setMensaje(`${nuevas} exportaciones nuevas en cola. ${existentes} ya existían y no se repitieron.`);
      setSeleccion(new Set());
      await recargar();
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

  const clips = useMemo(() => biblioteca?.clips ?? [], [biblioteca]);
  const resumen = useMemo(() => resumirExportaciones(exportaciones, paquetes), [exportaciones, paquetes]);
  const completadasPorFormato = (formato: FormatoExportacion) => exportaciones.filter((e) => e.formato === formato && e.estado === "completado");

  return (
    <div className="modulo">
      <header className="modulo-cabecera">
        <div>
          <p className="modulo-etiqueta">Exportación</p>
          <h1 className="modulo-titulo" title={video?.nombre}>{video?.nombre ?? "Exportación de clips"}</h1>
        </div>
        <SelectorVideo modulo="exportacion" proyectoId={proyectoId} videoId={videoId} />
      </header>

      <FlujoPublicacion videoId={videoId} compacto refresco={resumen.completadas + resumen.paquetes} />

      {error !== null && <p className="mensaje-error" role="alert">{error}</p>}
      {mensaje !== null && <p className="texto-secundario" role="status">{mensaje}</p>}

      {/* A. Resumen */}
      <section className="modulo-bloque" aria-labelledby="t-exp-resumen">
        <h2 id="t-exp-resumen" className="modulo-subtitulo">Resumen</h2>
        <dl className="ficha ficha-exportacion">
          <div><dt>Clips seleccionados</dt><dd>{biblioteca === null ? "…" : biblioteca.total}</dd></div>
          <div><dt>Exportaciones realizadas</dt><dd>{resumen.completadas}</dd></div>
          <div><dt>Pendientes</dt><dd>{resumen.pendientes}</dd></div>
          <div>
            <dt>Con error</dt>
            <dd className={resumen.conError > 0 ? "cifra-error" : undefined} title="Intentos fallidos que todavía no tienen una repetición con los mismos límites y formato.">
              {resumen.conError}
            </dd>
          </div>
          <div><dt>Paquetes generados</dt><dd>{resumen.paquetes}</dd></div>
          <div>
            <dt>Espacio ocupado</dt>
            <dd title="Suma del tamaño de los archivos de las exportaciones y los ZIP completados, incluido el histórico.">
              {formatearBytes(resumen.bytesClips + resumen.bytesPaquetes)}
            </dd>
          </div>
        </dl>
        {resumen.bytesPaquetes > 0 && (
          <p className="texto-secundario">
            {formatearBytes(resumen.bytesClips)} en clips y {formatearBytes(resumen.bytesPaquetes)} en paquetes ZIP.
          </p>
        )}
      </section>

      {/* C. Formatos */}
      <section className="modulo-bloque" aria-labelledby="t-exp-formatos">
        <h2 id="t-exp-formatos" className="modulo-subtitulo">Formatos</h2>
        <div className="formatos">
          <article className="formato">
            <h3>{ETIQUETA_FORMATO.original}</h3>
            <p>Resolución y proporción de la fuente{video !== null ? `: ${formatearResolucion(video.ancho, video.alto)}, ${formatearFps(video.fps)}` : ""}.</p>
            <p className="texto-secundario">MP4 con H.264 (CRF 18) y AAC. {formatoReal(completadasPorFormato("original"))}</p>
          </article>
          <article className="formato">
            <h3>{ETIQUETA_FORMATO.vertical_9_16}</h3>
            <p>1080 × 1920 para Shorts, Reels o TikTok.</p>
            <p className="texto-secundario">El clip completo, centrado sobre su propio fondo desenfocado. Mismo códec que el original. {formatoReal(completadasPorFormato("vertical_9_16"))}</p>
          </article>
        </div>
      </section>

      {/* B + D. Clips y acciones */}
      <section className="modulo-bloque" aria-labelledby="t-exp-clips">
        <div className="modulo-bloque-cabecera">
          <h2 id="t-exp-clips" className="modulo-subtitulo">Clips para exportar</h2>
          <p className="texto-secundario">Cada clip usa los límites vigentes: los originales o los que ajustó en el editor. El video original no se modifica.</p>
        </div>

        {biblioteca === null && error === null && <p className="texto-secundario">Cargando clips…</p>}

        {biblioteca !== null && clips.length === 0 && (
          <div className="vacio-modulo" role="status">
            <h3>No hay clips aceptados</h3>
            <p>Solo los candidatos aceptados se pueden exportar. Revise los candidatos del video y acepte los que quiera publicar.</p>
            <div className="fila-acciones">
              <Link className="boton" href={`/proyectos/${proyectoId}/videos/${videoId}/revision`}>Revisar candidatos</Link>
              <Link className="boton secundario" href={`/analisis?proyecto=${proyectoId}&video=${videoId}`}>Ver análisis</Link>
            </div>
          </div>
        )}

        {biblioteca !== null && clips.length > 0 && (
          <>
            <div className="barra-lote">
              <div className="segmentado" role="group" aria-label="Formato de la exportación en lote">
                <button type="button" aria-pressed={lote === "original"} onClick={() => setLote("original")}>Original</button>
                <button type="button" aria-pressed={lote === "vertical_9_16"} onClick={() => setLote("vertical_9_16")}>Vertical 9:16</button>
                <button type="button" aria-pressed={lote === "ambos"} onClick={() => setLote("ambos")}>Ambos</button>
              </div>
              <button className="boton" type="button" disabled={enviando || seleccion.size === 0} onClick={() => void exportarSeleccion()}>
                Exportar seleccionados ({seleccion.size})
              </button>
              <button className="boton secundario pequeno" type="button" disabled={enviando} onClick={() => setSeleccion(seleccion.size === clips.length ? new Set() : new Set(clips.map((c) => c.id)))}>
                {seleccion.size === clips.length ? "Quitar la selección" : "Seleccionar todos"}
              </button>
            </div>

            <ul className="clips-exportables">
              {clips.map((clip) => {
                const rutas = rutasDeClip(proyectoId, clip);
                return (
                  <li key={clip.id} className="clip-exportable" data-marcado={seleccion.has(clip.id) ? "true" : undefined}>
                    <label className="clip-marca">
                      <input
                        type="checkbox"
                        aria-label={`Seleccionar el clip #${clip.id}`}
                        checked={seleccion.has(clip.id)}
                        onChange={() => alternar(clip.id)}
                        disabled={enviando}
                      />
                    </label>
                    <div className="candidato-miniatura">
                      {clip.fotograma_ms !== null ? (
                        // Fotograma del análisis ya guardado: no se abre el video para generar la miniatura.
                        // eslint-disable-next-line @next/next/no-img-element
                        <img src={urlMiniaturaVideo(clip.video_id, clip.fotograma_ms)} alt="" loading="lazy" decoding="async" />
                      ) : (
                        <span className="miniatura-vacia">Sin miniatura</span>
                      )}
                    </div>
                    <div className="clip-datos">
                      <div className="candidato-linea">
                        <strong>#{clip.id}</strong>
                        <span className={`insignia ${CLASE_REVISION[clip.estado_revision]}`}>{ETIQUETA_REVISION[clip.estado_revision]}</span>
                        {clip.limites.editado && <span className="insignia acento">Editado</span>}
                      </div>
                      <span className="texto-secundario">
                        {formatearTiempoMs(clip.limites.inicio_ms)}–{formatearTiempoMs(clip.limites.fin_ms)} · {formatearDuracion(clip.limites.duracion_ms)}
                      </span>
                      <span className="texto-secundario" title={clip.contenido.detalle ?? undefined}>
                        Contenido: {textoEtapa(clip, "contenido")}
                      </span>
                    </div>
                    <div className="clip-formatos">
                      {FORMATOS.map((formato) => {
                        const vigente = exportacionVigente(exportaciones, clip.id, formato, clip.limites);
                        const otrosLimites = vigente === null && clip.exportacion.formatos[formato] === "otros_limites";
                        const reintento = vigente !== null && (vigente.estado === "fallido" || vigente.estado === "cancelado");
                        return (
                          <div key={formato} className="clip-formato">
                            <span className="clip-formato-nombre">{ETIQUETA_FORMATO[formato]}</span>
                            {vigente === null ? (
                              <span className={`insignia ${otrosLimites ? "aviso" : "neutral"}`}>{otrosLimites ? "Otros límites" : "Sin exportar"}</span>
                            ) : (
                              <span className={`insignia ${claseEstado(vigente.estado)}`}>
                                {ETIQUETA_ESTADO_EXPORTACION[vigente.estado]}
                                {vigente.estado === "procesando" ? ` ${vigente.progreso} %` : ""}
                              </span>
                            )}
                            {vigente?.estado === "completado" ? (
                              <a className="boton secundario pequeno" href={urlDescargaExportacion(vigente.id)} download>Descargar</a>
                            ) : (
                              <button
                                className="boton secundario pequeno"
                                type="button"
                                disabled={enviando || (vigente !== null && !reintento)}
                                onClick={() => void exportarUno(clip, formato)}
                              >
                                {reintento ? "Reintentar" : "Exportar"}
                              </button>
                            )}
                            {reintento && vigente.error !== null && <span className="mensaje-error clip-formato-error">{vigente.error}</span>}
                          </div>
                        );
                      })}
                    </div>
                    <div className="candidato-acciones">
                      <Link className="boton secundario pequeno" href={rutas.editor}>Editar</Link>
                      <button
                        className="boton secundario pequeno"
                        type="button"
                        aria-pressed={contenidoAbierto?.id === clip.id}
                        onClick={() => setContenidoAbierto((actual) => (actual?.id === clip.id ? null : clip))}
                      >
                        Contenido
                      </button>
                    </div>
                  </li>
                );
              })}
            </ul>
            {biblioteca.total > clips.length && (
              <p className="texto-secundario">
                Se muestran {clips.length} de {biblioteca.total} clips aceptados. El resto está en la{" "}
                <Link href={`/biblioteca?proyecto=${proyectoId}&video=${videoId}`}>biblioteca de clips</Link>.
              </p>
            )}

            {contenidoAbierto !== null && (
              <PanelContenido
                key={contenidoAbierto.id}
                candidatoId={contenidoAbierto.id}
                etiqueta={formatearTiempoMs(contenidoAbierto.limites.inicio_ms)}
                onCerrar={() => setContenidoAbierto(null)}
              />
            )}
          </>
        )}
      </section>

      {/* D. Paquetes ZIP */}
      <section className="modulo-bloque" aria-label="Paquetes de publicación">
        <PaquetePublicacion videoId={videoId} seleccion={[...seleccion]} exportaciones={exportaciones} onCambio={alCambiarPaquetes} />
      </section>

      {/* F. Historial */}
      <section className="modulo-bloque" aria-labelledby="t-exp-historial">
        <h2 id="t-exp-historial" className="modulo-subtitulo">Historial de exportaciones</h2>
        <HistorialExportaciones exportaciones={exportaciones} paquetes={paquetes} />
      </section>

      <nav className="modulo-acciones" aria-label="Otras pantallas">
        <div className="fila-acciones">
          <Link className="boton secundario" href={`/analisis?proyecto=${proyectoId}&video=${videoId}`}>Ver análisis</Link>
          <Link className="boton secundario" href={`/biblioteca?proyecto=${proyectoId}&video=${videoId}`}>Biblioteca de clips</Link>
          <Link className="boton secundario" href={`/proyectos/${proyectoId}/videos/${videoId}/revision`}>Revisar candidatos</Link>
          <Link className="boton secundario" href={`/proyectos/${proyectoId}`}>Volver al proyecto</Link>
        </div>
      </nav>
    </div>
  );
}

/** Lo que muestran las exportaciones ya terminadas de un formato: resolución, fps y tamaño medio reales. */
function formatoReal(completadas: readonly Exportacion[]): string {
  if (completadas.length === 0) return "Todavía no hay exportaciones terminadas.";
  const ultima = completadas.reduce((a, b) => (b.id > a.id ? b : a));
  const medidas = ultima.ancho !== null && ultima.alto !== null ? `${ultima.ancho} × ${ultima.alto}` : null;
  const fps = ultima.fps !== null ? `${ultima.fps.toLocaleString("es", { maximumFractionDigits: 2 })} fps` : null;
  const bytes = completadas.reduce((s, e) => s + (e.archivo_bytes ?? 0), 0);
  const medio = completadas.length > 0 ? formatearBytes(bytes / completadas.length) : null;
  return `Última exportación real: ${[medidas, fps].filter(Boolean).join(", ") || "sin datos"}. ${completadas.length} terminadas, ${medio} de media.`;
}
