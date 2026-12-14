"use client";

import { useState } from "react";

import { PanelProcesamiento } from "@/components/procesamiento/PanelProcesamiento";
import { PanelRevision } from "@/components/revision/PanelRevision";

type Props = {
  proyectoId: number;
  videoId: number;
};

/** Une el procesamiento y la revisión de un video. Al crear candidatos nuevos, la revisión se vuelve a cargar. */
export function VistaRevision({ proyectoId, videoId }: Props) {
  const [version, setVersion] = useState(0);
  return (
    <>
      <PanelProcesamiento videoId={videoId} alCrearGeneracion={() => setVersion((v) => v + 1)} />
      <PanelRevision key={version} proyectoId={proyectoId} videoId={videoId} />
    </>
  );
}
