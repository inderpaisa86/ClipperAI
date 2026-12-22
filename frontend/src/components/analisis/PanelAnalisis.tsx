"use client";

import Link from "next/link";
import { useCallback, useEffect, useMemo, useState } from "react";

import { InformePrecision } from "@/components/analisis/InformePrecision";
import { ListaCandidatos } from "@/components/analisis/ListaCandidatos";
import { SelectorVideo } from "@/components/comun/SelectorVideo";
import { FlujoPublicacion } from "@/components/flujo/FlujoPublicacion";
import { formatearDuracion, formatearFps, formatearResolucion, formatearFecha } from "@/components/videos/formato";
import { formatearDuracion as formatearDuracionClip } from "@/lib/editor/tiempo";
import { obtenerBiblioteca, type RespuestaBiblioteca } from "@/lib/api/biblioteca";
import { obtenerContextoVideo, ETIQUETA_CONTEXTO, type CategoriaContexto, type ContextoVideo } from "@/lib/api/contexto";
import { listarAnalisis } from "@/lib/api/inicio";
import { listarPerfiles, type PerfilDisponible } from "@/lib/api/procesamiento";
import { obtenerProduccion, procesarVideo, type VideoProduccion } from "@/lib/api/produccion";
import type { Analisis, Video } from "@/lib/api/tipos";
import { obtenerVideo } from "@/lib/api/videos";
import {
  ETIQUETA_ESTADO_ETAPA,
  estadisticasDeClips,
  estadoGeneral,
  etapasDeAnalisis,
  fechaDelAnalisis,
  formatearSegundos,
  segundosTotales,
} from "@/lib/analisis/resumen";
import { CATEGORIAS_RECOMENDACION, CLASE_RECOMENDACION, ETIQUETA_RECOMENDACION } from "@/lib/biblioteca/estado";
import { guardarUltimoVideo } from "@/lib/navegacion/ultimoVideo";
import { perfilPorDefecto } from "@/lib/procesamiento/estado";

/** Intervalo de consulta mientras haya trabajos en curso (D-010). */
const INTERVALO_MS = 2000;
/** Máximo que admite el backend por página de biblioteca. Si hay más, se avisa y se enlaza a la biblioteca. */
const TAMANO_CANDIDATOS = 100;

type Props = { proyectoId: number; videoId: number };

type Basicos = { video: Video; analisis: Analisis[]; produccion: VideoProduccion };

function mensajeDe(error: unknown): string {
  return error instanceof Error ? error.message : "Ocurrió un error inesperado.";
}

const CLASE_ETAPA: Record<string, string> = {
  completado: "ok",
  en_progreso: "aviso",
  atencion: "aviso",
  error: "error",
  no_iniciado: "neutral",
  no_disponible: "neutral",
};

export function PanelAnalisis({ proyectoId, videoId }: Props) {
  const [basicos, setBasicos] = useState<Basicos | null>(null);
  const [biblioteca, setBiblioteca] = useState<RespuestaBiblioteca | null>(null);
  const [contexto, setContexto] = useState<ContextoVideo | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [perfiles, setPerfiles] = useState<PerfilDisponible[]>([]);
  const [perfilId, setPerfilId] = useState("");
  const [conContexto, setConContexto] = useState(true);
  const [conTranscripcion, setConTranscripcion] = useState(true);
  const [procesando, setProcesando] = useState(false);
  const [aviso, setAviso] = useState<string | null>(null);

  const cargarBasicos = useCallback(
    () =>
      Promise.all([
        obtenerVideo(videoId),
        listarAnalisis(videoId).catch(() => [] as Analisis[]),
        obtenerProduccion(proyectoId, videoId),
      ]).then(([video, analisis, produccion]) => {
        const datosVideo = produccion.videos[0];
        if (datosVideo === undefined) throw new Error("El video no pertenece a este proyecto.");
        setBasicos({ video, analisis, produccion: datosVideo });
        setError(null);
      }),
    [proyectoId, videoId],
  );

  useEffect(() => {
    let activo = true;
    cargarBasicos().catch((e: unknown) => {
      if (activo) setError(mensajeDe(e));
    });
    return () => {
      activo = false;
    };
  }, [cargarBasicos]);

  const cargado = basicos !== null;
  useEffect(() => {
    if (cargado) guardarUltimoVideo({ proyectoId, videoId });
  }, [cargado, proyectoId, videoId]);

  useEffect(() => {
    listarPerfiles()
      .then((lista) => {
        setPerfiles(lista);
        setPerfilId((actual) => actual || perfilPorDefecto(lista.map((p) => p.id)));
      })
      .catch(() => undefined);
  }, []);

  const enCurso = (basicos?.produccion.en_curso.length ?? 0) > 0;
  useEffect(() => {
    if (!enCurso) return;
    const temporizador = window.setInterval(() => {
      cargarBasicos().catch(() => undefined);
    }, INTERVALO_MS);
    return () => window.clearInterval(temporizador);
  }, [enCurso, cargarBasicos]);

  // Candidatos y contexto se vuelven a leer cuando cambia el estado de alguna etapa, no en cada consulta.
  const huella = basicos?.produccion.etapas.map((e) => `${e.id}:${e.estado}`).join("|") ?? null;
  useEffect(() => {
    if (huella === null) return;
    const control = new AbortController();
    obtenerBiblioteca(
      proyectoId,
      {
        revision: null,
        recomendacion: null,
        banderas: [],
        videoId,
        perfil: null,
        buscar: "",
        orden: "recomendacion",
        descendente: false,
        pagina: 1,
        tamano: TAMANO_CANDIDATOS,
      },
      control.signal,
    )
      .then(setBiblioteca)
      .catch(() => {
        if (!control.signal.aborted) setBiblioteca(null);
      });
    obtenerContextoVideo(videoId)
      .then((c) => {
        if (!control.signal.aborted) setContexto(c);
      })
      .catch(() => {
        if (!control.signal.aborted) setContexto(null);
      });
    return () => control.abort();
  }, [huella, proyectoId, videoId]);

  async function procesar() {
    if (perfilId === "") return;
    setProcesando(true);
    setAviso(null);
    try {
      const r = await procesarVideo(videoId, perfilId, { contexto_visual: conContexto, transcripcion: conTranscripcion });
      const nuevos = r.pasos.filter((p) => p.accion === "iniciado").length;
      const errores = r.pasos.filter((p) => p.accion === "error").map((p) => `${p.paso}: ${p.detalle ?? "error"}`);
      setAviso(
        [nuevos > 0 ? `${nuevos} etapas en cola.` : "No había nada nuevo que encolar.", errores.length > 0 ? `No se pudo iniciar ${errores.join("; ")}.` : ""]
          .filter(Boolean)
          .join(" "),
      );
      await cargarBasicos();
    } catch (e) {
      setError(mensajeDe(e));
    } finally {
      setProcesando(false);
    }
  }

  const etapas = useMemo(
    () =>
      basicos === null
        ? []
        : etapasDeAnalisis({
            video: basicos.produccion,
            analisis: basicos.analisis,
            segundosContexto: contexto?.resumen?.segundos_proceso ?? null,
          }),
    [basicos, contexto],
  );
  const clips = useMemo(
    () =>
      [...(biblioteca?.clips ?? [])].sort(
        (a, b) => b.recomendacion.indice - a.recomendacion.indice || b.puntuacion - a.puntuacion || a.id - b.id,
      ),
    [biblioteca],
  );
  const estadisticas = useMemo(() => estadisticasDeClips(clips), [clips]);

  if (error !== null && basicos === null) return <p className="mensaje-error" role="alert">{error}</p>;
  if (basicos === null) return <p className="texto-secundario">Cargando el análisis…</p>;

  const { video, produccion } = basicos;
  const general = estadoGeneral(etapas);
  const tiempo = segundosTotales(basicos.analisis, contexto?.resumen?.segundos_proceso ?? null);
  const fecha = fechaDelAnalisis(etapas);
  const sinAnalizar = general.etiqueta === "Sin analizar";
  const hayPorHacer = etapas.some((e) => e.estado === "no_iniciado" || e.estado === "error");
  const detectados = produccion.conteos.detectados;
  const siguiente = produccion.siguiente_accion;

  return (
    <div className="modulo">
      <header className="modulo-cabecera">
        <div>
          <p className="modulo-etiqueta">Análisis</p>
          <h1 className="modulo-titulo" title={video.nombre}>{video.nombre}</h1>
        </div>
        <SelectorVideo modulo="analisis" proyectoId={proyectoId} videoId={videoId} />
      </header>

      <FlujoPublicacion videoId={videoId} compacto refresco={produccion.etapas.filter((e) => e.estado === "completado").length} />

      {error !== null && <p className="mensaje-error" role="alert">{error}</p>}

      {/* A. Resumen */}
      <section className="modulo-bloque" aria-labelledby="t-resumen">
        <h2 id="t-resumen" className="modulo-subtitulo">Resumen</h2>
        <dl className="ficha">
          <div><dt>Duración</dt><dd>{formatearDuracion(video.duracion_segundos)}</dd></div>
          <div><dt>Resolución</dt><dd>{formatearResolucion(video.ancho, video.alto)}</dd></div>
          <div><dt>FPS</dt><dd>{formatearFps(video.fps)}</dd></div>
          <div><dt>Fecha del análisis</dt><dd>{fecha !== null ? formatearFecha(fecha) : "Sin análisis completo"}</dd></div>
          <div>
            <dt>Estado</dt>
            <dd><span className={`insignia ${general.clase}`}>{general.etiqueta}</span></dd>
          </div>
          <div>
            <dt>Tiempo de proceso</dt>
            <dd title="Desde que se pidió el análisis de audio y video hasta que terminó, más el contexto visual. Incluye la espera en la cola.">
              {tiempo !== null ? formatearSegundos(tiempo) : "Sin dato"}
            </dd>
          </div>
          <div><dt>Candidatos detectados</dt><dd>{detectados}</dd></div>
          <div><dt>Archivo</dt><dd className="ficha-texto" title={video.nombre_archivo}>{video.nombre_archivo}</dd></div>
        </dl>
        {!video.disponible && (
          <p className="mensaje-error" role="alert">El archivo del video no está disponible en este equipo. Los resultados guardados se conservan.</p>
        )}
      </section>

      {/* B. Progreso */}
      <section className="modulo-bloque" aria-labelledby="t-progreso">
        <div className="modulo-bloque-cabecera">
          <h2 id="t-progreso" className="modulo-subtitulo">Procesamiento</h2>
          {enCurso && <span className="insignia aviso" role="status">Se actualiza cada 2 s</span>}
        </div>
        <ol className="pipeline" aria-label="Etapas del análisis">
          {etapas.map((etapa, indice) => (
            <li key={etapa.id} className="pipeline-etapa" data-estado={etapa.estado} data-etapa={etapa.id}>
              <span className="pipeline-marca" aria-hidden="true">{indice + 1}</span>
              <div className="pipeline-cuerpo">
                <strong>{etapa.titulo}</strong>
                <span className={`insignia ${CLASE_ETAPA[etapa.estado]}`}>
                  {ETIQUETA_ESTADO_ETAPA[etapa.estado]}
                  {etapa.progreso !== null ? ` ${etapa.progreso} %` : ""}
                </span>
                <span className="texto-secundario">{etapa.detalle}</span>
                <span className="texto-secundario pipeline-pie">
                  {etapa.opcional && <span>Opcional</span>}
                  {etapa.segundos !== null && <span title="Incluye el tiempo de espera en la cola">{formatearSegundos(etapa.segundos)}</span>}
                  {etapa.fecha !== null && <time dateTime={etapa.fecha}>{formatearFecha(etapa.fecha)}</time>}
                </span>
                {etapa.estado === "en_progreso" && etapa.progreso !== null && (
                  <progress className="pipeline-barra" max={100} value={etapa.progreso} aria-label={`${etapa.titulo}: ${etapa.progreso} %`} />
                )}
              </div>
            </li>
          ))}
        </ol>

        {(sinAnalizar || hayPorHacer) && (
          <div className="modulo-procesar">
            <label>
              <span>Perfil</span>
              <select value={perfilId} onChange={(e) => setPerfilId(e.target.value)} disabled={procesando || perfiles.length === 0}>
                {perfiles.map((p) => (
                  <option key={p.id} value={p.id}>{p.nombre} {p.version}</option>
                ))}
              </select>
            </label>
            <label className="casilla">
              <input type="checkbox" checked={conContexto} onChange={(e) => setConContexto(e.target.checked)} disabled={procesando} />
              Contexto visual
            </label>
            <label className="casilla">
              <input type="checkbox" checked={conTranscripcion} onChange={(e) => setConTranscripcion(e.target.checked)} disabled={procesando} />
              Transcripción
            </label>
            <button type="button" className="boton" disabled={procesando || perfilId === "" || !video.disponible || enCurso} onClick={() => void procesar()}>
              {procesando ? "Encolando…" : sinAnalizar ? "Analizar video" : "Completar lo que falta"}
            </button>
            <p className="texto-secundario">Lo que ya está hecho o en curso no se repite. Corre en segundo plano: puede salir de esta pantalla.</p>
          </div>
        )}
        {aviso !== null && <p className="texto-secundario" role="status">{aviso}</p>}
      </section>

      {/* C. Resultados */}
      {detectados === 0 && !enCurso ? (
        <section className="vacio-modulo" aria-labelledby="t-vacio">
          <h2 id="t-vacio">Todavía no hay candidatos</h2>
          <p>
            {sinAnalizar
              ? "Este video aún no se ha analizado. Al analizarlo, ClipperAI detecta los momentos con más potencial y los propone como candidatos."
              : "El análisis no produjo candidatos para este video. Revise las etapas de arriba por si alguna terminó con error."}
          </p>
        </section>
      ) : (
        <>
          <section className="modulo-bloque" aria-labelledby="t-resultados">
            <h2 id="t-resultados" className="modulo-subtitulo">Resultados</h2>
            {biblioteca === null ? (
              <p className="texto-secundario">Cargando candidatos…</p>
            ) : (
              <div className="resultados-rejilla">
                <div className="resultado">
                  <h3>Evaluación de los candidatos</h3>
                  <p className="resultado-cifra"><strong>{estadisticas.total}</strong> candidatos · <strong>{estadisticas.recomendados}</strong> recomendados</p>
                  <div className="barra-apilada" role="img" aria-label={CATEGORIAS_RECOMENDACION.map((c) => `${ETIQUETA_RECOMENDACION[c]}: ${estadisticas.porCategoria[c]}`).join(", ")}>
                    {CATEGORIAS_RECOMENDACION.filter((c) => estadisticas.porCategoria[c] > 0).map((c) => (
                      <span key={c} className={`tramo ${CLASE_RECOMENDACION[c]}`} data-categoria={c} style={{ flexGrow: estadisticas.porCategoria[c] }} />
                    ))}
                  </div>
                  <ul className="leyenda-lista">
                    {CATEGORIAS_RECOMENDACION.map((c) => (
                      <li key={c}>
                        <i className={`punto ${CLASE_RECOMENDACION[c]}`} aria-hidden="true" />
                        {ETIQUETA_RECOMENDACION[c]}
                        <strong>{estadisticas.porCategoria[c]}</strong>
                      </li>
                    ))}
                  </ul>
                  <p className="texto-secundario">
                    Revisión: {estadisticas.porRevision.aceptado} aceptados, {estadisticas.porRevision.descartado} descartados, {estadisticas.porRevision.pendiente} pendientes.
                  </p>
                </div>

                <div className="resultado">
                  <h3>Duración de los intervalos</h3>
                  {estadisticas.duraciones === null ? (
                    <p className="texto-secundario">Sin intervalos.</p>
                  ) : (
                    <>
                      <p className="resultado-cifra">
                        <strong>{formatearDuracionClip(estadisticas.duraciones.medianaMs)}</strong> de mediana
                        <span className="texto-secundario"> · de {formatearDuracionClip(estadisticas.duraciones.minimoMs)} a {formatearDuracionClip(estadisticas.duraciones.maximoMs)}</span>
                      </p>
                      <ul className="histograma" aria-label="Candidatos por duración">
                        {estadisticas.duraciones.tramos.map((t) => {
                          const maximo = Math.max(1, ...estadisticas.duraciones!.tramos.map((x) => x.cantidad));
                          return (
                            <li key={t.etiqueta}>
                              <span className="histograma-etiqueta">{t.etiqueta}</span>
                              <span className="histograma-pista"><span style={{ width: `${(t.cantidad / maximo) * 100}%` }} /></span>
                              <strong>{t.cantidad}</strong>
                            </li>
                          );
                        })}
                      </ul>
                    </>
                  )}
                </div>

                <div className="resultado">
                  <h3>Indicadores disponibles</h3>
                  <ul className="indicadores">
                    {etapas
                      .filter((e) => e.id !== "finalizacion" && e.id !== "seleccion")
                      .map((e) => (
                        <li key={e.id}>
                          <i className={`punto ${CLASE_ETAPA[e.estado]}`} aria-hidden="true" />
                          {e.titulo}
                          <span className="texto-secundario">{ETIQUETA_ESTADO_ETAPA[e.estado]}</span>
                        </li>
                      ))}
                  </ul>
                  {contexto?.resumen !== undefined && Object.keys(contexto.resumen.fraccion_por_categoria).length > 0 && (
                    <>
                      <p className="texto-secundario">Contexto visual del video completo</p>
                      <div className="barra-apilada" role="img" aria-label={Object.entries(contexto.resumen.fraccion_por_categoria).map(([c, f]) => `${ETIQUETA_CONTEXTO[c as CategoriaContexto]}: ${Math.round((f ?? 0) * 100)} %`).join(", ")}>
                        {Object.entries(contexto.resumen.fraccion_por_categoria).filter(([, f]) => (f ?? 0) > 0).map(([c, f]) => (
                          <span key={c} className={`tramo contexto-${c}`} style={{ flexGrow: f ?? 0 }} title={`${ETIQUETA_CONTEXTO[c as CategoriaContexto]} ${Math.round((f ?? 0) * 100)} %`} />
                        ))}
                      </div>
                      <ul className="leyenda-lista leyenda-contexto">
                        {Object.entries(contexto.resumen.fraccion_por_categoria).filter(([, f]) => (f ?? 0) > 0).sort(([, a], [, b]) => (b ?? 0) - (a ?? 0)).map(([c, f]) => (
                          <li key={c}><i className={`punto contexto-${c}`} aria-hidden="true" />{ETIQUETA_CONTEXTO[c as CategoriaContexto]}<strong>{Math.round((f ?? 0) * 100)} %</strong></li>
                        ))}
                      </ul>
                    </>
                  )}
                </div>

                <div className="resultado">
                  <h3>Advertencias</h3>
                  {produccion.avisos.length === 0 && estadisticas.advertencias.length === 0 ? (
                    <p className="texto-secundario">Sin advertencias.</p>
                  ) : (
                    <ul className="advertencias">
                      {produccion.avisos.map((a) => (
                        <li key={a}>{a}</li>
                      ))}
                      {estadisticas.advertencias.slice(0, 6).map((a) => (
                        <li key={a.texto}>
                          {a.texto} <span className="texto-secundario">({a.cantidad} {a.cantidad === 1 ? "candidato" : "candidatos"})</span>
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
              </div>
            )}
          </section>

          {/* D. Candidatos */}
          <section className="modulo-bloque" aria-labelledby="t-candidatos">
            <h2 id="t-candidatos" className="modulo-subtitulo">Candidatos detectados</h2>
            {biblioteca === null ? (
              <p className="texto-secundario">Cargando candidatos…</p>
            ) : (
              <>
                <ListaCandidatos proyectoId={proyectoId} clips={clips} />
                {biblioteca.total > clips.length && (
                  <p className="texto-secundario">
                    Se muestran {clips.length} de {biblioteca.total} candidatos. Ver todos en la{" "}
                    <Link href={`/biblioteca?proyecto=${proyectoId}&video=${videoId}`}>biblioteca de clips</Link>.
                  </p>
                )}
              </>
            )}
          </section>
        </>
      )}

      <InformePrecision />

      {/* E. Acciones */}
      <nav className="modulo-acciones" aria-label="Siguientes pasos">
        <p className="texto-secundario">
          <strong>Siguiente paso:</strong> {siguiente.texto}
        </p>
        <div className="fila-acciones">
          <Link className="boton secundario" href={`/biblioteca?proyecto=${proyectoId}&video=${videoId}`}>Selección recomendada</Link>
          <Link className="boton secundario" href={`/biblioteca?proyecto=${proyectoId}`}>Biblioteca de clips</Link>
          <Link className="boton secundario" href={`/proyectos/${proyectoId}/videos/${videoId}/revision`}>Revisar candidatos</Link>
          <Link className="boton" href={`/exportacion?proyecto=${proyectoId}&video=${videoId}`}>Ir a exportación</Link>
        </div>
      </nav>
    </div>
  );
}
