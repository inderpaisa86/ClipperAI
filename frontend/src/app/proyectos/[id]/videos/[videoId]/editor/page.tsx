import Link from "next/link";
import { notFound } from "next/navigation";

import { EditorClip } from "@/components/editor/EditorClip";

type Props = {
  params: Promise<{ id: string; videoId: string }>;
  searchParams: Promise<{ candidato?: string | string[] }>;
};

const ENTERO_POSITIVO = /^[1-9]\d{0,9}$/;

export default async function PaginaEditor({ params, searchParams }: Props) {
  const { id, videoId } = await params;
  if (!ENTERO_POSITIVO.test(id) || !ENTERO_POSITIVO.test(videoId)) {
    notFound();
  }
  const { candidato } = await searchParams;
  const candidatoId = typeof candidato === "string" && ENTERO_POSITIVO.test(candidato) ? Number(candidato) : null;

  if (candidatoId === null) {
    return (
      <main className="contenedor contenedor-editor">
        <section className="tarjeta">
          <h2>Editor de clip</h2>
          <p className="texto-secundario">
            Elija un candidato para editarlo. Use el botón Editar en la revisión o en la exportación.
          </p>
          <Link className="boton" href={`/proyectos/${id}/videos/${videoId}/revision`}>
            Ir a la revisión
          </Link>
        </section>
      </main>
    );
  }

  return (
    <main className="contenedor contenedor-editor">
      <EditorClip proyectoId={Number(id)} videoId={Number(videoId)} candidatoId={candidatoId} />
    </main>
  );
}
