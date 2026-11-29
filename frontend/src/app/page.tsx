import { Cabecera } from "@/components/Cabecera";
import { PanelInicio } from "@/components/inicio/PanelInicio";

export default function PaginaInicio() {
  return (
    <>
      <Cabecera />
      <main className="contenedor">
        <PanelInicio />
      </main>
    </>
  );
}
