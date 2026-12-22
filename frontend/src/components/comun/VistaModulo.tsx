"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { PanelAnalisis } from "@/components/analisis/PanelAnalisis";
import { PanelExportacion } from "@/components/exportacion/PanelExportacion";
import { listarProyectos } from "@/lib/api/proyectos";
import { listarVideos } from "@/lib/api/videos";
import { leerUltimoVideo } from "@/lib/navegacion/ultimoVideo";

type Props = {
  modulo: "analisis" | "exportacion";
  proyectoId: number | null;
  videoId: number | null;
};

const TITULO = { analisis: "Análisis", exportacion: "Exportación" } as const;

/**
 * Entrada de los módulos Análisis y Exportación desde el menú. Si la URL no indica proyecto y video, abre el más
 * reciente que tenga videos; no guarda ninguna preferencia ni inventa datos.
 */
export function VistaModulo({ modulo, proyectoId, videoId }: Props) {
  const router = useRouter();
  const [vacio, setVacio] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const completo = proyectoId !== null && videoId !== null;

  useEffect(() => {
    if (completo) return;
    let activo = true;
    async function resolver() {
      let proyecto = proyectoId;
      if (proyecto === null) {
        // Vuelve al último video abierto en estos módulos, si todavía existe.
        const ultimo = leerUltimoVideo();
        if (ultimo !== null) {
          const existentes = await listarVideos(ultimo.proyectoId).catch(() => []);
          if (existentes.some((v) => v.id === ultimo.videoId)) {
            if (activo) router.replace(`/${modulo}?proyecto=${ultimo.proyectoId}&video=${ultimo.videoId}`, { scroll: false });
            return;
          }
        }
        const proyectos = await listarProyectos();
        const conVideos = proyectos.filter((p) => p.cantidad_videos > 0).sort((a, b) => b.id - a.id);
        proyecto = conVideos[0]?.id ?? null;
      }
      if (proyecto === null) {
        if (activo) setVacio(true);
        return;
      }
      const videos = await listarVideos(proyecto);
      const primero = [...videos].sort((a, b) => b.id - a.id)[0];
      if (!activo) return;
      if (primero === undefined) {
        setVacio(true);
        return;
      }
      router.replace(`/${modulo}?proyecto=${proyecto}&video=${primero.id}`, { scroll: false });
    }
    resolver().catch((e: unknown) => {
      if (activo) setError(e instanceof Error ? e.message : "No se pudieron leer los proyectos.");
    });
    return () => {
      activo = false;
    };
  }, [completo, proyectoId, modulo, router]);

  if (completo) {
    return modulo === "analisis" ? (
      <PanelAnalisis key={videoId} proyectoId={proyectoId} videoId={videoId} />
    ) : (
      <PanelExportacion key={videoId} proyectoId={proyectoId} videoId={videoId} />
    );
  }

  if (error !== null) return <p className="mensaje-error" role="alert">{error}</p>;

  if (vacio) {
    return (
      <section className="vacio-modulo" aria-labelledby="titulo-vacio-modulo">
        <h2 id="titulo-vacio-modulo">{TITULO[modulo]}</h2>
        <p>
          {proyectoId === null
            ? "Todavía no hay videos importados."
            : "Este proyecto todavía no tiene videos."}{" "}
          {modulo === "analisis"
            ? "Importe un video y ClipperAI analizará su audio y su imagen para proponer candidatos."
            : "Importe, analice y revise un video para poder exportar sus clips."}
        </p>
        <Link className="boton" href={proyectoId === null ? "/proyectos" : `/proyectos/${proyectoId}`}>
          {proyectoId === null ? "Ir a proyectos" : "Importar un video"}
        </Link>
      </section>
    );
  }

  return <p className="texto-secundario">Buscando el video más reciente…</p>;
}
