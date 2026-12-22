"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useState, type ReactNode } from "react";

import { interpretarRuta } from "@/lib/navegacion/ruta";

import {
  IconoAnalisis,
  IconoBiblioteca,
  IconoChevron,
  IconoCerrar,
  IconoExportacion,
  IconoInicio,
  IconoOnda,
  IconoPanelLateral,
  IconoProyectos,
  IconoTexto,
  LogoClipperAI,
} from "./Iconos";

type Enlace = {
  etiqueta: string;
  href: string | null;
  icono: () => ReactNode;
};

type Seccion = {
  titulo: string;
  enlaces: readonly Enlace[];
};

/** Secciones sin pantalla todavía se muestran deshabilitadas, con su aviso al pasar el cursor. */
const SECCIONES: readonly Seccion[] = [
  {
    titulo: "Trabajo",
    enlaces: [
      { etiqueta: "Inicio", href: "/", icono: IconoInicio },
      { etiqueta: "Proyectos", href: "/proyectos", icono: IconoProyectos },
      { etiqueta: "Biblioteca", href: "/biblioteca", icono: IconoBiblioteca },
    ],
  },
  {
    titulo: "Producción",
    enlaces: [
      { etiqueta: "Procesamiento", href: "/procesamiento", icono: IconoOnda },
      { etiqueta: "Análisis", href: "/analisis", icono: IconoAnalisis },
      { etiqueta: "Contenido", href: "/contenido", icono: IconoTexto },
      { etiqueta: "Exportación", href: "/exportacion", icono: IconoExportacion },
    ],
  },
];

type Props = {
  compacto: boolean;
  onAlternarCompacto: () => void;
  movilAbierto: boolean;
  onCerrarMovil: () => void;
};

/**
 * Navegación principal en barra lateral, organizada por secciones. Proyectos tiene un submenú con los enlaces
 * del proyecto y el video abiertos (revisión y exportación), que solo existe cuando la ruta los incluye.
 * En escritorio puede ser compacta (solo iconos); en pantallas estrechas es un panel que se abre desde la barra superior.
 */
export function Cabecera({ compacto, onAlternarCompacto, movilAbierto, onCerrarMovil }: Props) {
  const ruta = usePathname();
  const contexto = interpretarRuta(ruta);
  const [submenuCerrado, setSubmenuCerrado] = useState(false);

  return (
    <nav
      id="navegacion-principal"
      className="barra-lateral"
      aria-label="Principal"
      data-movil-abierto={movilAbierto ? "true" : undefined}
    >
      <div className="lateral-marca">
        <Link href="/" className="logo-enlace" aria-label="ClipperAI: ir al inicio" onClick={onCerrarMovil}>
          <LogoClipperAI />
          <span className="lateral-nombre">ClipperAI</span>
        </Link>
        <button type="button" className="lateral-cerrar" aria-label="Cerrar el menú" onClick={onCerrarMovil}>
          <IconoCerrar />
        </button>
      </div>

      {SECCIONES.map((seccion) => (
        <div className="lateral-seccion" key={seccion.titulo}>
          <p className="lateral-titulo">{seccion.titulo}</p>
          <ul>
            {seccion.enlaces.map((enlace, indice) => {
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
                      title="Próximamente"
                    >
                      <Icono />
                      <span className="opcion-texto">{enlace.etiqueta}</span>
                      <span id={idTooltip} role="tooltip" className="globo">
                        Próximamente
                      </span>
                    </span>
                  </li>
                );
              }

              const href = enlace.href;
              const activo = href === "/" ? ruta === "/" : ruta?.startsWith(href) === true;
              // Análisis y Exportación abren el video que ya se está viendo, si la ruta lo indica.
              const destino =
                (href === "/analisis" || href === "/exportacion" || href === "/procesamiento" || href === "/contenido") && contexto.proyectoId !== null && contexto.videoId !== null
                  ? `${href}?proyecto=${contexto.proyectoId}&video=${contexto.videoId}`
                  : href;
              const conSubmenu = href === "/proyectos" && contexto.enlacesProyecto.length > 0;
              const submenuVisible = conSubmenu && !submenuCerrado;

              return (
                <li key={enlace.etiqueta}>
                  <div className="opcion-fila">
                    <Link
                      href={destino}
                      className="opcion"
                      aria-current={activo && !conSubmenu ? "page" : undefined}
                      data-activo={activo ? "true" : undefined}
                      aria-label={enlace.etiqueta}
                      title={compacto ? enlace.etiqueta : undefined}
                      onClick={onCerrarMovil}
                    >
                      <Icono />
                      <span className="opcion-texto">{enlace.etiqueta}</span>
                    </Link>
                    {conSubmenu && (
                      <button
                        type="button"
                        className="submenu-boton"
                        aria-expanded={submenuVisible}
                        aria-controls="submenu-proyectos"
                        aria-label={`${submenuVisible ? "Ocultar" : "Mostrar"} el submenú de Proyectos`}
                        onClick={() => setSubmenuCerrado(submenuVisible)}
                      >
                        <IconoChevron />
                      </button>
                    )}
                  </div>
                  {conSubmenu && (
                    <ul id="submenu-proyectos" className="submenu" hidden={!submenuVisible}>
                      {contexto.enlacesProyecto.map((sub) => (
                        <li key={sub.href}>
                          <Link
                            href={sub.href}
                            className="subopcion"
                            aria-current={ruta === sub.href ? "page" : undefined}
                            onClick={onCerrarMovil}
                          >
                            {sub.etiqueta}
                          </Link>
                        </li>
                      ))}
                    </ul>
                  )}
                </li>
              );
            })}
          </ul>
        </div>
      ))}

      <button
        type="button"
        className="lateral-colapsar"
        aria-pressed={compacto}
        aria-label={compacto ? "Expandir la barra lateral" : "Compactar la barra lateral"}
        title={compacto ? "Expandir la barra lateral" : "Compactar la barra lateral"}
        onClick={onAlternarCompacto}
      >
        <IconoPanelLateral />
        <span className="opcion-texto">Compactar</span>
      </button>
    </nav>
  );
}
