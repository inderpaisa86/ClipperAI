"use client";

import Link from "next/link";
import { useState } from "react";

import { formatearTiempoMs } from "@/components/revision/revision";
import { urlMiniaturaVideo } from "@/lib/api/analisis";
import type { CategoriaRecomendacion, ClipBiblioteca } from "@/lib/api/biblioteca";
import { ETIQUETA_CONTEXTO } from "@/lib/api/contexto";
import {
  CATEGORIAS_RECOMENDACION,
  CLASE_RECOMENDACION,
  CLASE_REVISION,
  ETIQUETA_RECOMENDACION,
  ETIQUETA_REVISION,
  rutasDeClip,
} from "@/lib/biblioteca/estado";
import { formatearDuracion } from "@/lib/editor/tiempo";

type Props = {
  proyectoId: number;
  clips: readonly ClipBiblioteca[];
};

/**
 * Candidatos del video con lo que ya calculó el backend: recomendación, señales, advertencias y estado de revisión.
 * No puntúa ni ordena por criterio propio: el orden viene de la recomendación existente.
 */
export function ListaCandidatos({ proyectoId, clips }: Props) {
  const [categoria, setCategoria] = useState<CategoriaRecomendacion | null>(null);
  const [abierto, setAbierto] = useState<number | null>(null);

  const visibles = categoria === null ? clips : clips.filter((c) => c.recomendacion.categoria === categoria);

  return (
    <div className="candidatos">
      <div className="segmentado candidatos-filtro" role="group" aria-label="Filtrar por recomendación">
        <button type="button" aria-pressed={categoria === null} onClick={() => setCategoria(null)}>
          Todos ({clips.length})
        </button>
        {CATEGORIAS_RECOMENDACION.map((c) => {
          const cantidad = clips.filter((clip) => clip.recomendacion.categoria === c).length;
          return (
            <button key={c} type="button" aria-pressed={categoria === c} disabled={cantidad === 0} onClick={() => setCategoria(c)}>
              {ETIQUETA_RECOMENDACION[c]} ({cantidad})
            </button>
          );
        })}
      </div>

      {visibles.length === 0 ? (
        <p className="texto-secundario">No hay candidatos en esta categoría.</p>
      ) : (
        <ul className="candidatos-lista">
          {visibles.map((clip) => {
            const r = clip.recomendacion;
            const rutas = rutasDeClip(proyectoId, clip);
            const advertencias = [...r.advertencias, ...(clip.contexto?.disponible === true ? clip.contexto.advertencias : [])];
            const detalleAbierto = abierto === clip.id;
            return (
              <li key={clip.id} className="candidato" data-abierto={detalleAbierto ? "true" : undefined}>
                <div className="candidato-miniatura">
                  {clip.fotograma_ms !== null ? (
                    // Fotograma del análisis ya guardado: no se abre el video para generar la miniatura.
                    // eslint-disable-next-line @next/next/no-img-element
                    <img src={urlMiniaturaVideo(clip.video_id, clip.fotograma_ms)} alt="" loading="lazy" decoding="async" />
                  ) : (
                    <span className="miniatura-vacia">Sin miniatura</span>
                  )}
                </div>

                <div className="candidato-principal">
                  <div className="candidato-linea">
                    <strong>#{clip.id}</strong>
                    <span className="texto-secundario">
                      {formatearTiempoMs(clip.limites.inicio_ms)}–{formatearTiempoMs(clip.limites.fin_ms)} · {formatearDuracion(clip.limites.duracion_ms)}
                    </span>
                    {clip.limites.editado && <span className="insignia acento">Editado</span>}
                  </div>
                  <div className="candidato-linea">
                    <span className={`insignia ${CLASE_RECOMENDACION[r.categoria]}`}>{ETIQUETA_RECOMENDACION[r.categoria]}</span>
                    <span className={`insignia ${CLASE_REVISION[clip.estado_revision]}`}>{ETIQUETA_REVISION[clip.estado_revision]}</span>
                    {clip.contexto?.disponible === true && (
                      <span className="texto-secundario" title={`Confianza del contexto: ${clip.contexto.confianza}`}>
                        {ETIQUETA_CONTEXTO[clip.contexto.predominante]} · {Math.round(clip.contexto.fraccion_gameplay * 100)} % gameplay
                      </span>
                    )}
                  </div>
                  {advertencias[0] !== undefined && (
                    <p className="candidato-aviso">
                      ⚠ {advertencias[0]}
                      {advertencias.length > 1 && <span className="texto-secundario"> (+{advertencias.length - 1})</span>}
                    </p>
                  )}
                  {detalleAbierto && (
                    <div className="candidato-detalle">
                      <div>
                        <h4>Señales que lo justifican</h4>
                        {r.razones.length > 0 ? (
                          <ul>{r.razones.map((t) => <li key={t}>{t}</li>)}</ul>
                        ) : (
                          <p className="texto-secundario">Sin señales registradas.</p>
                        )}
                      </div>
                      {(r.falta.length > 0 || advertencias.length > 0) && (
                        <div>
                          <h4>Advertencias y datos que faltan</h4>
                          <ul>
                            {advertencias.map((t) => <li key={`a-${t}`}>{t}</li>)}
                            {r.falta.map((t) => <li key={`f-${t}`}>{t}</li>)}
                          </ul>
                        </div>
                      )}
                      <p className="texto-secundario">{r.siguiente_paso}</p>
                    </div>
                  )}
                </div>

                <div className="candidato-puntuacion" title={`Puntuación del candidato ${clip.puntuacion.toFixed(1)}. Índice de recomendación ${r.indice} sobre 100, confianza ${r.confianza}.`}>
                  <strong>{clip.puntuacion.toFixed(1).replace(".", ",")}</strong>
                  <span className="texto-secundario">puntuación</span>
                  <span className="texto-secundario">índice {r.indice}</span>
                </div>

                <div className="candidato-acciones">
                  <button type="button" className="boton secundario pequeno" aria-expanded={detalleAbierto} onClick={() => setAbierto(detalleAbierto ? null : clip.id)}>
                    {detalleAbierto ? "Ocultar señales" : "Ver señales"}
                  </button>
                  <Link className="boton secundario pequeno" href={rutas.revision}>Revisar</Link>
                  <Link className="boton secundario pequeno" href={rutas.editor}>Editar</Link>
                </div>
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}
