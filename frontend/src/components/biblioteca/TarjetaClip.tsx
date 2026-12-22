"use client";

import Link from "next/link";

import { urlMiniaturaVideo } from "@/lib/api/analisis";
import type { ClipBiblioteca } from "@/lib/api/biblioteca";
import { ETIQUETA_CONTEXTO } from "@/lib/api/contexto";
import { urlDescargaPaquete } from "@/lib/api/paquetes";
import {
  CLASE_ETAPA,
  CLASE_RECOMENDACION,
  CLASE_REVISION,
  ETAPAS,
  ETIQUETA_RECOMENDACION,
  ETIQUETA_REVISION,
  detalleEtapa,
  rutasDeClip,
  textoEtapa,
} from "@/lib/biblioteca/estado";
import { formatearDuracion } from "@/lib/editor/tiempo";
import { formatearTiempoMs } from "@/components/revision/revision";
import { formatearFecha } from "@/components/videos/formato";

type Props = {
  proyectoId: number;
  clip: ClipBiblioteca;
  seleccionado: boolean;
  onVer: () => void;
  onPreparar: () => void;
  /** Puesto en la selección recomendada (D-104). Solo en esa vista. */
  puesto?: number;
};

export function TarjetaClip({ proyectoId, clip, seleccionado, onVer, onPreparar, puesto }: Props) {
  const rutas = rutasDeClip(proyectoId, clip);
  const r = clip.recomendacion;
  const aceptado = clip.estado_revision === "aceptado";
  const idTitulo = `clip-${clip.id}`;

  return (
    <article className="tarjeta-clip" data-seleccionado={seleccionado ? "true" : undefined} aria-labelledby={idTitulo}>
      <button type="button" className="tarjeta-clip-miniatura" onClick={onVer} aria-label={`Ver el detalle del candidato ${clip.id}`}>
        {clip.fotograma_ms !== null ? (
          // Fotograma del análisis ya guardado: no se abre el video para generar la miniatura.
          // eslint-disable-next-line @next/next/no-img-element
          <img src={urlMiniaturaVideo(clip.video_id, clip.fotograma_ms)} alt="" loading="lazy" decoding="async" />
        ) : (
          <span className="miniatura-vacia">Sin miniatura</span>
        )}
        <span className="tarjeta-clip-duracion">{formatearDuracion(clip.limites.duracion_ms)}</span>
        {clip.limites.editado && <span className="tarjeta-clip-editado">Editado</span>}
      </button>

      <div className="tarjeta-clip-cuerpo">
        <div className="tarjeta-clip-cabecera">
          <h3 id={idTitulo}>
            {puesto !== undefined && <span className="tarjeta-clip-puesto">{puesto}.</span>}#{clip.id}
          </h3>
          <span className={`insignia ${CLASE_REVISION[clip.estado_revision]}`}>{ETIQUETA_REVISION[clip.estado_revision]}</span>
        </div>
        <div className="tarjeta-clip-recomendacion">
          <span className={`insignia ${CLASE_RECOMENDACION[r.categoria]}`}>{ETIQUETA_RECOMENDACION[r.categoria]}</span>
          <span className="texto-secundario">
            índice {r.indice} · confianza {r.confianza}
          </span>
          {(r.razones[0] ?? r.falta[0]) !== undefined && (
            <p className="tarjeta-clip-motivo">
              {r.razones.length > 0 ? "✓ " : "? "}
              {r.razones[0] ?? r.falta[0]}
            </p>
          )}
          {r.advertencias[0] !== undefined && <p className="tarjeta-clip-motivo aviso-texto">⚠ {r.advertencias[0]}</p>}
        </div>
        <p className="tarjeta-clip-meta">
          {formatearTiempoMs(clip.limites.inicio_ms)}–{formatearTiempoMs(clip.limites.fin_ms)} · {clip.perfil_id} · puntuación{" "}
          {clip.puntuacion.toFixed(1).replace(".", ",")}
        </p>

        <ul className="etapas" aria-label="Estado de las etapas">
          {ETAPAS.map((etapa) => {
            const estado = clip[etapa.id].estado;
            const detalle = detalleEtapa(clip, etapa.id);
            return (
              <li key={etapa.id} className={`etapa ${CLASE_ETAPA[estado]}`} title={detalle ?? undefined}>
                <span className="etapa-punto" aria-hidden="true" />
                <span className="etapa-nombre">{etapa.nombre}</span>
                <span className="etapa-valor">{textoEtapa(clip, etapa.id)}</span>
              </li>
            );
          })}
        </ul>

        {clip.contexto?.disponible === true && (
          <p
            className="tarjeta-clip-contexto"
            title={clip.contexto.advertencias.length > 0 ? clip.contexto.advertencias.join("\n") : "Sin advertencias de contexto"}
          >
            <span className={`banda-muestra contexto-${clip.contexto.predominante}`} aria-hidden="true" />
            <span>
              Contexto: {ETIQUETA_CONTEXTO[clip.contexto.predominante]} · {Math.round(clip.contexto.fraccion_gameplay * 100)} % gameplay
              <span className="texto-secundario"> · confianza {clip.contexto.confianza}</span>
            </span>
            {clip.contexto.advertencias.length > 0 && (
              <span className="insignia aviso" aria-label={`${clip.contexto.advertencias.length} advertencias de contexto`}>
                ⚠ {clip.contexto.advertencias.length}
              </span>
            )}
            {clip.contexto.sugerencias > 0 && (
              <span className="insignia acento" aria-label={`${clip.contexto.sugerencias} sugerencias de recorte`}>
                ✂ {clip.contexto.sugerencias}
              </span>
            )}
          </p>
        )}

        <p className="tarjeta-clip-fecha">Modificado {formatearFecha(clip.modificado)}</p>

        <div className="tarjeta-clip-acciones">
          <button className="boton pequeno" type="button" onClick={onVer}>
            Ver detalle
          </button>
          <Link className="boton secundario pequeno" href={rutas.revision}>
            Revisar
          </Link>
          <Link className="boton secundario pequeno" href={rutas.editor}>
            Editar
          </Link>
          <button
            className="boton secundario pequeno"
            type="button"
            onClick={onPreparar}
            disabled={!aceptado}
            title={aceptado ? undefined : "Solo los candidatos aceptados tienen contenido."}
          >
            Preparar
          </button>
          <Link className="boton secundario pequeno" href={rutas.exportacion}>
            Exportaciones
          </Link>
          {clip.paquete.estado === "completado" && clip.paquete.paquete_id !== null && (
            <a className="boton secundario pequeno" href={urlDescargaPaquete(clip.paquete.paquete_id)} download>
              ZIP
            </a>
          )}
        </div>
      </div>
    </article>
  );
}
