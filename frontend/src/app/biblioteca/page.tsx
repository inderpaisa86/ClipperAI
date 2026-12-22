import { PanelBiblioteca } from "@/components/biblioteca/PanelBiblioteca";

type Props = {
  searchParams: Promise<{ proyecto?: string | string[]; video?: string | string[] }>;
};

const ENTERO_POSITIVO = /^[1-9]\d{0,9}$/;

export default async function PaginaBiblioteca({ searchParams }: Props) {
  const { proyecto, video } = await searchParams;
  const entero = (valor: string | string[] | undefined) =>
    typeof valor === "string" && ENTERO_POSITIVO.test(valor) ? Number(valor) : null;
  const proyectoId = entero(proyecto);
  // El filtro de video solo tiene sentido con un proyecto: los ids de video son de ese proyecto.
  const videoId = proyectoId !== null ? entero(video) : null;
  return (
    <main className="contenedor contenedor-biblioteca">
      <PanelBiblioteca proyectoInicial={proyectoId} videoInicial={videoId} />
    </main>
  );
}
