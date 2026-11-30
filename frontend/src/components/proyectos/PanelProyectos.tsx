"use client";

import Link from "next/link";
import { useCallback, useEffect, useState, type FormEvent } from "react";

import { IconoClip, IconoImportar } from "@/components/Iconos";
import { crearProyecto } from "@/lib/api/proyectos";
import { listarFotogramasVideo, urlMiniaturaVideo } from "@/lib/api/analisis";
import { cargarResumenInicio } from "@/lib/api/inicio";
import { fotogramaMasCercano } from "@/lib/media/miniaturas";
import type { EstadoProyecto, ResumenInicio, ResumenProyecto } from "@/lib/inicio/resumen";

import { formatearFecha } from "../videos/formato";

const ETIQUETA_ESTADO: Record<EstadoProyecto, string> = {
  sin_videos: "Sin videos",
  analizado: "Analizado",
  pendiente: "Análisis pendiente",
  desconocido: "Sin datos",
};

const CLASE_ESTADO: Record<EstadoProyecto, string> = {
  sin_videos: "neutral",
  analizado: "ok",
  pendiente: "aviso",
  desconocido: "neutral",
};

export function PanelProyectos() {
  const [resumen, setResumen] = useState<ResumenInicio | null>(null);
  const [miniaturas, setMiniaturas] = useState<Record<number, string>>({});
  const [error, setError] = useState<string | null>(null);
  const [nombre, setNombre] = useState("");
  const [guardando, setGuardando] = useState(false);

  const cargar = useCallback(async () => {
    setError(null);
    try {
      setResumen(await cargarResumenInicio());
    } catch (err) {
      setError(mensajeDe(err));
    }
  }, []);

  useEffect(() => {
    let activo = true;
    cargarResumenInicio()
      .then((datos) => {
        if (activo) setResumen(datos);
      })
      .catch((err: unknown) => {
        if (activo) setError(mensajeDe(err));
      });
    return () => {
      activo = false;
    };
  }, []);

  // Miniatura del proyecto: un fotograma del análisis de su primer video que lo tenga. Sin análisis, no hay imagen.
  useEffect(() => {
    if (resumen === null) return;
    let activo = true;
    Promise.all(
      resumen.proyectos.map(async (item) => {
        const video = (item.videos ?? []).find((v) => v.video.duracion_segundos !== null);
        if (video === undefined) return [item.proyecto.id, null] as const;
        try {
          const fotogramas = await listarFotogramasVideo(video.video.id);
          const objetivo = ((video.video.duracion_segundos ?? 0) * 1000) / 2;
          const tiempo = fotogramaMasCercano(fotogramas.map((f) => f.tiempo_ms), objetivo);
          return [item.proyecto.id, tiempo === null ? null : urlMiniaturaVideo(video.video.id, tiempo)] as const;
        } catch {
          return [item.proyecto.id, null] as const;
        }
      }),
    ).then((pares) => {
      if (!activo) return;
      const mapa: Record<number, string> = {};
      for (const [id, url] of pares) if (url !== null) mapa[id] = url;
      setMiniaturas(mapa);
    });
    return () => {
      activo = false;
    };
  }, [resumen]);

  async function enviar(evento: FormEvent<HTMLFormElement>) {
    evento.preventDefault();
    setError(null);
    setGuardando(true);
    try {
      await crearProyecto(nombre);
      setNombre("");
      await cargar();
    } catch (err) {
      setError(mensajeDe(err));
    } finally {
      setGuardando(false);
    }
  }

  return (
    <>
      <header className="biblioteca-cabecera">
        <div>
          <h1>Proyectos</h1>
          <p className="texto-secundario">Cada proyecto agrupa los videos y sus clips.</p>
        </div>
        <form className="crear-proyecto" onSubmit={enviar}>
          <label htmlFor="nombre-proyecto" className="sr-only">Nombre del proyecto</label>
          <input
            id="nombre-proyecto"
            type="text"
            placeholder="Nombre del nuevo proyecto"
            value={nombre}
            onChange={(e) => setNombre(e.target.value)}
            maxLength={120}
            required
          />
          <button className="boton" type="submit" disabled={guardando || nombre.trim() === ""}>
            {guardando ? "Creando…" : "Crear proyecto"}
          </button>
        </form>
      </header>

      {error !== null && (
        <div className="aviso-error" role="alert">
          <span>{error}</span>
          <button className="boton secundario pequeno" type="button" onClick={() => void cargar()}>
            Reintentar
          </button>
        </div>
      )}

      {resumen === null && error === null && (
        <ul className="biblioteca" aria-label="Cargando proyectos">
          {[0, 1, 2].map((n) => (
            <li key={n} className="proyecto-card proyecto-card-cargando" aria-hidden="true">
              <div className="proyecto-miniatura skeleton" />
              <div className="proyecto-cuerpo">
                <span className="skeleton skeleton-linea" />
                <span className="skeleton skeleton-linea corta" />
              </div>
            </li>
          ))}
        </ul>
      )}

      {resumen !== null && resumen.proyectos.length === 0 && (
        <section className="vacio-grande" aria-live="polite">
          <span className="vacio-icono"><IconoImportar /></span>
          <h2>Empiece con su primer proyecto</h2>
          <p className="texto-secundario">
            Escriba un nombre arriba y cree el proyecto. Después podrá importar un video y ClipperAI propondrá los
            momentos que valen la pena.
          </p>
        </section>
      )}

      {resumen !== null && resumen.proyectos.length > 0 && (
        <ul className="biblioteca" aria-label="Sus proyectos">
          {resumen.proyectos.map((item) => (
            <TarjetaProyecto key={item.proyecto.id} item={item} miniatura={miniaturas[item.proyecto.id] ?? null} />
          ))}
        </ul>
      )}
    </>
  );
}

function TarjetaProyecto({ item, miniatura }: { item: ResumenProyecto; miniatura: string | null }) {
  const { proyecto, estado, candidatos } = item;
  const videos = proyecto.cantidad_videos === 1 ? "1 video" : `${proyecto.cantidad_videos} videos`;
  return (
    <li className="proyecto-card">
      <Link href={`/proyectos/${proyecto.id}`} className="proyecto-enlace" aria-label={`Abrir proyecto ${proyecto.nombre}`}>
        <div className="proyecto-miniatura">
          {miniatura !== null ? (
            // La miniatura es un fotograma del análisis, servido por el proxy. Next no optimiza esas rutas.
            // eslint-disable-next-line @next/next/no-img-element
            <img src={miniatura} alt="" loading="lazy" />
          ) : (
            <span className="miniatura-vacia">
              <IconoClip />
              Sin miniatura todavía
            </span>
          )}
          <span className={`proyecto-estado ${CLASE_ESTADO[estado]}`}>{ETIQUETA_ESTADO[estado]}</span>
        </div>
        <div className="proyecto-cuerpo">
          <h2 className="proyecto-nombre">{proyecto.nombre}</h2>
          <p className="texto-secundario">
            {videos} · {candidatos === null ? "candidatos no disponibles" : `${candidatos} candidatos`}
          </p>
          <span className="texto-secundario proyecto-creado">Creado el {formatearFecha(proyecto.creado)}</span>
        </div>
      </Link>
    </li>
  );
}

function mensajeDe(error: unknown): string {
  return error instanceof Error ? error.message : "No se pudieron cargar los proyectos.";
}
