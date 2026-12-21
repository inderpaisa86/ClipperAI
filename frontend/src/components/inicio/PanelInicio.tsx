"use client";

import Link from "next/link";
import { useEffect, useState, type ReactNode } from "react";

import { EstadoBackend } from "@/components/EstadoBackend";
import {
  IconoClip,
  IconoContinuar,
  IconoEstrella,
  IconoExportacion,
  IconoImportar,
  IconoOnda,
  IconoProyectos,
} from "@/components/Iconos";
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
  const recientes = resumen !== null ? proyectosRecientes(resumen.proyectos) : [];
  const ultimo = recientes[0] ?? null;

  return (
    <>
      <section className="cabecera-inicio" aria-labelledby="titulo-inicio">
        <div className="cabecera-inicio-texto">
          <h1 id="titulo-inicio">Convierte videos largos en clips extraordinarios.</h1>
          <p className="texto-secundario">
            Analiza tus videos, encuentra los mejores momentos y prepara clips listos para publicar.
          </p>
        </div>
        <div className="hero-acciones">
          <Link className="boton hero-principal" href="/proyectos">
            <IconoImportar />
            Nuevo análisis
          </Link>
          <Link className="boton secundario" href="/proyectos">
            Ver proyectos
          </Link>
        </div>
      </section>

      {error !== null && <p className="mensaje-error" role="alert">{error}</p>}

      {resumen !== null && ultimo !== null && <ContinuarTrabajo item={ultimo} />}

      <section aria-labelledby="titulo-actividad-cifras" className="bloque">
        <h2 id="titulo-actividad-cifras" className="titulo-seccion">Resumen</h2>
        <div className="metricas">
          <Metrica titulo="Proyectos" icono={IconoProyectos} valor={valor(metricas, (m) => String(m.proyectos))} />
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
            titulo="Clips aceptados"
            icono={IconoClip}
            valor={valor(metricas, (m) => (m.aceptados === null ? "No disponible" : String(m.aceptados)))}
            nota={
              metricas !== null && metricas.pendientes !== null
                ? `${metricas.pendientes} candidatos por revisar`
                : undefined
            }
          />
          <Metrica
            titulo="Exportaciones completadas"
            icono={IconoExportacion}
            valor={valor(metricas, (m) => (m.exportaciones === null ? "No disponible" : String(m.exportaciones)))}
            nota="Cuenta una por candidato y formato"
          />
        </div>
        {metricas !== null && metricas.incompletas && (
          <p className="texto-secundario" role="status">
            Alguna consulta al backend falló. Las cifras pueden estar por debajo del total real.
          </p>
        )}
      </section>

      <div className="dashboard-cuerpo">
        <div className="dashboard-principal">          <section aria-labelledby="titulo-recientes" className="bloque">
            <h2 id="titulo-recientes" className="titulo-seccion">Proyectos recientes</h2>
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
            {resumen !== null && recientes.length > 0 && (
              <ul className="lista-actividad">
                {recientes.slice(0, 5).map((item) => (
                  <FilaActividad key={item.proyecto.id} item={item} />
                ))}
              </ul>
            )}
            {resumen !== null && recientes.length > 5 && (
              <p className="texto-secundario">
                <Link href="/proyectos">Ver todos los proyectos</Link>
              </p>
            )}
          </section>
        </div>

        <aside className="dashboard-lateral" aria-label="Flujo de trabajo y estado del sistema">          <section aria-labelledby="titulo-flujo" className="bloque">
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
                aviso="Se inicia desde la pantalla de revisión de cada video, con «Procesar video completo»."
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
                href={primeraExportacion(resumen)}
                textoEnlace="Abrir exportación"
                aviso="Disponible cuando un video tenga candidatos aceptados."
                icono={IconoClip}
              />
            </ol>
          </section>
          <EstadoBackend />
        </aside>
      </div>    </>
  );
}

function ContinuarTrabajo({ item }: { item: ResumenProyecto }) {
  const revision = primeraRevisionDe(item);
  return (
    <section className="continuar" aria-labelledby="titulo-continuar">
      <div className="continuar-texto">
        <span className="continuar-etiqueta">Continuar trabajando</span>
        <h2 id="titulo-continuar">{item.proyecto.nombre}</h2>
        <span className="texto-secundario">
          <span className={`insignia ${CLASE_ESTADO[item.estado]}`}>{ETIQUETA_ESTADO[item.estado]}</span>{" "}
          {item.candidatos === null ? "Candidatos: no disponible" : `${item.candidatos} candidatos propuestos`}
        </span>
      </div>
      <div className="fila-acciones">
        {revision !== null && (
          <Link className="boton" href={revision}>
            Revisar candidatos
          </Link>
        )}
        <Link className={`boton ${revision === null ? "" : "secundario"}`.trim()} href={`/proyectos/${item.proyecto.id}`}>
          Abrir proyecto
          <IconoContinuar />
        </Link>
      </div>
    </section>
  );
}

function valor(metricas: Metricas | null, formato: (m: Metricas) => string): string {
  return metricas === null ? "…" : formato(metricas);
}

/** Enlace a la revisión del video más reciente con candidatos propuestos. Null si ninguno. */
function primeraRevision(resumen: ResumenInicio | null): string | null {
  if (resumen === null) return null;
  for (const item of proyectosRecientes(resumen.proyectos)) {
    const enlace = primeraRevisionDe(item);
    if (enlace !== null) return enlace;
  }
  return null;
}

function primeraRevisionDe(item: ResumenProyecto): string | null {
  for (const video of item.videos ?? []) {
    if (video.generacionRevisable !== null) {
      return `/proyectos/${item.proyecto.id}/videos/${video.video.id}/revision`;
    }
  }
  return null;
}

/**
 * Enlace a la exportación del video más reciente con candidatos propuestos. Se usa la misma condición que la
 * revisión: la exportación solo tiene sentido cuando hay candidatos que aceptar.
 */
function primeraExportacion(resumen: ResumenInicio | null): string | null {
  if (resumen === null) return null;
  for (const item of proyectosRecientes(resumen.proyectos)) {
    for (const video of item.videos ?? []) {
      if (video.generacionRevisable !== null) {
        return `/proyectos/${item.proyecto.id}/videos/${video.video.id}/exportacion`;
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
  const Icono = icono;
  return (
    <article className="metrica">
      <span className="metrica-icono">
        <Icono />
      </span>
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
  const Icono = icono;
  return (
    <li className="paso">
      <span className="paso-icono">
        <Icono />
      </span>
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
        <IconoProyectos />
        Abrir
      </Link>
    </li>
  );
}

function mensajeDe(error: unknown): string {
  return error instanceof Error ? error.message : "No se pudo cargar el resumen.";
}
