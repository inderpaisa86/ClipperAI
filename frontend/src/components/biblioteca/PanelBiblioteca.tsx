"use client";

import { useRouter } from "next/navigation";
import { useCallback, useEffect, useMemo, useState } from "react";

import { DetalleClip } from "@/components/biblioteca/DetalleClip";
import { SeleccionRecomendada } from "@/components/biblioteca/SeleccionRecomendada";
import { TarjetaClip } from "@/components/biblioteca/TarjetaClip";
import {
  obtenerBiblioteca,
  type Bandera,
  type ClipBiblioteca,
  type ConsultaBiblioteca,
  type IndicadoresBiblioteca,
  type RespuestaBiblioteca,
} from "@/lib/api/biblioteca";
import { listarProyectos } from "@/lib/api/proyectos";
import type { EstadoRevision, Proyecto } from "@/lib/api/tipos";
import { BANDERAS, CATEGORIAS_RECOMENDACION, ETIQUETA_RECOMENDACION, ORDENES } from "@/lib/biblioteca/estado";

const TAMANO_PAGINA = 24;
const ESPERA_BUSQUEDA_MS = 300;

const CONSULTA_INICIAL: ConsultaBiblioteca = {
  revision: null,
  recomendacion: null,
  banderas: [],
  videoId: null,
  perfil: null,
  buscar: "",
  orden: "recomendacion",
  descendente: false,
  pagina: 1,
  tamano: TAMANO_PAGINA,
};

type Indicador = {
  clave: Exclude<keyof IndicadoresBiblioteca, "por_recomendacion">;
  nombre: string;
  /** Filtro que aplica al pulsarlo. */
  revision?: EstadoRevision;
  bandera?: Bandera;
};

const INDICADORES: readonly Indicador[] = [
  { clave: "total", nombre: "Candidatos" },
  { clave: "pendientes", nombre: "Pendientes", revision: "pendiente" },
  { clave: "aceptados", nombre: "Aceptados", revision: "aceptado" },
  { clave: "descartados", nombre: "Descartados", revision: "descartado" },
  { clave: "editados", nombre: "Editados", bandera: "editado" },
  { clave: "exportados", nombre: "Exportados", bandera: "exportado" },
  { clave: "contenido_preparado", nombre: "Publicaciones preparadas", bandera: "contenido" },
  { clave: "con_paquete", nombre: "En un paquete", bandera: "paquete" },
];

const REVISIONES: readonly { id: EstadoRevision | null; nombre: string }[] = [
  { id: null, nombre: "Todos" },
  { id: "pendiente", nombre: "Pendientes" },
  { id: "aceptado", nombre: "Aceptados" },
  { id: "descartado", nombre: "Descartados" },
];

type Props = { proyectoInicial: number | null; videoInicial?: number | null };

export function PanelBiblioteca({ proyectoInicial, videoInicial = null }: Props) {
  const router = useRouter();
  const [proyectos, setProyectos] = useState<Proyecto[] | null>(null);
  const [proyectoId, setProyectoId] = useState<number | null>(proyectoInicial);
  const [consulta, setConsulta] = useState<ConsultaBiblioteca>({ ...CONSULTA_INICIAL, videoId: videoInicial });
  const [busqueda, setBusqueda] = useState("");
  const [respuesta, setRespuesta] = useState<{ clave: string; datos: RespuestaBiblioteca } | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [detalle, setDetalle] = useState<{ id: number; preparar: boolean; clip?: ClipBiblioteca } | null>(null);
  // La biblioteca abre en la selección recomendada (D-104); "Todos los candidatos" conserva la vista anterior.
  const [vista, setVista] = useState<"seleccion" | "todos">("seleccion");
  const [version, setVersion] = useState(0);
  // Clave de lo que se pide ahora. Mientras no llegue su respuesta se sigue mostrando la anterior, marcada como
  // "Actualizando", sin bloquear la pantalla.
  const clave = JSON.stringify({ proyectoId, consulta, version });
  const datos = respuesta?.datos ?? null;
  const cargando = proyectoId !== null && respuesta?.clave !== clave;

  useEffect(() => {
    let activo = true;
    listarProyectos()
      .then((lista) => {
        if (!activo) return;
        setProyectos(lista);
        // Sin proyecto en la URL se abre el primero que tenga videos.
        setProyectoId((actual) => actual ?? (lista.find((p) => p.cantidad_videos > 0) ?? lista[0])?.id ?? null);
      })
      .catch((err: unknown) => {
        if (activo) setError(mensajeDe(err));
      });
    return () => {
      activo = false;
    };
  }, []);

  // La búsqueda espera a que se deje de escribir para no pedir una respuesta por tecla.
  useEffect(() => {
    const temporizador = window.setTimeout(() => {
      setConsulta((c) => (c.buscar === busqueda ? c : { ...c, buscar: busqueda, pagina: 1 }));
    }, ESPERA_BUSQUEDA_MS);
    return () => window.clearTimeout(temporizador);
  }, [busqueda]);

  useEffect(() => {
    if (proyectoId === null) return;
    const control = new AbortController();
    const pedida = JSON.stringify({ proyectoId, consulta, version });
    obtenerBiblioteca(proyectoId, consulta, control.signal)
      .then((nueva) => {
        setRespuesta({ clave: pedida, datos: nueva });
        setError(null);
      })
      .catch((err: unknown) => {
        if (!control.signal.aborted) setError(mensajeDe(err));
      });
    return () => control.abort();
  }, [proyectoId, consulta, version]);

  const elegirProyecto = useCallback(
    (id: number) => {
      setProyectoId(id);
      setConsulta(CONSULTA_INICIAL);
      setBusqueda("");
      setDetalle(null);
      setRespuesta(null);
      router.replace(`/biblioteca?proyecto=${id}`, { scroll: false });
    },
    [router],
  );

  const cambiar = (parcial: Partial<ConsultaBiblioteca>) => setConsulta((c) => ({ ...c, pagina: 1, ...parcial }));
  const alternarBandera = (bandera: Bandera) =>
    cambiar({
      banderas: consulta.banderas.includes(bandera)
        ? consulta.banderas.filter((b) => b !== bandera)
        : [...consulta.banderas, bandera],
    });
  const aplicarIndicador = (indicador: Indicador) => {
    if (indicador.revision !== undefined) cambiar({ revision: indicador.revision, banderas: [] });
    else if (indicador.bandera !== undefined) cambiar({ revision: null, banderas: [indicador.bandera] });
    else cambiar({ revision: null, banderas: [] });
  };
  const hayFiltros =
    consulta.revision !== null ||
    consulta.recomendacion !== null ||
    consulta.banderas.length > 0 ||
    consulta.videoId !== null ||
    consulta.perfil !== null ||
    busqueda !== "";

  // El detalle puede abrirse desde la selección recomendada, con un clip que no está en la página actual.
  const clipDetalle = useMemo(
    () => (detalle === null ? null : (datos?.clips.find((c) => c.id === detalle.id) ?? detalle.clip ?? null)),
    [datos, detalle],
  );
  const cerrarDetalle = useCallback(() => setDetalle(null), []);
  const proyectoActual = proyectos?.find((p) => p.id === proyectoId) ?? null;

  return (
    <section className="biblioteca-clips" aria-labelledby="titulo-biblioteca">
      <header className="biblioteca-clips-cabecera">
        <div>
          <h1 id="titulo-biblioteca">Biblioteca de clips</h1>
          <p className="texto-secundario">
            Todos los candidatos del proyecto con el estado real de cada etapa. Las acciones abren las pantallas de
            revisión, edición, preparación y exportación.
          </p>
        </div>
        <label className="biblioteca-proyecto">
          <span>Proyecto</span>
          <select
            value={proyectoId ?? ""}
            onChange={(e) => elegirProyecto(Number(e.target.value))}
            disabled={proyectos === null || proyectos.length === 0}
          >
            {proyectos === null && <option value="">Cargando…</option>}
            {proyectos?.length === 0 && <option value="">No hay proyectos</option>}
            {proyectos?.map((p) => (
              <option key={p.id} value={p.id}>
                {p.nombre} ({p.cantidad_videos} {p.cantidad_videos === 1 ? "video" : "videos"})
              </option>
            ))}
          </select>
        </label>
      </header>

      {error !== null && <p className="mensaje-error" role="alert">{error}</p>}
      {proyectos !== null && proyectos.length === 0 && (
        <p className="texto-secundario">Cree un proyecto e importe un video para empezar.</p>
      )}

      {datos !== null && (
        <>
          <ul className="biblioteca-indicadores" aria-label={`Resumen de ${proyectoActual?.nombre ?? "el proyecto"}`}>
            {INDICADORES.map((ind) => {
              const activo =
                (ind.revision !== undefined && consulta.revision === ind.revision && consulta.banderas.length === 0) ||
                (ind.bandera !== undefined && consulta.revision === null && consulta.banderas.length === 1 && consulta.banderas[0] === ind.bandera) ||
                (ind.clave === "total" && consulta.revision === null && consulta.banderas.length === 0);
              return (
                <li key={ind.clave}>
                  <button
                    type="button"
                    className="indicador-biblioteca"
                    aria-pressed={activo}
                    onClick={() => aplicarIndicador(ind)}
                    title="Filtrar por este indicador"
                  >
                    <span className="indicador-valor">{datos.indicadores[ind.clave]}</span>
                    <span className="indicador-nombre">{ind.nombre}</span>
                  </button>
                </li>
              );
            })}
          </ul>
          {datos.indicadores.requieren_atencion > 0 && (
            <p className="aviso-atencion" role="status">
              {datos.indicadores.requieren_atencion}{" "}
              {datos.indicadores.requieren_atencion === 1 ? "clip requiere" : "clips requieren"} atención: exportación o
              paquete con otros límites, o texto sin generar.
            </p>
          )}

          <div className="segmentado vista-biblioteca" role="group" aria-label="Vista">
            <button type="button" aria-pressed={vista === "seleccion"} onClick={() => setVista("seleccion")}>
              Selección recomendada
            </button>
            <button type="button" aria-pressed={vista === "todos"} onClick={() => setVista("todos")}>
              Todos los candidatos
            </button>
          </div>

          {vista === "seleccion" && consulta.videoId !== null && (
            // La vista recomendada no muestra los filtros: si llegó filtrada por video (D-105), se dice y se puede quitar.
            <p className="texto-secundario filtro-video-activo" role="status">
              Solo el video <strong>{datos.videos.find((v) => v.id === consulta.videoId)?.nombre ?? consulta.videoId}</strong>.{" "}
              <button type="button" className="boton secundario pequeno" onClick={() => cambiar({ videoId: null })}>
                Ver todos los videos
              </button>
            </p>
          )}
          {vista === "seleccion" ? (
            <SeleccionRecomendada
              proyectoId={datos.proyecto.id}
              videoId={consulta.videoId}
              version={version}
              seleccionadoId={detalle?.id ?? null}
              onVer={(clip) => setDetalle({ id: clip.id, preparar: false, clip })}
              onPreparar={(clip) => setDetalle({ id: clip.id, preparar: true, clip })}
            />
          ) : (
          <>
          <div className="biblioteca-filtros" role="search" aria-label="Filtros de la biblioteca">
            <div className="segmentado" role="group" aria-label="Recomendación">
              <button
                type="button"
                aria-pressed={consulta.recomendacion === null}
                onClick={() => cambiar({ recomendacion: null })}
              >
                Todas
              </button>
              {CATEGORIAS_RECOMENDACION.map((c) => (
                <button
                  key={c}
                  type="button"
                  aria-pressed={consulta.recomendacion === c}
                  onClick={() => cambiar({ recomendacion: c })}
                >
                  {ETIQUETA_RECOMENDACION[c]} ({datos.indicadores.por_recomendacion[c]})
                </button>
              ))}
            </div>
            <div className="segmentado" role="group" aria-label="Estado de revisión">
              {REVISIONES.map((r) => (
                <button
                  key={r.nombre}
                  type="button"
                  aria-pressed={consulta.revision === r.id}
                  onClick={() => cambiar({ revision: r.id })}
                >
                  {r.nombre}
                </button>
              ))}
            </div>
            <div className="fichas" role="group" aria-label="Condiciones (se combinan)">
              {BANDERAS.map((b) => (
                <button
                  key={b.id}
                  type="button"
                  className="ficha"
                  aria-pressed={consulta.banderas.includes(b.id)}
                  onClick={() => alternarBandera(b.id)}
                >
                  {b.nombre}
                </button>
              ))}
            </div>
            <div className="biblioteca-controles">
              <label>
                <span>Buscar por número</span>
                <input
                  type="text"
                  inputMode="numeric"
                  placeholder="Ej. 34"
                  value={busqueda}
                  onChange={(e) => setBusqueda(e.target.value.replace(/\D/g, "").slice(0, 10))}
                />
              </label>
              {datos.videos.length > 1 && (
                <label>
                  <span>Video</span>
                  <select
                    value={consulta.videoId ?? ""}
                    onChange={(e) => cambiar({ videoId: e.target.value === "" ? null : Number(e.target.value) })}
                  >
                    <option value="">Todos</option>
                    {datos.videos.map((v) => (
                      <option key={v.id} value={v.id}>
                        {v.nombre}
                      </option>
                    ))}
                  </select>
                </label>
              )}
              {datos.perfiles.length > 1 && (
                <label>
                  <span>Perfil</span>
                  <select value={consulta.perfil ?? ""} onChange={(e) => cambiar({ perfil: e.target.value || null })}>
                    <option value="">Todos</option>
                    {datos.perfiles.map((p) => (
                      <option key={p} value={p}>
                        {p}
                      </option>
                    ))}
                  </select>
                </label>
              )}
              <label>
                <span>Ordenar por</span>
                <select
                  value={consulta.orden}
                  onChange={(e) => cambiar({ orden: e.target.value as ConsultaBiblioteca["orden"] })}
                >
                  {ORDENES.map((o) => (
                    <option key={o.id} value={o.id}>
                      {o.nombre}
                    </option>
                  ))}
                </select>
              </label>
              <button
                type="button"
                className="boton secundario pequeno"
                aria-label={consulta.descendente ? "Orden descendente. Cambiar a ascendente" : "Orden ascendente. Cambiar a descendente"}
                onClick={() => cambiar({ descendente: !consulta.descendente })}
              >
                {consulta.descendente ? "↓ Desc." : "↑ Asc."}
              </button>
              {hayFiltros && (
                <button
                  type="button"
                  className="boton secundario pequeno"
                  onClick={() => {
                    setBusqueda("");
                    setConsulta({ ...CONSULTA_INICIAL, orden: consulta.orden, descendente: consulta.descendente });
                  }}
                >
                  Quitar filtros
                </button>
              )}
            </div>
          </div>

          <p className="texto-secundario biblioteca-total" role="status" aria-live="polite">
            {cargando ? "Actualizando… " : ""}
            {datos.total} {datos.total === 1 ? "clip" : "clips"}
            {hayFiltros ? " con los filtros elegidos" : ""}
            {datos.paginas > 1 ? ` · página ${datos.pagina} de ${datos.paginas}` : ""}
          </p>

          {datos.clips.length === 0 ? (
            <p className="biblioteca-vacia">
              {datos.indicadores.total === 0
                ? "Este proyecto todavía no tiene candidatos. Analice un video y genere candidatos desde la revisión."
                : "Ningún clip cumple los filtros elegidos."}
            </p>
          ) : (
            <div className="rejilla-clips" aria-busy={cargando}>
              {datos.clips.map((clip) => (
                <TarjetaClip
                  key={clip.id}
                  proyectoId={datos.proyecto.id}
                  clip={clip}
                  seleccionado={detalle?.id === clip.id}
                  onVer={() => setDetalle({ id: clip.id, preparar: false })}
                  onPreparar={() => setDetalle({ id: clip.id, preparar: true })}
                />
              ))}
            </div>
          )}

          {datos.paginas > 1 && (
            <nav className="paginacion" aria-label="Páginas">
              <button
                type="button"
                className="boton secundario pequeno"
                disabled={datos.pagina <= 1}
                onClick={() => setConsulta((c) => ({ ...c, pagina: c.pagina - 1 }))}
              >
                Anterior
              </button>
              <span>
                Página {datos.pagina} de {datos.paginas}
              </span>
              <button
                type="button"
                className="boton secundario pequeno"
                disabled={datos.pagina >= datos.paginas}
                onClick={() => setConsulta((c) => ({ ...c, pagina: c.pagina + 1 }))}
              >
                Siguiente
              </button>
            </nav>
          )}
          </>
          )}
        </>
      )}
      {datos === null && proyectoId !== null && error === null && <p className="texto-secundario">Cargando la biblioteca…</p>}

      {clipDetalle !== null && detalle !== null && datos !== null && (
        <DetalleClip
          key={clipDetalle.id}
          proyectoId={datos.proyecto.id}
          clip={clipDetalle}
          prepararAlAbrir={detalle.preparar}
          onCerrar={cerrarDetalle}
          onCambio={() => setVersion((v) => v + 1)}
        />
      )}
    </section>
  );
}

function mensajeDe(error: unknown): string {
  return error instanceof Error ? error.message : "Error inesperado.";
}
