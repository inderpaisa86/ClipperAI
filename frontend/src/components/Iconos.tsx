import type { ReactNode } from "react";

/* Iconos de trazo compartidos, sin dependencias. Son decorativos: el texto al lado describe cada elemento. */

function Svg({ children, tamano = 22 }: { children: ReactNode; tamano?: number }) {
  return (
    <svg
      viewBox="0 0 24 24"
      width={tamano}
      height={tamano}
      fill="none"
      stroke="currentColor"
      strokeWidth="1.8"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
      focusable="false"
    >
      {children}
    </svg>
  );
}

export function IconoInicio() {
  return <Svg><path d="M4 11l8-6 8 6" /><path d="M6 10v9h12v-9" /></Svg>;
}

export function IconoBiblioteca() {
  return <Svg><rect x="3" y="4" width="7" height="7" rx="1.5" /><rect x="14" y="4" width="7" height="7" rx="1.5" /><rect x="3" y="14" width="7" height="7" rx="1.5" /><rect x="14" y="14" width="7" height="7" rx="1.5" /></Svg>;
}

export function IconoProyectos() {
  return <Svg><path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z" /></Svg>;
}

export function IconoOnda() {
  return <Svg><path d="M3 12h2l2-6 3 12 3-9 2 5 2-2h4" /></Svg>;
}

export function IconoTexto() {
  return <Svg><path d="M5 5h14" /><path d="M5 10h14" /><path d="M5 15h9" /><path d="M5 20h6" /></Svg>;
}

export function IconoAnalisis() {
  return <Svg><path d="M3 12h2l2-6 3 12 3-9 2 5 2-2h4" /></Svg>;
}

export function IconoExportacion() {
  return <Svg><path d="M12 15V4" /><path d="M7 9l5-5 5 5" /><path d="M5 15v4h14v-4" /></Svg>;
}

export function IconoEstrella() {
  return <Svg><path d="M12 4l2.4 5 5.4.6-4 3.7 1.1 5.3L12 16l-4.9 2.6 1.1-5.3-4-3.7 5.4-.6z" /></Svg>;
}

export function IconoClip() {
  return (
    <Svg>
      <rect x="3" y="5" width="18" height="14" rx="2" />
      <path d="M10 9.5v5l4-2.5z" />
    </Svg>
  );
}

export function IconoImportar() {
  return (
    <Svg>
      <path d="M12 4v11" />
      <path d="M7 10l5 5 5-5" />
      <path d="M5 19h14" />
    </Svg>
  );
}

export function IconoContinuar() {
  return <Svg tamano={18}><path d="M9 6l6 6-6 6" /></Svg>;
}

export function IconoMenu() {
  return <Svg><path d="M4 7h16" /><path d="M4 12h16" /><path d="M4 17h16" /></Svg>;
}

export function IconoCerrar() {
  return <Svg><path d="M6 6l12 12" /><path d="M18 6L6 18" /></Svg>;
}

export function IconoChevron() {
  return <Svg tamano={16}><path d="M6 9l6 6 6-6" /></Svg>;
}

/** Colapsar o expandir el sidebar: panel con la columna izquierda marcada. */
export function IconoPanelLateral() {
  return <Svg tamano={18}><rect x="3" y="4" width="18" height="16" rx="2" /><path d="M9 4v16" /></Svg>;
}

export function LogoClipperAI() {
  return (
    <svg className="logo" viewBox="0 0 32 32" aria-hidden="true" focusable="false">
      <defs>
        <linearGradient id="degradado-logo" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="#ff9a3c" />
          <stop offset="1" stopColor="#f97316" />
        </linearGradient>
      </defs>
      <rect width="32" height="32" rx="8" fill="url(#degradado-logo)" />
      <path d="M12 9.5v13l10-6.5z" fill="#1a0e04" />
    </svg>
  );
}
