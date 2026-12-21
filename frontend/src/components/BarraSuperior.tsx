"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { Fragment } from "react";

import { interpretarRuta } from "@/lib/navegacion/ruta";

import { IconoImportar, IconoMenu } from "./Iconos";

type Props = {
  menuAbierto: boolean;
  onAbrirMenu: () => void;
};

/**
 * Barra superior con efecto cristal: migas de la ruta actual y el acceso directo a un nuevo análisis.
 * Las migas salen de la URL, no de datos del backend.
 */
export function BarraSuperior({ menuAbierto, onAbrirMenu }: Props) {
  const { migas } = interpretarRuta(usePathname());

  return (
    <header className="barra-superior">
      <button
        type="button"
        className="superior-menu"
        aria-label="Abrir el menú de navegación"
        aria-expanded={menuAbierto}
        aria-controls="navegacion-principal"
        onClick={onAbrirMenu}
      >
        <IconoMenu />
      </button>

      <nav className="migas" aria-label="Ruta actual">
        <ol>
          {migas.map((miga, indice) => {
            const ultima = indice === migas.length - 1;
            return (
              <Fragment key={`${indice}-${miga.etiqueta}`}>
                <li>
                  {miga.href !== null && !ultima ? (
                    <Link href={miga.href}>{miga.etiqueta}</Link>
                  ) : (
                    <span aria-current={ultima ? "page" : undefined}>{miga.etiqueta}</span>
                  )}
                </li>
              </Fragment>
            );
          })}
        </ol>
      </nav>

      <Link className="boton pequeno superior-accion" href="/proyectos">
        <IconoImportar />
        <span>Nuevo análisis</span>
      </Link>
    </header>
  );
}
