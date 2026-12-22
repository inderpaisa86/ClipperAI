"use client";

import { useState } from "react";

import { PanelProcesamiento } from "@/components/procesamiento/PanelProcesamiento";
import { PanelProduccion } from "@/components/produccion/PanelProduccion";
import { PanelRevision } from "@/components/revision/PanelRevision";

type Props = {
  proyectoId: number;
  videoId: number;
  generacionInicial?: number | null;
  candidatoInicial?: number | null;
};

/** Une el estado de producción, el procesamiento y la revisión de un video. Al crear candidatos nuevos, la revisión
 * se vuelve a cargar; al revisar, el estado de producción se actualiza. */
export function VistaRevision({ proyectoId, videoId, generacionInicial = null, candidatoInicial = null }: Props) {
  const [version, setVersion] = useState(0);
  const [revisiones, setRevisiones] = useState(0);
  return (
    <>
      <PanelProduccion proyectoId={proyectoId} videoId={videoId} refresco={version + revisiones} />
      <PanelProcesamiento
        proyectoId={proyectoId}
        videoId={videoId}
        alCrearGeneracion={() => setVersion((v) => v + 1)}
        alEncolar={() => setRevisiones((n) => n + 1)}
      />
      <PanelRevision
        key={version}
        proyectoId={proyectoId}
        videoId={videoId}
        generacionInicial={version === 0 ? generacionInicial : null}
        candidatoInicial={version === 0 ? candidatoInicial : null}
        alRevisar={() => setRevisiones((n) => n + 1)}
      />
    </>
  );
}
