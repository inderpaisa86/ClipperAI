import { notFound } from "next/navigation";

import { PanelExportacion } from "@/components/exportacion/PanelExportacion";

type Props = {
  params: Promise<{ id: string; videoId: string }>;
};

const ENTERO_POSITIVO = /^[1-9]\d{0,9}$/;

export default async function PaginaExportacion({ params }: Props) {
  const { id, videoId } = await params;
  if (!ENTERO_POSITIVO.test(id) || !ENTERO_POSITIVO.test(videoId)) {
    notFound();
  }

  return (
    <main className="contenedor contenedor-modulo">
      <PanelExportacion proyectoId={Number(id)} videoId={Number(videoId)} />
    </main>
  );
}