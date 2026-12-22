"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { listarProyectos } from "@/lib/api/proyectos";
import type { Proyecto, Video } from "@/lib/api/tipos";
import { listarVideos } from "@/lib/api/videos";

type Props = {
  modulo: "analisis" | "exportacion" | "procesamiento" | "contenido";
  proyectoId: number;
  videoId: number;
};

/** Elige el proyecto y el video del que se ve el módulo. Cambiar la selección solo cambia la URL: los datos se leen del backend. */
export function SelectorVideo({ modulo, proyectoId, videoId }: Props) {
  const router = useRouter();
  const [proyectos, setProyectos] = useState<Proyecto[]>([]);
  const [videos, setVideos] = useState<Video[]>([]);

  useEffect(() => {
    let activo = true;
    listarProyectos()
      .then((lista) => {
        if (activo) setProyectos(lista);
      })
      .catch(() => undefined);
    return () => {
      activo = false;
    };
  }, []);

  useEffect(() => {
    let activo = true;
    listarVideos(proyectoId)
      .then((lista) => {
        if (activo) setVideos(lista);
      })
      .catch(() => undefined);
    return () => {
      activo = false;
    };
  }, [proyectoId]);

  return (
    <div className="selector-video" role="group" aria-label="Video que se muestra">
      <label>
        <span>Proyecto</span>
        <select value={proyectoId} onChange={(e) => router.push(`/${modulo}?proyecto=${e.target.value}`)}>
          {!proyectos.some((p) => p.id === proyectoId) && <option value={proyectoId}>Proyecto #{proyectoId}</option>}
          {proyectos.map((p) => (
            <option key={p.id} value={p.id}>
              {p.nombre} (#{p.id})
            </option>
          ))}
        </select>
      </label>
      <label>
        <span>Video</span>
        <select value={videoId} onChange={(e) => router.push(`/${modulo}?proyecto=${proyectoId}&video=${e.target.value}`)}>
          {!videos.some((v) => v.id === videoId) && <option value={videoId}>Video #{videoId}</option>}
          {videos.map((v) => (
            <option key={v.id} value={v.id}>
              {v.nombre}
            </option>
          ))}
        </select>
      </label>
    </div>
  );
}
