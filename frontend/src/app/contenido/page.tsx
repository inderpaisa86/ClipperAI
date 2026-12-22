import { VistaModulo } from "@/components/comun/VistaModulo";

type Props = {
  searchParams: Promise<{ proyecto?: string | string[]; video?: string | string[]; clip?: string | string[] }>;
};

const ENTERO_POSITIVO = /^[1-9]\d{0,9}$/;

export default async function PaginaContenido({ searchParams }: Props) {
  const { proyecto, video, clip } = await searchParams;
  const entero = (valor: string | string[] | undefined) =>
    typeof valor === "string" && ENTERO_POSITIVO.test(valor) ? Number(valor) : null;
  const proyectoId = entero(proyecto);
  // Los ids de video son de un proyecto: sin proyecto, el video no tiene sentido.
  const videoId = proyectoId !== null ? entero(video) : null;
  return (
    <main className="contenedor contenedor-modulo">
      <VistaModulo modulo="contenido" proyectoId={proyectoId} videoId={videoId} clipId={videoId !== null ? entero(clip) : null} />
    </main>
  );
}
