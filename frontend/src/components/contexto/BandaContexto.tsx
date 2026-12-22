"use client";

import { ETIQUETA_CONTEXTO, type CategoriaContexto, type IntervaloContexto } from "@/lib/api/contexto";

type Props = {
  intervalos: IntervaloContexto[];
  inicioMs: number;
  finMs: number;
  /** Texto accesible de la banda. */
  etiqueta: string;
  formatear: (ms: number) => string;
};

const ORDEN_LEYENDA: CategoriaContexto[] = ["gameplay", "menu", "resultados", "transicion", "transporte", "negro", "desconocido"];

/** Banda horizontal con los intervalos de contexto entre `inicioMs` y `finMs`. Solo muestra datos del backend. */
export function BandaContexto({ intervalos, inicioMs, finMs, etiqueta, formatear }: Props) {
  const total = Math.max(1, finMs - inicioMs);
  const visibles = intervalos
    .map((i) => ({ ...i, a: Math.max(i.inicio_ms, inicioMs), b: Math.min(i.fin_ms, finMs) }))
    .filter((i) => i.b > i.a);
  const presentes = ORDEN_LEYENDA.filter((c) => visibles.some((i) => i.categoria === c));
  return (
    <div className="banda-contexto-bloque">
      <div className="banda-contexto" role="list" aria-label={etiqueta}>
        {visibles.map((i) => (
          <span
            key={`${i.inicio_ms}-${i.categoria}`}
            role="listitem"
            className={`banda-tramo contexto-${i.categoria}${i.incierto ? " incierto" : ""}`}
            style={{ left: `${((i.a - inicioMs) / total) * 100}%`, width: `${((i.b - i.a) / total) * 100}%` }}
            title={`${ETIQUETA_CONTEXTO[i.categoria]} · confianza ${i.confianza} · ${formatear(i.inicio_ms)}–${formatear(i.fin_ms)}\n${i.senales.join("; ")}`}
            aria-label={`${ETIQUETA_CONTEXTO[i.categoria]}, confianza ${i.confianza}, de ${formatear(i.inicio_ms)} a ${formatear(i.fin_ms)}`}
          />
        ))}
      </div>
      {presentes.length > 0 && (
        <div className="banda-leyenda">
          {presentes.map((c) => (
            <span key={c} className="editor-leyenda-item">
              <i className={`banda-muestra contexto-${c}`} aria-hidden="true" />
              {ETIQUETA_CONTEXTO[c]}
            </span>
          ))}
          <span className="editor-leyenda-item">
            <i className="banda-muestra incierto contexto-desconocido" aria-hidden="true" />
            Rayado: confianza baja
          </span>
        </div>
      )}
    </div>
  );
}
