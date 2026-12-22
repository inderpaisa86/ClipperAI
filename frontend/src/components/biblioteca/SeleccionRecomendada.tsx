"use client";

import { useEffect, useState } from "react";

import { TarjetaClip } from "@/components/biblioteca/TarjetaClip";
import { obtenerSeleccion, type ClipBiblioteca, type RespuestaSeleccion } from "@/lib/api/biblioteca";
import { ETIQUETA_RECOMENDACION } from "@/lib/biblioteca/estado";

const MAXIMOS = [5, 10, 15] as const;

type Props = {
  proyectoId: number;
  videoId: number | null;
  /** Cambia cuando la biblioteca vuelve a leer datos (por ejemplo, tras guardar contenido). */
  version: number;
  seleccionadoId: number | null;
  onVer: (clip: ClipBiblioteca) => void;
  onPreparar: (clip: ClipBiblioteca) => void;
};

/**
 * Selección recomendada (D-104): los mejores momentos sin repetir el mismo, con el motivo de cada puesto. Usa las
 * mismas tarjetas, el mismo detalle y las mismas acciones que la biblioteca; solo cambia qué clips se muestran.
 */
export function SeleccionRecomendada({ proyectoId, videoId, version, seleccionadoId, onVer, onPreparar }: Props) {
  const [maximo, setMaximo] = useState<number>(10);
  const [respuesta, setRespuesta] = useState<{ clave: string; datos: RespuestaSeleccion } | null>(null);
  const [error, setError] = useState<string | null>(null);
  const clave = JSON.stringify({ proyectoId, videoId, maximo, version });
  const datos = respuesta?.datos ?? null;
  const cargando = respuesta?.clave !== clave;

  useEffect(() => {
    const control = new AbortController();
    const pedida = JSON.stringify({ proyectoId, videoId, maximo, version });
    obtenerSeleccion(proyectoId, maximo, videoId, control.signal)
      .then((nueva) => {
        setRespuesta({ clave: pedida, datos: nueva });
        setError(null);
      })
      .catch((err: unknown) => {
        if (!control.signal.aborted) setError(err instanceof Error ? err.message : "No se pudo calcular la selección.");
      });
    return () => control.abort();
  }, [proyectoId, videoId, maximo, version]);

  if (error !== null) return <p className="mensaje-error" role="alert">{error}</p>;
  if (datos === null) return <p className="texto-secundario">Calculando la selección…</p>;

  return (
    <section className="seleccion-recomendada" aria-labelledby="titulo-seleccion" aria-busy={cargando}>
      <div className="seleccion-cabecera">
        <div>
          <h2 id="titulo-seleccion">Selección recomendada</h2>
          <p className="texto-secundario">
            Los mejores momentos de {datos.candidatos_evaluados} candidatos, sin repetir el mismo momento ni amontonar
            clips en el mismo tramo del video. Los demás siguen en la biblioteca. Selector {datos.version_selector} ·{" "}
            {datos.milisegundos} ms.
          </p>
        </div>
        <label className="biblioteca-proyecto">
          <span>Como máximo</span>
          <select value={maximo} onChange={(e) => setMaximo(Number(e.target.value))}>
            {MAXIMOS.map((m) => (
              <option key={m} value={m}>
                {m} clips
              </option>
            ))}
          </select>
        </label>
      </div>
      <p className="texto-secundario">
        {(Object.keys(ETIQUETA_RECOMENDACION) as (keyof typeof ETIQUETA_RECOMENDACION)[])
          .map((c) => `${ETIQUETA_RECOMENDACION[c]}: ${datos.por_categoria[c]}`)
          .join(" · ")}
      </p>
      {datos.aviso !== null && <p className="aviso-atencion" role="status">{datos.aviso}</p>}

      {datos.seleccion.length > 0 && (
        <ol className="rejilla-clips lista-seleccion">
          {datos.seleccion.map((e) => (
            <li key={e.id} className="seleccion-item">
              <TarjetaClip
                proyectoId={proyectoId}
                clip={e.clip}
                puesto={e.puesto}
                seleccionado={seleccionadoId === e.id}
                onVer={() => onVer(e.clip)}
                onPreparar={() => onPreparar(e.clip)}
              />
              {e.comparacion !== null && <p className="seleccion-comparacion">{e.comparacion}</p>}
              {e.alternativas.length > 0 && (
                <details className="seleccion-alternativas">
                  <summary>
                    {e.alternativas.length} {e.alternativas.length === 1 ? "alternativa" : "alternativas"} del mismo momento
                  </summary>
                  <ul className="lista-compacta">
                    {e.alternativas.map((a) => (
                      <li key={a.id}>
                        #{a.id} · {ETIQUETA_RECOMENDACION[a.categoria]} (índice {a.indice}). {a.motivo}
                      </li>
                    ))}
                  </ul>
                </details>
              )}
            </li>
          ))}
        </ol>
      )}

      {datos.para_revisar.length > 0 && (
        <details className="seleccion-revisar">
          <summary>
            {datos.para_revisar.length} {datos.para_revisar.length === 1 ? "candidato requiere" : "candidatos requieren"} revisión
            (señales contradictorias o contexto ambiguo)
          </summary>
          <div className="rejilla-clips">
            {datos.para_revisar.map((clip) => (
              <TarjetaClip
                key={clip.id}
                proyectoId={proyectoId}
                clip={clip}
                seleccionado={seleccionadoId === clip.id}
                onVer={() => onVer(clip)}
                onPreparar={() => onPreparar(clip)}
              />
            ))}
          </div>
        </details>
      )}
    </section>
  );
}
