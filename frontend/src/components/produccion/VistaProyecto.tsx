"use client";

import { useState } from "react";

import { ResumenProyecto } from "@/components/produccion/ResumenProyecto";
import { PanelVideos } from "@/components/videos/PanelVideos";

/** Página de un proyecto: producción de cada video arriba y la gestión de videos debajo. */
export function VistaProyecto({ proyectoId }: { proyectoId: number }) {
  const [version, setVersion] = useState(0);
  return (
    <>
      <ResumenProyecto proyectoId={proyectoId} version={version} />
      <PanelVideos proyectoId={proyectoId} onCambio={() => setVersion((v) => v + 1)} />
    </>
  );
}
