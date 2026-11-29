"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import type { ReactNode } from "react";

import {
  IconoAnalisis,
  IconoExportacion,
  IconoInicio,
  IconoProyectos,
  LogoClipperAI,
} from "./Iconos";

type Enlace = {
  etiqueta: string;
  href: string | null;
  icono: () => ReactNode;
};

/** Secciones sin pantalla todavía se muestran deshabilitadas, con su aviso al pasar el cursor. */
const ENLACES: readonly Enlace[] = [
  { etiqueta: "Inicio", href: "/", icono: IconoInicio },
  { etiqueta: "Proyectos", href: "/proyectos", icono: IconoProyectos },
  { etiqueta: "Análisis", href: null, icono: IconoAnalisis },
  { etiqueta: "Exportación", href: null, icono: IconoExportacion },
];

/**
 * Navegación principal en barra lateral. Inicio y Proyectos están activos en su ruta y en las subrutas
 * (por ejemplo, la revisión de un video cuenta como Proyectos).
 */
export function Cabecera() {
  const ruta = usePathname();

  return (
    <nav className="barra-lateral" aria-label="Principal">
      <Link href="/" className="logo-enlace" aria-label="ClipperAI: ir al inicio">
        <LogoClipperAI />
      </Link>
      <ul>
        {ENLACES.map((enlace, indice) => {
          const Icono = enlace.icono;
          if (enlace.href === null) {
            const idTooltip = `proximamente-${indice}`;
            return (
              <li key={enlace.etiqueta}>
                <span
                  className="opcion deshabilitado"
                  tabIndex={0}
                  aria-disabled="true"
                  aria-describedby={idTooltip}
                >
                  <Icono />
                  <span>{enlace.etiqueta}</span>
                  <span id={idTooltip} role="tooltip" className="globo">
                    Próximamente
                  </span>
                </span>
              </li>
            );
          }

          const activo =
            enlace.href === "/" ? ruta === "/" : ruta?.startsWith(enlace.href) === true;

          return (
            <li key={enlace.etiqueta}>
              <Link
                href={enlace.href}
                className="opcion"
                aria-current={activo ? "page" : undefined}
              >
                <Icono />
                <span>{enlace.etiqueta}</span>
              </Link>
            </li>
          );
        })}
      </ul>
    </nav>
  );
}
