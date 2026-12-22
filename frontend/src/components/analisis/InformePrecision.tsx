"use client";

import { useEffect, useState } from "react";

import { obtenerBiblioteca, type ClipBiblioteca } from "@/lib/api/biblioteca";
import { listarProyectos } from "@/lib/api/proyectos";
import { informePrecision } from "@/lib/analisis/precision";
import { CLASE_RECOMENDACION, ETIQUETA_RECOMENDACION } from "@/lib/biblioteca/estado";

const TAMANO_PAGINA = 100;
const MAXIMO_PAGINAS = 10;

const porcentaje = (v: number | null) => (v === null ? "—" : `${Math.round(v * 100)} %`);

/** Todos los clips de todos los proyectos, página a página. Solo lectura. */
async function cargarClips(signal: AbortSignal): Promise<ClipBiblioteca[]> {
  const proyectos = (await listarProyectos()).filter((p) => p.cantidad_videos > 0);
  const clips: ClipBiblioteca[] = [];
  for (const p of proyectos) {
    for (let pagina = 1; pagina <= MAXIMO_PAGINAS; pagina += 1) {
      const r = await obtenerBiblioteca(
        p.id,
        { revision: null, recomendacion: null, banderas: [], videoId: null, perfil: null, buscar: "", orden: "id", descendente: false, pagina, tamano: TAMANO_PAGINA },
        signal,
      );
      clips.push(...r.clips);
      if (pagina >= r.paginas) break;
    }
  }
  return clips;
}

/**
 * Cuánto coincide la recomendación del selector con lo que la persona aceptó o descartó, en todos los videos.
 * Es un informe de lectura: no cambia ningún criterio del selector.
 */
export function InformePrecision() {
  const [abierto, setAbierto] = useState(false);
  const [clips, setClips] = useState<ClipBiblioteca[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!abierto || clips !== null) return;
    const control = new AbortController();
    cargarClips(control.signal)
      .then(setClips)
      .catch((e: unknown) => {
        if (!control.signal.aborted) setError(e instanceof Error ? e.message : "No se pudo calcular el informe.");
      });
    return () => control.abort();
  }, [abierto, clips]);

  const informe = clips !== null ? informePrecision(clips) : null;

  return (
    <details className="modulo-bloque informe-precision" onToggle={(e) => setAbierto((e.currentTarget as HTMLDetailsElement).open)}>
      <summary className="modulo-subtitulo">Precisión de la recomendación (todos los videos)</summary>
      {error !== null && <p className="mensaje-error" role="alert">{error}</p>}
      {abierto && informe === null && error === null && <p className="texto-secundario">Calculando…</p>}
      {informe !== null && (
        <>
          <p className="texto-secundario">
            Compara lo que el selector recomendó con lo que usted aceptó o descartó al revisar. Aceptar es su decisión, no una medida objetiva de calidad.
            Solo cuentan clips ya decididos ({informe.decididos} de {informe.totalClips}).
          </p>
          {!informe.concluyente && (
            <p className="mensaje-aviso" role="status">
              Muestra pequeña: hay {informe.decididos} decisiones y se necesitan al menos {informe.minimoConcluyente} de varios videos para sacar conclusiones. Estos porcentajes son orientativos.
            </p>
          )}
          <div className="tabla-contenedor">
            <table className="tabla">
              <thead>
                <tr>
                  <th scope="col">Recomendación</th>
                  <th scope="col">Aceptados</th>
                  <th scope="col">Descartados</th>
                  <th scope="col">Pendientes</th>
                  <th scope="col">Aceptación</th>
                </tr>
              </thead>
              <tbody>
                {informe.filas.map((f) => (
                  <tr key={f.categoria}>
                    <td><span className={`insignia ${CLASE_RECOMENDACION[f.categoria]}`}>{ETIQUETA_RECOMENDACION[f.categoria]}</span></td>
                    <td>{f.aceptados}</td>
                    <td>{f.descartados}</td>
                    <td>{f.pendientes}</td>
                    <td>{porcentaje(f.tasaAceptacion)}{f.decididos > 0 ? <span className="texto-secundario"> de {f.decididos}</span> : null}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <ul className="advertencias">
            <li>Referencia: sin mirar la recomendación, usted aceptó {porcentaje(informe.tasaBase)} de lo decidido. Una recomendación útil debería acertar claramente por encima de eso.</li>
            <li>Recomendados (muy prometedor y prometedor): {informe.recomendados.aceptados} aceptados de {informe.recomendados.decididos} decididos.</li>
            <li>Descartes anticipados: {informe.descartesAnticipados.anticipados} de {informe.descartesAnticipados.descartados} descartados estaban marcados como poco prometedores.</li>
            <li>Aceptados que el selector no recomendó: {informe.aceptadosNoRecomendados.noRecomendados} de {informe.aceptadosNoRecomendados.aceptados}. Si es alto, el selector se queda corto.</li>
            <li>No mide los momentos buenos que el detector nunca propuso. Eso requiere marcarlos a mano en algunos videos.</li>
          </ul>
        </>
      )}
    </details>
  );
}
