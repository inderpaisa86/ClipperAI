"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useMemo, useState } from "react";

import { SelectorVideo } from "@/components/comun/SelectorVideo";
import { PanelContenido } from "@/components/contenido/PanelContenido";
import { FlujoPublicacion } from "@/components/flujo/FlujoPublicacion";
import { formatearTiempoMs } from "@/components/revision/revision";
import { urlMiniaturaVideo } from "@/lib/api/analisis";
import { obtenerBiblioteca, type ClipBiblioteca, type RespuestaBiblioteca } from "@/lib/api/biblioteca";
import { obtenerVideo } from "@/lib/api/videos";
import type { Video } from "@/lib/api/tipos";
import { formatearDuracion } from "@/lib/editor/tiempo";
import { guardarUltimoVideo } from "@/lib/navegacion/ultimoVideo";

/** Máximo que admite el backend por página de biblioteca. */
const TAMANO_CLIPS = 100;

type Props = {
  proyectoId: number;
  videoId: number;
  /** Clip que se abre al entrar, si viene en la URL. */
  clipInicial: number | null;
};

function estadoContenido(clip: ClipBiblioteca): { texto: string; clase: string; listo: boolean } {
  const c = clip.contenido;
  if (c.estado === "completado") {
    const origen = c.origen === "manual" ? "editado a mano" : "generado";
    return { texto: `Listo · versión ${c.version ?? 1}, ${origen}`, clase: "ok", listo: true };
  }
  if (c.estado === "atencion") return { texto: "Revisar", clase: "aviso", listo: false };
  return { texto: "Sin preparar", clase: "neutral", listo: false };
}

/**
 * Preparación de textos de publicación de los clips aceptados de un video, en una sola pantalla: la lista a la
 * izquierda y el editor del clip elegido a la derecha. Reutiliza PanelContenido sin cambiar su lógica.
 */
export function PantallaContenido({ proyectoId, videoId, clipInicial }: Props) {
  const router = useRouter();
  const [video, setVideo] = useState<Video | null>(null);
  const [biblioteca, setBiblioteca] = useState<RespuestaBiblioteca | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [elegido, setElegido] = useState<number | null>(clipInicial);
  const [version, setVersion] = useState(0);

  const cargar = useCallback(
    (signal?: AbortSignal) =>
      obtenerBiblioteca(
        proyectoId,
        { revision: "aceptado", recomendacion: null, banderas: [], videoId, perfil: null, buscar: "", orden: "id", descendente: false, pagina: 1, tamano: TAMANO_CLIPS },
        signal,
      ).then((r) => {
        setBiblioteca(r);
        setError(null);
      }),
    [proyectoId, videoId],
  );

  useEffect(() => {
    const control = new AbortController();
    Promise.all([obtenerVideo(videoId), cargar(control.signal)])
      .then(([v]) => setVideo(v))
      .catch((e: unknown) => {
        if (!control.signal.aborted) setError(e instanceof Error ? e.message : "No se pudieron leer los clips.");
      });
    return () => control.abort();
  }, [videoId, cargar]);

  const cargado = video !== null;
  useEffect(() => {
    if (cargado) guardarUltimoVideo({ proyectoId, videoId });
  }, [cargado, proyectoId, videoId]);

  const clips = useMemo(() => biblioteca?.clips ?? [], [biblioteca]);
  const listos = clips.filter((c) => estadoContenido(c).listo).length;
  // Sin elección, se abre el primer clip sin preparar (o el primero de la lista).
  const actualId = elegido !== null && clips.some((c) => c.id === elegido) ? elegido : (clips.find((c) => !estadoContenido(c).listo) ?? clips[0])?.id ?? null;
  const actual = clips.find((c) => c.id === actualId) ?? null;

  function elegir(id: number) {
    setElegido(id);
    router.replace(`/contenido?proyecto=${proyectoId}&video=${videoId}&clip=${id}`, { scroll: false });
  }

  const siguientePendiente = clips.find((c) => c.id !== actualId && !estadoContenido(c).listo) ?? null;

  return (
    <div className="modulo">
      <header className="modulo-cabecera">
        <div>
          <p className="modulo-etiqueta">Contenido</p>
          <h1 className="modulo-titulo" title={video?.nombre}>{video?.nombre ?? "Contenido de publicación"}</h1>
        </div>
        <SelectorVideo modulo="contenido" proyectoId={proyectoId} videoId={videoId} />
      </header>

      <FlujoPublicacion videoId={videoId} proyectoId={proyectoId} compacto refresco={version} />

      <p className="contenido-intro">
        Prepare lo que se publica con cada clip: <strong>título, descripción y hashtags</strong> para TikTok, YouTube Shorts e
        Instagram Reels, y los <strong>subtítulos</strong> si el clip tiene voz. Pulse <em>Generar contenido</em> para un
        borrador, corríjalo y guárdelo. Lo guardado entra en el paquete ZIP.
      </p>

      {error !== null && <p className="mensaje-error" role="alert">{error}</p>}
      {biblioteca === null && error === null && <p className="texto-secundario">Cargando clips…</p>}

      {biblioteca !== null && clips.length === 0 && (
        <div className="vacio-modulo" role="status">
          <h2>No hay clips aceptados</h2>
          <p>El contenido se prepara para los clips aceptados. Revise los candidatos del video y acepte los que quiera publicar.</p>
          <div className="fila-acciones">
            <Link className="boton" href={`/proyectos/${proyectoId}/videos/${videoId}/revision`}>Revisar candidatos</Link>
            <Link className="boton secundario" href={`/analisis?proyecto=${proyectoId}&video=${videoId}`}>Ver análisis</Link>
          </div>
        </div>
      )}

      {clips.length > 0 && (
        <div className="contenido-espacio">
          <aside className="modulo-bloque contenido-lista" aria-labelledby="t-contenido-clips">
            <div className="modulo-bloque-cabecera">
              <h2 id="t-contenido-clips" className="modulo-subtitulo">Clips aceptados</h2>
              <span className={`insignia ${listos === clips.length ? "ok" : "neutral"}`}>{listos} de {clips.length} listos</span>
            </div>
            <div className="contenido-progreso" aria-hidden="true">
              <span style={{ width: `${(listos / clips.length) * 100}%` }} />
            </div>
            <ul>
              {clips.map((clip) => {
                const estado = estadoContenido(clip);
                return (
                  <li key={clip.id}>
                    <button
                      type="button"
                      className="contenido-clip"
                      aria-current={clip.id === actualId ? "true" : undefined}
                      onClick={() => elegir(clip.id)}
                    >
                      <span className="contenido-clip-miniatura">
                        {clip.fotograma_ms !== null ? (
                          // Fotograma del análisis ya guardado.
                          // eslint-disable-next-line @next/next/no-img-element
                          <img src={urlMiniaturaVideo(clip.video_id, clip.fotograma_ms)} alt="" loading="lazy" decoding="async" />
                        ) : (
                          <span className="miniatura-vacia">—</span>
                        )}
                      </span>
                      <span className="contenido-clip-datos">
                        <strong>#{clip.id}</strong>
                        <span className="texto-secundario">
                          {formatearTiempoMs(clip.limites.inicio_ms)} · {formatearDuracion(clip.limites.duracion_ms)}
                        </span>
                        <span className={`insignia ${estado.clase}`}>{estado.texto}</span>
                        {clip.subtitulos.estado === "completado" && <span className="texto-secundario">Con subtítulos</span>}
                      </span>
                    </button>
                  </li>
                );
              })}
            </ul>
            {biblioteca !== null && biblioteca.total > clips.length && (
              <p className="texto-secundario">Se muestran {clips.length} de {biblioteca.total} clips.</p>
            )}
          </aside>

          <div className="contenido-editor">
            {actual !== null ? (
              <>
                <PanelContenido
                  key={actual.id}
                  candidatoId={actual.id}
                  etiqueta={`#${actual.id} · ${formatearTiempoMs(actual.limites.inicio_ms)}`}
                  onCerrar={() => setElegido(null)}
                  alCambiar={() => {
                    setVersion((n) => n + 1);
                    void cargar().catch(() => undefined);
                  }}
                />
                <div className="fila-acciones contenido-pie">
                  {listos === clips.length ? (
                    <Link className="boton" href={`/exportacion?proyecto=${proyectoId}&video=${videoId}`}>
                      Todo listo: ir a exportación
                    </Link>
                  ) : (
                    siguientePendiente !== null && (
                      <button type="button" className="boton secundario" onClick={() => elegir(siguientePendiente.id)}>
                        Siguiente clip sin preparar: #{siguientePendiente.id}
                      </button>
                    )
                  )}
                </div>
              </>
            ) : (
              <p className="texto-secundario">Elija un clip de la lista.</p>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
