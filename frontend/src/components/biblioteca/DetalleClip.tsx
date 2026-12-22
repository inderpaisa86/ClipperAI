"use client";

import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";

import { PanelContenido } from "@/components/contenido/PanelContenido";
import { formatearTiempoMs } from "@/components/revision/revision";
import { formatearFecha } from "@/components/videos/formato";
import { obtenerAjuste, type AjusteClip } from "@/lib/api/ajustes";
import { urlMiniaturaVideo } from "@/lib/api/analisis";
import type { ClipBiblioteca } from "@/lib/api/biblioteca";
import { obtenerPreparacion, urlDescargaSubtitulos, type PreparacionClip } from "@/lib/api/contenido";
import { ETIQUETA_CONTEXTO, obtenerContextoCandidato, type ContextoCandidato } from "@/lib/api/contexto";
import { BandaContexto } from "@/components/contexto/BandaContexto";
import { EstadoContextoVideo } from "@/components/contexto/EstadoContextoVideo";
import { urlDescargaExportacion } from "@/lib/api/exportacion";
import { urlDescargaPaquete } from "@/lib/api/paquetes";
import { historialDeRevisiones } from "@/lib/api/revision";
import type { Revision } from "@/lib/api/tipos";
import {
  CLASE_ETAPA,
  CLASE_RECOMENDACION,
  CLASE_REVISION,
  ETIQUETA_RECOMENDACION,
  ETAPAS,
  ETIQUETA_FORMATO_ESTADO,
  ETIQUETA_REVISION,
  detalleEtapa,
  rutasDeClip,
  textoEtapa,
} from "@/lib/biblioteca/estado";
import { formatearDuracion } from "@/lib/editor/tiempo";

type Props = {
  proyectoId: number;
  clip: ClipBiblioteca;
  /** Abre directamente el panel de preparación de publicación. */
  prepararAlAbrir: boolean;
  onCerrar: () => void;
  /** Tras guardar o regenerar contenido, para que la biblioteca vuelva a leer los estados. */
  onCambio: () => void;
};

type Datos = { preparacion: PreparacionClip; ajuste: AjusteClip; revisiones: Revision[]; contexto: ContextoCandidato };

const NOMBRE_PLATAFORMA = { tiktok: "TikTok", youtube_shorts: "YouTube Shorts", instagram_reels: "Instagram Reels" } as const;
const NOMBRE_FORMATO = { original: "Original", vertical_9_16: "Vertical 9:16" } as const;
const ETIQUETA_AJUSTE = { manual: "Manual", sugerencia: "Sugerencia", restaurado: "Restaurado" } as const;

function ExplicacionLista({ titulo, simbolo, textos }: { titulo: string; simbolo: string; textos: string[] }) {
  if (textos.length === 0) return null;
  return (
    <div className="explicacion">
      <h4>{titulo}</h4>
      <ul className="lista-compacta">
        {textos.map((t) => (
          <li key={t}>
            <span aria-hidden="true">{simbolo}</span> {t}
          </li>
        ))}
      </ul>
    </div>
  );
}

/** Vista consolidada de un clip. Lee los endpoints existentes y enlaza al editor y a la preparación de publicación. */
export function DetalleClip({ proyectoId, clip, prepararAlAbrir, onCerrar, onCambio }: Props) {
  const [datos, setDatos] = useState<Datos | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [preparar, setPreparar] = useState(prepararAlAbrir);
  const titulo = useRef<HTMLHeadingElement | null>(null);
  const rutas = rutasDeClip(proyectoId, clip);
  const aceptado = clip.estado_revision === "aceptado";

  const cargar = useCallback(async () => {
    const [preparacion, ajuste, revisiones, contexto] = await Promise.all([
      obtenerPreparacion(clip.id),
      obtenerAjuste(clip.id),
      historialDeRevisiones(clip.id),
      obtenerContextoCandidato(clip.id),
    ]);
    setDatos({ preparacion, ajuste, revisiones, contexto });
  }, [clip.id]);

  // Mientras el análisis de contexto avanza solo se relee el contexto; al terminar, la biblioteca también.
  const refrescarContexto = useCallback(() => {
    obtenerContextoCandidato(clip.id)
      .then((contexto) => {
        setDatos((actual) => (actual === null ? actual : { ...actual, contexto }));
        if (contexto.disponible && contexto.ultimo.estado === "completado") onCambio();
      })
      .catch(() => undefined);
  }, [clip.id, onCambio]);

  useEffect(() => {
    let activo = true;
    Promise.all([
      obtenerPreparacion(clip.id),
      obtenerAjuste(clip.id),
      historialDeRevisiones(clip.id),
      obtenerContextoCandidato(clip.id),
    ])
      .then(([preparacion, ajuste, revisiones, contexto]) => {
        if (activo) setDatos({ preparacion, ajuste, revisiones, contexto });
      })
      .catch((err: unknown) => {
        if (activo) setError(err instanceof Error ? err.message : "No se pudo cargar el clip.");
      });
    return () => {
      activo = false;
    };
  }, [clip.id]);

  useEffect(() => {
    titulo.current?.focus();
    const alPulsar = (evento: KeyboardEvent) => {
      if (evento.key === "Escape") onCerrar();
    };
    window.addEventListener("keydown", alPulsar);
    return () => window.removeEventListener("keydown", alPulsar);
  }, [onCerrar]);

  const p = datos?.preparacion ?? null;

  return (
    <div className="detalle-clip-fondo" onClick={onCerrar}>
      <aside
        className="detalle-clip"
        role="dialog"
        aria-modal="true"
        aria-labelledby="detalle-clip-titulo"
        onClick={(e) => e.stopPropagation()}
      >
        <header className="detalle-clip-cabecera">
          <div>
            <h2 id="detalle-clip-titulo" ref={titulo} tabIndex={-1}>
              Candidato #{clip.id}
            </h2>
            <p className="texto-secundario">
              {clip.video_nombre} · perfil {clip.perfil_id} · puntuación {clip.puntuacion.toFixed(1).replace(".", ",")}
              {clip.nivel ? ` (${clip.nivel})` : ""}
            </p>
          </div>
          <button className="boton secundario pequeno" type="button" onClick={onCerrar}>
            Cerrar
          </button>
        </header>

        <div className="detalle-clip-acciones">
          <Link className="boton" href={rutas.editor}>
            Abrir en el editor
          </Link>
          <button
            className="boton secundario"
            type="button"
            disabled={!aceptado}
            aria-pressed={preparar}
            onClick={() => setPreparar((v) => !v)}
            title={aceptado ? undefined : "Solo los candidatos aceptados tienen contenido."}
          >
            {preparar ? "Ocultar preparación" : "Preparar publicación"}
          </button>
          <Link className="boton secundario" href={rutas.revision}>
            Revisar
          </Link>
          <Link className="boton secundario" href={rutas.exportacion}>
            Exportaciones y ZIP
          </Link>
        </div>

        {preparar && aceptado && (
          <PanelContenido
            candidatoId={clip.id}
            etiqueta={formatearTiempoMs(clip.limites.inicio_ms)}
            onCerrar={() => setPreparar(false)}
            alCambiar={() => {
              onCambio();
              cargar().catch(() => undefined);
            }}
          />
        )}

        {error !== null && <p className="mensaje-error" role="alert">{error}</p>}
        {datos === null && error === null && <p className="texto-secundario">Cargando el detalle…</p>}

        <section className="detalle-seccion" aria-labelledby="det-recomendacion">
          <h3 id="det-recomendacion">Recomendación</h3>
          <p>
            <span className={`insignia ${CLASE_RECOMENDACION[clip.recomendacion.categoria]}`}>
              {ETIQUETA_RECOMENDACION[clip.recomendacion.categoria]}
            </span>{" "}
            <span className="texto-secundario">
              Índice orientativo {clip.recomendacion.indice} · confianza {clip.recomendacion.confianza} (cuánta evidencia
              hay, no si es bueno) · selector {clip.recomendacion.version}
            </span>
          </p>
          <ExplicacionLista titulo="Por qué se recomienda" simbolo="✓" textos={clip.recomendacion.razones} />
          <ExplicacionLista titulo="Qué reduce su calidad" simbolo="⚠" textos={clip.recomendacion.advertencias} />
          <ExplicacionLista titulo="Qué no se pudo comprobar" simbolo="?" textos={clip.recomendacion.falta} />
          <ExplicacionLista titulo="Notas" simbolo="·" textos={clip.recomendacion.notas} />
          <p>
            <strong>Siguiente paso:</strong> {clip.recomendacion.siguiente_paso}
          </p>
        </section>

        <section className="detalle-seccion" aria-labelledby="det-resumen">
          <h3 id="det-resumen">Estado</h3>
          <div className="detalle-resumen">
            <div className="detalle-miniatura">
              {clip.fotograma_ms !== null ? (
                // eslint-disable-next-line @next/next/no-img-element
                <img src={urlMiniaturaVideo(clip.video_id, clip.fotograma_ms)} alt={`Fotograma del candidato ${clip.id}`} />
              ) : (
                <span className="miniatura-vacia">Sin miniatura</span>
              )}
            </div>
            <ul className="lista-estados">
              <li>
                <span className={`insignia ${CLASE_REVISION[clip.estado_revision]}`}>{ETIQUETA_REVISION[clip.estado_revision]}</span>
              </li>
              {ETAPAS.map((etapa) => {
                const detalle = detalleEtapa(clip, etapa.id);
                return (
                  <li key={etapa.id}>
                    <span className={`etapa ${CLASE_ETAPA[clip[etapa.id].estado]}`}>
                      <span className="etapa-punto" aria-hidden="true" />
                      <span className="etapa-nombre">{etapa.nombre}</span>
                      <span className="etapa-valor">{textoEtapa(clip, etapa.id)}</span>
                    </span>
                    {detalle !== null && <span className="texto-secundario"> {detalle}</span>}
                  </li>
                );
              })}
            </ul>
          </div>
        </section>

        <section className="detalle-seccion" aria-labelledby="det-limites">
          <h3 id="det-limites">Límites</h3>
          <dl className="datos-clip">
            <dt>Originales</dt>
            <dd>
              {formatearTiempoMs(clip.limites.original.inicio_ms)} a {formatearTiempoMs(clip.limites.original.fin_ms)} (
              {formatearDuracion(clip.limites.original.duracion_ms)})
            </dd>
            <dt>Vigentes</dt>
            <dd>
              {formatearTiempoMs(clip.limites.inicio_ms)} a {formatearTiempoMs(clip.limites.fin_ms)} (
              {formatearDuracion(clip.limites.duracion_ms)}){clip.limites.editado ? " · ajustados" : " · sin ajustar"}
            </dd>
          </dl>
          {datos !== null && datos.ajuste.historial.length > 0 && (
            <details>
              <summary>Historial de ajustes ({datos.ajuste.historial.length})</summary>
              <ol className="lista-compacta">
                {datos.ajuste.historial.map((a) => (
                  <li key={a.id}>
                    Ajuste {a.numero} · {ETIQUETA_AJUSTE[a.origen]}: {formatearTiempoMs(a.inicio_ms)} a {formatearTiempoMs(a.fin_ms)}{" "}
                    <span className="texto-secundario">{formatearFecha(a.creado)}</span>
                  </li>
                ))}
              </ol>
            </details>
          )}
        </section>

        {datos !== null && (
          <section className="detalle-seccion" aria-labelledby="det-revision">
            <h3 id="det-revision">Revisión</h3>
            {datos.revisiones.length === 0 ? (
              <p className="texto-secundario">Sin decisiones registradas.</p>
            ) : (
              <ol className="lista-compacta">
                {datos.revisiones.map((r) => (
                  <li key={r.id}>
                    {ETIQUETA_REVISION[r.decision]} <span className="texto-secundario">{formatearFecha(r.creado)}</span>
                    {r.comentario ? ` · ${r.comentario}` : ""}
                  </li>
                ))}
              </ol>
            )}
          </section>
        )}

        {p !== null && (
          <>
            <section className="detalle-seccion" aria-labelledby="det-exportaciones">
              <h3 id="det-exportaciones">Exportaciones con los límites vigentes</h3>
              <ul className="lista-compacta">
                {(["original", "vertical_9_16"] as const).map((formato) => {
                  const e = p.exportaciones[formato];
                  return (
                    <li key={formato}>
                      {NOMBRE_FORMATO[formato]}: {ETIQUETA_FORMATO_ESTADO[e.estado === "listo" ? "listo" : e.estado]}
                      {e.detalle !== null && <span className="texto-secundario"> · {e.detalle}</span>}
                      {e.exportacion_id !== null && (
                        <>
                          {" "}
                          <a className="enlace" href={urlDescargaExportacion(e.exportacion_id)} download>
                            Descargar MP4
                          </a>
                        </>
                      )}
                    </li>
                  );
                })}
              </ul>
            </section>

            <section className="detalle-seccion" aria-labelledby="det-contenido">
              <h3 id="det-contenido">Contenido por plataforma</h3>
              {p.contenido === null ? (
                <p className="texto-secundario">Todavía no hay texto guardado para este clip.</p>
              ) : (
                <>
                  <p className="texto-secundario">
                    Versión {p.contenido.numero} · {p.contenido.origen === "manual" ? "escrita a mano" : "generada"}
                    {p.contenido.desactualizado ? " · los datos del clip cambiaron desde que se escribió" : ""}
                  </p>
                  <dl className="datos-clip">
                    <dt>Título</dt>
                    <dd>{p.titulo ?? "—"}</dd>
                    {p.plataformas !== null &&
                      (Object.keys(NOMBRE_PLATAFORMA) as (keyof typeof NOMBRE_PLATAFORMA)[]).map((id) => (
                        <div key={id} className="datos-clip-fila">
                          <dt>{NOMBRE_PLATAFORMA[id]}</dt>
                          <dd>
                            {p.plataformas?.[id].titulo ? <strong>{p.plataformas[id].titulo}. </strong> : null}
                            {p.plataformas?.[id].texto ?? "—"}{" "}
                            <span className="texto-secundario">{p.plataformas?.[id].hashtags.join(" ")}</span>
                          </dd>
                        </div>
                      ))}
                  </dl>
                </>
              )}
            </section>

            <section className="detalle-seccion" aria-labelledby="det-subtitulos">
              <h3 id="det-subtitulos">Subtítulos</h3>
              {p.subtitulos.disponible ? (
                <p>
                  {p.subtitulos.bloques} {p.subtitulos.bloques === 1 ? "bloque" : "bloques"} con los límites vigentes.{" "}
                  <a className="enlace" href={urlDescargaSubtitulos(clip.id)} download>
                    Descargar SRT
                  </a>
                </p>
              ) : (
                <p className="texto-secundario">{p.subtitulos.motivo}</p>
              )}
            </section>
          </>
        )}

        {datos !== null && (
          <section className="detalle-seccion" aria-labelledby="det-contexto">
            <h3 id="det-contexto">Contexto visual</h3>
            {datos.contexto.disponible && datos.contexto.intervalos !== undefined && datos.contexto.predominante !== undefined ? (
              <>
                <p>
                  Predomina <strong>{ETIQUETA_CONTEXTO[datos.contexto.predominante]}</strong> ·{" "}
                  {Math.round((datos.contexto.fraccion_gameplay ?? 0) * 100)} % gameplay ·{" "}
                  <span className="texto-secundario">confianza {datos.contexto.confianza}</span>
                </p>
                <BandaContexto
                  intervalos={datos.contexto.intervalos}
                  inicioMs={clip.limites.inicio_ms}
                  finMs={clip.limites.fin_ms}
                  etiqueta="Contexto visual dentro del clip"
                  formatear={formatearTiempoMs}
                />
                {(datos.contexto.advertencias ?? []).length > 0 && (
                  <ul className="lista-compacta" aria-label="Advertencias de contexto">
                    {datos.contexto.advertencias?.map((a) => (
                      <li key={a.id}>
                        ⚠ {a.texto} <span className="texto-secundario">(confianza {a.confianza})</span>
                      </li>
                    ))}
                  </ul>
                )}
                {(datos.contexto.sugerencias ?? []).length > 0 ? (
                  <ul className="lista-compacta" aria-label="Sugerencias de recorte por contexto">
                    {datos.contexto.sugerencias?.map((s) => (
                      <li key={s.id}>
                        ✂ <strong>{s.titulo}</strong>: nuevo {s.lado === "inicio" ? "inicio" : "final"}{" "}
                        {formatearTiempoMs(s.lado === "inicio" ? s.inicio_ms : s.fin_ms)}{" "}
                        <span className="texto-secundario">(confianza {s.confianza})</span>
                      </li>
                    ))}
                    <li className="texto-secundario">
                      Las sugerencias no se aplican solas.{" "}
                      <Link className="enlace" href={rutas.editor}>
                        Ábralas en el editor
                      </Link>{" "}
                      para aplicarlas o ignorarlas.
                    </li>
                  </ul>
                ) : (
                  (datos.contexto.sin_sugerencia ?? []).map((m) => (
                    <p key={m} className="texto-secundario">{m}</p>
                  ))
                )}
              </>
            ) : null}
            <EstadoContextoVideo
              videoId={clip.video_id}
              estado={datos.contexto.ultimo}
              disponible={datos.contexto.disponible}
              onRefrescar={refrescarContexto}
            />
          </section>
        )}

        <section className="detalle-seccion" aria-labelledby="det-paquete">
          <h3 id="det-paquete">Paquete de publicación</h3>
          {clip.paquete.estado === "completado" && clip.paquete.paquete_id !== null ? (
            <p>
              Incluido en el ZIP del {formatearFecha(clip.paquete.creado ?? "")} con sus límites vigentes.{" "}
              <a className="enlace" href={urlDescargaPaquete(clip.paquete.paquete_id)} download>
                Descargar ZIP
              </a>
            </p>
          ) : (
            <p className="texto-secundario">
              {clip.paquete.detalle ?? "Este clip no está en ningún ZIP con sus límites vigentes."} El paquete se crea en{" "}
              <Link className="enlace" href={rutas.exportacion}>
                la pantalla de exportación
              </Link>
              .
            </p>
          )}
        </section>
      </aside>
    </div>
  );
}
