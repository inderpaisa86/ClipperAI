import { notFound } from "next/navigation";

import { VistaRevision } from "@/components/procesamiento/VistaRevision";

type Props = {
  params: Promise<{ id: string; videoId: string }>;
  searchParams: Promise<{ generacion?: string | string[]; candidato?: string | string[] }>;
};

const ENTERO_POSITIVO = /^[1-9]\d{0,9}$/;

export default async function PaginaRevision({ params, searchParams }: Props) {
  const { id, videoId } = await params;
  if (!ENTERO_POSITIVO.test(id) || !ENTERO_POSITIVO.test(videoId)) {
    notFound();
  }
  // Preselección opcional desde la biblioteca: ?generacion=G&candidato=C.
  const { generacion, candidato } = await searchParams;
  const entero = (valor: string | string[] | undefined) =>
    typeof valor === "string" && ENTERO_POSITIVO.test(valor) ? Number(valor) : null;

  return (
    <main className="contenedor">
      <VistaRevision
        proyectoId={Number(id)}
        videoId={Number(videoId)}
        generacionInicial={entero(generacion)}
        candidatoInicial={entero(candidato)}
      />
    </main>
  );
}