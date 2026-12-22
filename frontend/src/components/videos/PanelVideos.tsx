"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { IconoClip, IconoEstrella, IconoOnda } from "@/components/Iconos";
import { listarFotogramasVideo, urlMiniaturaVideo } from "@/lib/api/analisis";
import { listarAnalisis } from "@/lib/api/inicio";
import { listarGeneraciones } from "@/lib/api/revision";
import type { Analisis, Generacion, Video } from "@/lib/api/tipos";
import { eliminarVideo, listarVideos } from "@/lib/api/videos";
import { analisisCompleto, candidatosDeVideo, generacionRevisable } from "@/lib/inicio/resumen";
import { fotogramaMasCercano } from "@/lib/media/miniaturas";

import { DetalleVideo } from "./DetalleVideo";
import { ImportarVideo } from "./ImportarVideo";
import { formatearDuracion, formatearResolucion } from "./formato";

type Props = {
  proyectoId: number;
  /** Se llama al importar o eliminar un video, para que otras secciones de la página se actualicen. */
  onCambio?: () => void;
};

type Datos = {
  analisis: Analisis[] | null;
  generaciones: Generacion[] | null;
  miniatura: string | null;
};

export function PanelVideos({ proyectoId, onCambio }: Props) {
  const [videos, setVideos] = useState<Video[] | null>(null);
  const [datos, setDatos] = useState<Record<number, Datos>>({});
  const [seleccionadoId, setSeleccionadoId] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let activo = true;
    listarVideos(proyectoId)
      .then((lista) => {
        if (activo) setVideos(lista);
      })
      .catch((err: unknown) => {
        if (activo) setError(mensajeDe(err));
      });
    return () => {
      activo = false;
    };
  }, [proyectoId]);

  // Datos de cada tarjeta: análisis, generaciones y una miniatura. Cada consulta falla por separado.
  useEffect(() => {
    if (videos === null) return;
    let activo = true;
    Promise.all(
      videos.map(async (video): Promise<[number, Datos]> => {
        const [analisis, generaciones, fotogramas] = await Promise.allSettled([
          listarAnalisis(video.id),
          listarGeneraciones(video.id),
          listarFotogramasVideo(video.id),
        ]);
        const duracionMs = (video.duracion_segundos ?? 0) * 1000;
        const tiempo =
          fotogramas.status === "fulfilled"
            ? fotogramaMasCercano(fotogramas.value.map((f) => f.tiempo_ms), duracionMs / 2)
            : null;
        return [
          video.id,
          {
            analisis: analisis.status === "fulfilled" ? analisis.value : null,
            generaciones: generaciones.status === "fulfilled" ? generaciones.value : null,
            miniatura: tiempo === null ? null : urlMiniaturaVideo(video.id, tiempo),
          },
        ];
      }),
    ).then((pares) => {
      if (!activo) return;
      setDatos(Object.fromEntries(pares));
    });
    return () => {
      activo = false;
    };
  }, [videos]);

  function alImportar(video: Video) {
    setVideos((actuales) => [...(actuales ?? []), video]);
    setSeleccionadoId(video.id);
    onCambio?.();
  }

  async function alEliminar(video: Video) {
    setError(null);
    try {
      await eliminarVideo(video.id);
      setVideos((actuales) => (actuales ?? []).filter((v) => v.id !== video.id));
      setSeleccionadoId((actual) => (actual === video.id ? null : actual));
      onCambio?.();
    } catch (err) {
      setError(mensajeDe(err));
    }
  }

  const seleccionado = videos?.find((video) => video.id === seleccionadoId) ?? null;

  return (
    <section className="seccion-videos" aria-labelledby="titulo-videos">
      <div className="videos-cabecera">
        <h2 id="titulo-videos">Videos</h2>
        <ImportarVideo
          proyectoId={proyectoId}
          onImportado={alImportar}
          onError={(mensaje) => setError(mensaje === "" ? null : mensaje)}
        />
      </div>

      {error !== null && <p className="mensaje-error" role="alert">{error}</p>}

      {videos === null && error === null && (
        <ul className="videos-grid" aria-label="Cargando videos">
          {[0, 1].map((n) => (
            <li key={n} className="video-card" aria-hidden="true">
              <div className="video-miniatura skeleton" />
              <div className="video-cuerpo">
                <span className="skeleton skeleton-linea" />
              </div>
            </li>
          ))}
        </ul>
      )}

      {videos !== null && videos.length === 0 && (
        <section className="vacio-grande" aria-live="polite">
          <span className="vacio-icono"><IconoClip /></span>
          <h3>Este proyecto todavía no tiene videos</h3>
          <p className="texto-secundario">Importe un video con el botón de arriba para empezar el análisis.</p>
        </section>
      )}

      {videos !== null && videos.length > 0 && (
        <ul className="videos-grid" aria-label="Videos del proyecto">
          {videos.map((video) => (
            <TarjetaVideo
              key={video.id}
              proyectoId={proyectoId}
              video={video}
              datos={datos[video.id] ?? null}
              activa={video.id === seleccionadoId}
              onDetalle={() => setSeleccionadoId((actual) => (actual === video.id ? null : video.id))}
            />
          ))}
        </ul>
      )}

      {seleccionado !== null && (
        <DetalleVideo key={seleccionado.id} video={seleccionado} onEliminar={alEliminar} />
      )}
    </section>
  );
}

function TarjetaVideo({
  proyectoId,
  video,
  datos,
  activa,
  onDetalle,
}: {
  proyectoId: number;
  video: Video;
  datos: Datos | null;
  activa: boolean;
  onDetalle: () => void;
}) {
  const analisisEstado = estadoAnalisis(datos);
  const candidatos = datos?.generaciones != null ? candidatosDeVideo(datos.generaciones) : null;
  const revisable = datos?.generaciones != null ? generacionRevisable(datos.generaciones) : null;

  return (
    <li className={`video-card${activa ? " activa" : ""}`}>
      <div className="video-miniatura">
        {datos?.miniatura ? (
          // Fotograma del análisis de video, servido por el proxy. Next no optimiza esas rutas.
          // eslint-disable-next-line @next/next/no-img-element
          <img src={datos.miniatura} alt="" loading="lazy" />
        ) : (
          <span className="miniatura-vacia">
            <IconoOnda />
            Sin miniatura
          </span>
        )}
        <span className="video-duracion">{formatearDuracion(video.duracion_segundos)}</span>
      </div>

      <div className="video-cuerpo">
        <h3 className="video-nombre" title={video.nombre}>{video.nombre}</h3>
        <span className="texto-secundario">
          {formatearResolucion(video.ancho, video.alto)} · {video.codec_video}
        </span>

        <div className="video-estados">
          <span className={`insignia ${analisisEstado.clase}`}>{analisisEstado.texto}</span>
          {!video.disponible && <span className="insignia error">Archivo no disponible</span>}
          <span className="texto-secundario">
            <IconoEstrella />
            {candidatos === null ? "Candidatos: no disponible" : `${candidatos} candidatos`}
          </span>
        </div>

        <div className="video-acciones">
          {revisable !== null && (
            <Link className="boton pequeno" href={`/proyectos/${proyectoId}/videos/${video.id}/revision`}>
              Revisar
            </Link>
          )}
          {revisable !== null && (
            <Link className="boton secundario pequeno" href={`/proyectos/${proyectoId}/videos/${video.id}/exportacion`}>
              Exportar
            </Link>
          )}
          <button className="boton secundario pequeno" type="button" onClick={onDetalle} aria-expanded={activa}>
            {activa ? "Ocultar" : "Detalles"}
          </button>
        </div>
      </div>
    </li>
  );
}

function estadoAnalisis(datos: Datos | null): { texto: string; clase: string } {
  if (datos === null) return { texto: "Cargando…", clase: "neutral" };
  if (datos.analisis === null) return { texto: "Estado no disponible", clase: "neutral" };
  if (datos.analisis.length === 0) return { texto: "Sin análisis", clase: "neutral" };
  if (analisisCompleto(datos.analisis)) return { texto: "Analizado", clase: "ok" };
  return { texto: "Análisis pendiente", clase: "aviso" };
}

function mensajeDe(error: unknown): string {
  return error instanceof Error ? error.message : "Error inesperado.";
}
