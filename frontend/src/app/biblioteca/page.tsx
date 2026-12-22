import { PanelBiblioteca } from "@/components/biblioteca/PanelBiblioteca";

type Props = {
  searchParams: Promise<{ proyecto?: string | string[] }>;
};

const ENTERO_POSITIVO = /^[1-9]\d{0,9}$/;

export default async function PaginaBiblioteca({ searchParams }: Props) {
  const { proyecto } = await searchParams;
  const proyectoId = typeof proyecto === "string" && ENTERO_POSITIVO.test(proyecto) ? Number(proyecto) : null;
  return (
    <main className="contenedor contenedor-biblioteca">
      <PanelBiblioteca proyectoInicial={proyectoId} />
    </main>
  );
}
