"use client";

import Link from "next/link";
import { useEffect, useState, type ReactNode } from "react";

import { EstadoBackend } from "@/components/EstadoBackend";
import { cargarResumenInicio } from "@/lib/api/inicio";
import {
  calcularMetricas,
  proyectosRecientes,
  type EstadoProyecto,
  type Metricas,
  type ResumenInicio,
  type ResumenProyecto,
} from "@/lib/inicio/resumen";

import { formatearFecha } from "../videos/formato";

const ETIQUETA_ESTADO: Record<EstadoProyecto, string> = {
  sin_videos: "Sin videos",
  analizado: "Analizado",
  pendiente: "Análisis pendiente",
  desconocido: "Sin datos",
};

const CLASE_ESTADO: Record<EstadoProyecto, string> = {
  sin_videos: "neutral",
  analizado: "ok",
  pendiente: "aviso",
  desconocido: "neutral",
};

export function PanelInicio() {
  const [resumen, setResumen] = useState<ResumenInicio | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let activo = true;
    cargarResumenInicio()
      .then((datos) => {
        if (activo) setResumen(datos);
      })
      .catch((err: unknown) => {
        if (activo) setError(mensajeDe(err));
      });
    return () => {
      activo = false;
    };
  }, []);

  const metricas = resumen !== null ? calcularMetricas(resumen) : null;

  return (
    <>
      <section className="hero" aria-labelledby="titulo-inicio">
        <div className="hero-texto">
          <p className="hero-etiqueta">Análisis local de video</p>
          <h1 id="titulo-inicio">Convierte videos largos en clips extraordinarios.</h1>
          <p className="hero-descripcion">
            Analiza tus videos, encuentra los mejores momentos y prepara clips listos para publicar.
            Todo el procesamiento ocurre en tu equipo.
          </p>
          <div className="hero-acciones">
            <Link className="boton hero-principal" href="/proyectos">
              Nuevo análisis
            </Link>
            <Link className="boton secundario" href="/proyectos">
              Ver proyectos
            </Link>
          </div>
        </div>
      </section>

      <section aria-labelledby="titulo-actividad-cifras" className="bloque">
        <h2 id="titulo-actividad-cifras" className="titulo-seccion">Resumen de actividad</h2>
        {error !== null && <p className="mensaje-error" role="alert">{error}</p>}
        <div className="metricas">
          <Metrica titulo="Proyectos" icono={IconoCarpeta} valor={valor(metricas, (m) => String(m.proyectos))} />
          <Metrica
            titulo="Videos analizados"
            icono={IconoOnda}
            valor={valor(metricas, (m) => `${m.videosAnalizados} de ${m.videos}`)}
          />
          <Metrica
            titulo="Candidatos encontrados"
            icono={IconoEstrella}
            valor={valor(metricas, (m) => (m.candidatos === null ? "No disponible" : String(m.candidatos)))}
            nota="Última generación de cada perfil de cada video"
          />
          <Metrica
            titulo="Clips exportados"
            icono={IconoClip}
            valor="—"
            nota="La exportación todavía no está disponible"
          />
        </div>
        {metricas !== null && metricas.incompletas && (
          <p className="texto-secundario" role="status">
            Alguna consulta al backend falló. Las cifras pueden estar por debajo del total real.
          </p>
        )}
      </section>

      <section aria-labelledby="titulo-flujo" className="bloque">
        <h2 id="titulo-flujo" className="titulo-seccion">Flujo de trabajo</h2>
        <ol className="pasos">
          <Paso
            numero={1}
            titulo="Importar video"
            descripcion="Agregue un video a un proyecto, por ruta o con el selector del sistema."
            href="/proyectos"
            textoEnlace="Ir a proyectos"
            icono={IconoImportar}
          />
          <Paso
            numero={2}
            titulo="Analizar contenido"
            descripcion="Audio y video se analizan por separado."
            href={null}
            aviso="Todavía no hay un control para iniciar el análisis desde la interfaz."
            icono={IconoOnda}
          />
          <Paso
            numero={3}
            titulo="Revisar candidatos"
            descripcion="Acepte o descarte cada momento propuesto."
            href={primeraRevision(resumen)}
            textoEnlace="Abrir revisión"
            aviso="Disponible cuando un video tenga candidatos propuestos."
            icono={IconoEstrella}
          />
          <Paso
            numero={4}
            titulo="Exportar clips"
            descripcion="Genere los archivos MP4 de los clips aceptados."
            href={null}
            aviso="Próximamente."
            icono={IconoClip}
          />
        </ol>
      </section>

      <section aria-labelledby="titulo-recientes" className="bloque">
        <h2 id="titulo-recientes" className="titulo-seccion">Actividad reciente</h2>
        {resumen === null && error === null && <p className="texto-secundario">Cargando…</p>}
        {resumen !== null && resumen.proyectos.length === 0 && (
          <section className="vacio" aria-live="polite">
            <h3>Todavía no hay proyectos</h3>
            <p className="texto-secundario">
              Cree un proyecto, importe su primer video y ClipperAI le mostrará aquí el avance.
            </p>
            <Link className="boton" href="/proyectos">Crear el primer proyecto</Link>
          </section>
        )}
        {resumen !== null && resumen.proyectos.length > 0 && (
          <ul className="lista-actividad">
            {proyectosRecientes(resumen.proyectos)
              .slice(0, 5)
              .map((item) => (
                <FilaActividad key={item.proyecto.id} item={item} />
              ))}
          </ul>
        )}
        {resumen !== null && resumen.proyectos.length > 5 && (
          <p className="texto-secundario">
            <Link href="/proyectos">Ver todos los proyectos</Link>
          </p>
        )}
      </section>

      <section className="bloque">
        <EstadoBackend />
      </section>
    </>
  );
}

function valor(metricas: Metricas | null, formato: (m: Metricas) => string): string {
  return metricas === null ? "…" : formato(metricas);
}

/** Enlace a la revisión del video más reciente con candidatos propuestos. Null si ninguno. */
function primeraRevision(resumen: ResumenInicio | null): string | null {
  if (resumen === null) return null;
  for (const item of proyectosRecientes(resumen.proyectos)) {
    for (const video of item.videos ?? []) {
      if (video.generacionRevisable !== null) {
        return `/proyectos/${item.proyecto.id}/videos/${video.video.id}/revision`;
      }
    }
  }
  return null;
}

function Metrica({
  titulo,
  valor,
  nota,
  icono,
}: {
  titulo: string;
  valor: string;
  nota?: string;
  icono: () => ReactNode;
}) {
  return (
    <article className="metrica">
      <span className="metrica-icono">{icono()}</span>
      <span className="metrica-titulo">{titulo}</span>
      <span className="metrica-valor">{valor}</span>
      {nota !== undefined && <span className="metrica-nota">{nota}</span>}
    </article>
  );
}

function Paso({
  numero,
  titulo,
  descripcion,
  href,
  textoEnlace,
  aviso,
  icono,
}: {
  numero: number;
  titulo: string;
  descripcion: string;
  href: string | null;
  textoEnlace?: string;
  aviso?: string;
  icono: () => ReactNode;
}) {
  return (
    <li className="paso">
      <span className="paso-icono">{icono()}</span>
      <span className="paso-numero">Paso {numero}</span>
      <span className="paso-titulo">{titulo}</span>
      <span className="texto-secundario">{descripcion}</span>
      {href !== null ? (
        <Link className="paso-enlace" href={href}>
          {textoEnlace ?? "Abrir"}
        </Link>
      ) : (
        aviso !== undefined && <span className="paso-aviso">{aviso}</span>
      )}
    </li>
  );
}

function FilaActividad({ item }: { item: ResumenProyecto }) {
  const { proyecto, estado, candidatos } = item;
  return (
    <li className="fila-actividad">
      <div className="fila-actividad-texto">
        <span className="nombre-proyecto">{proyecto.nombre}</span>
        <span className="texto-secundario">Creado el {formatearFecha(proyecto.creado)}</span>
      </div>
      <span className={`insignia ${CLASE_ESTADO[estado]}`}>{ETIQUETA_ESTADO[estado]}</span>
      <span className="texto-secundario">
        {proyecto.cantidad_videos === 1 ? "1 video" : `${proyecto.cantidad_videos} videos`}
      </span>
      <span className="texto-secundario">
        {candidatos === null ? "Candidatos: no disponible" : `${candidatos} candidatos`}
      </span>
      <Link className="boton secundario pequeno" href={`/proyectos/${proyecto.id}`}>
        Continuar
      </Link>
    </li>
  );
}

/* Iconos de trazo, sin dependencias. Son decorativos: el texto ya describe cada elemento. */
const SVG = (cuerpo: ReactNode) => (
  <svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" strokeWidth="1.8"
    strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" focusable="false">
    {cuerpo}
  </svg>
);
const IconoCarpeta = () => SVG(<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z" />);
const IconoOnda = () => SVG(<path d="M3 12h2l2-6 3 12 3-9 2 5 2-2h4" />);
const IconoEstrella = () => SVG(<path d="M12 4l2.4 5 5.4.6-4 3.7 1.1 5.3L12 16l-4.9 2.6 1.1-5.3-4-3.7 5.4-.6z" />);
const IconoClip = () => SVG(<><rect x="3" y="5" width="18" height="14" rx="2" /><path d="M10 9.5v5l4-2.5z" /></>);
const IconoImportar = () => SVG(<><path d="M12 4v11" /><path d="M7 10l5 5 5-5" /><path d="M5 19h14" /></>);

function mensajeDe(error: unknown): string {
  return error instanceof Error ? error.message : "No se pudo cargar el resumen.";
}
