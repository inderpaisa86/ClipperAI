"use client";

import Link from "next/link";
import { useCallback, useEffect, useMemo, useState } from "react";

import { SelectorVideo } from "@/components/comun/SelectorVideo";
import { FormularioProcesar } from "@/components/procesamiento/FormularioProcesar";
import { formatearDuracion, formatearFecha } from "@/components/videos/formato";
import { etapasDeAnalisis, formatearSegundos, segundosTotales } from "@/lib/analisis/resumen";
import { listarFotogramasVideo, urlMiniaturaVideo } from "@/lib/api/analisis";
import { obtenerContextoVideo, type ContextoVideo } from "@/lib/api/contexto";
import { listarAnalisis } from "@/lib/api/inicio";
import { obtenerProduccion, type VideoProduccion } from "@/lib/api/produccion";
import type { Analisis, Video } from "@/lib/api/tipos";
import { obtenerVideo } from "@/lib/api/videos";
import { guardarUltimoVideo } from "@/lib/navegacion/ultimoVideo";
import {
  ETIQUETA_SITUACION,
  ETIQUETA_VISIBLE,
  QUE_HACE,
  estadoVisible,
  etapaActual,
  etapasSolicitadas,
  formatearTranscurrido,
  inicioEnCursoMs,
  progresoReal,
  situacionGeneral,
} from "@/lib/procesamiento/pantalla";

/** Intervalo de consulta mientras haya trabajos en curso (D-010). Con fallos seguidos se espacia hasta 10 s. */
const INTERVALO_MS = 2000;
const INTERVALO_MAXIMO_MS = 10_000;

type Props = { proyectoId: number; videoId: number };
type Basicos = { video: Video; analisis: Analisis[]; produccion: VideoProduccion };

const CLASE_INSIGNIA: Record<string, string> = {
  completada: "ok",
  parcial: "aviso",
  procesando: "aviso",
  en_cola: "neutral",
  error: "error",
  pendiente: "neutral",
  no_solicitada: "neutral",
};

export function PantallaProcesamiento({ proyectoId, videoId }: Props) {
  const [basicos, setBasicos] = useState<Basicos | null>(null);
  const [contexto, setContexto] = useState<ContextoVideo | null>(null);
  const [fotogramaMs, setFotogramaMs] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [sinConexion, setSinConexion] = useState(false);
  const [aviso, setAviso] = useState<string | null>(null);
  const [ahora, setAhora] = useState(() => Date.now());

  const cargar = useCallback(
    () =>
      Promise.all([
        obtenerVideo(videoId),
        listarAnalisis(videoId).catch(() => [] as Analisis[]),
        obtenerProduccion(proyectoId, videoId),
      ]).then(([video, analisis, respuesta]) => {
        const produccion = respuesta.videos[0];
        if (produccion === undefined) throw new Error("El video no pertenece a este proyecto.");
        setBasicos({ video, analisis, produccion });
        setError(null);
      }),
    [proyectoId, videoId],
  );

  // Estado inicial: sirve igual al entrar, al actualizar el navegador y al volver, porque todo sale del servidor.
  useEffect(() => {
    let activo = true;
    cargar().catch((e: unknown) => {
      if (activo) setError(e instanceof Error ? e.message : "No se pudo leer el estado.");
    });
    return () => {
      activo = false;
    };
  }, [cargar]);

  const cargado = basicos !== null;
  useEffect(() => {
    if (cargado) guardarUltimoVideo({ proyectoId, videoId });
  }, [cargado, proyectoId, videoId]);

  const enCurso = (basicos?.produccion.en_curso.length ?? 0) > 0;

  // Consulta mientras algo siga en el servidor. Pausa con la pestaña oculta y espacia los reintentos si falla.
  useEffect(() => {
    if (!enCurso) return;
    let vivo = true;
    let fallos = 0;
    let temporizador = 0;
    const programar = () => {
      if (!vivo) return;
      const espera = Math.min(INTERVALO_MAXIMO_MS, INTERVALO_MS * 2 ** Math.min(fallos, 3));
      temporizador = window.setTimeout(paso, espera);
    };
    const paso = () => {
      if (!vivo) return;
      if (document.visibilityState === "hidden") {
        programar();
        return;
      }
      cargar()
        .then(() => {
          fallos = 0;
          if (vivo) setSinConexion(false);
        })
        .catch(() => {
          fallos += 1;
          if (vivo) setSinConexion(true);
        })
        .finally(programar);
    };
    const alVolver = () => {
      if (document.visibilityState === "visible") {
        window.clearTimeout(temporizador);
        paso();
      }
    };
    document.addEventListener("visibilitychange", alVolver);
    programar();
    return () => {
      vivo = false;
      window.clearTimeout(temporizador);
      document.removeEventListener("visibilitychange", alVolver);
    };
  }, [enCurso, cargar]);

  // El reloj del tiempo transcurrido solo corre mientras hay trabajo en curso.
  useEffect(() => {
    if (!enCurso) return;
    const reloj = window.setInterval(() => setAhora(Date.now()), 1000);
    return () => window.clearInterval(reloj);
  }, [enCurso]);

  // Contexto visual y miniatura se releen cuando cambia el estado de alguna etapa, no en cada consulta.
  const huella = basicos?.produccion.etapas.map((e) => `${e.id}:${e.estado}`).join("|") ?? null;
  // Los fotogramas solo existen cuando el análisis de video terminó; antes la consulta respondería error.
  const videoListo = basicos?.produccion.etapas.some((e) => e.id === "video" && e.estado === "completado") === true;
  useEffect(() => {
    if (huella === null) return;
    let activo = true;
    obtenerContextoVideo(videoId)
      .then((c) => {
        if (activo) setContexto(c);
      })
      .catch(() => {
        if (activo) setContexto(null);
      });
    if (videoListo) {
      listarFotogramasVideo(videoId)
        .then((lista) => {
          if (activo) setFotogramaMs(lista.length > 0 ? lista[Math.floor(lista.length / 2)].tiempo_ms : null);
        })
        .catch(() => {
          if (activo) setFotogramaMs(null);
        });
    }
    return () => {
      activo = false;
    };
  }, [huella, videoListo, videoId]);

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

  if (error !== null && basicos === null) return <p className="mensaje-error" role="alert">{error}</p>;
  if (basicos === null) return <p className="texto-secundario">Cargando el estado del procesamiento…</p>;

  const { video, produccion } = basicos;
  const situacion = situacionGeneral(etapas);
  const actual = etapaActual(etapas);
  const solicitadas = etapasSolicitadas(etapas);
  const listas = solicitadas.filter((e) => estadoVisible(e) === "completada" || estadoVisible(e) === "parcial").length;
  const inicio = enCurso ? inicioEnCursoMs(basicos.analisis, contexto?.ultimo.creado ?? null) : null;
  const total = segundosTotales(basicos.analisis, contexto?.resumen?.segundos_proceso ?? null);
  const conError = etapas.filter((e) => e.id !== "finalizacion" && estadoVisible(e) === "error");
  const terminado = situacion === "completado" || situacion === "completado_avisos";
  const soloOpcionales = conError.every((e) => e.opcional);
  const omitidas = etapas.filter((e) => e.id !== "finalizacion" && estadoVisible(e) === "no_solicitada");
  const progresoActual = actual !== null ? progresoReal(actual) : null;
  const sinHistorial = situacion === "sin_iniciar" && !produccion.etapas.some((e) => e.resultado && e.id !== "importado");

  return (
    <div className="modulo pantalla-proc" data-situacion={situacion}>
      <header className="modulo-cabecera">
        <div>
          <p className="modulo-etiqueta">Procesamiento</p>
          <h1 className="modulo-titulo" title={video.nombre}>{video.nombre}</h1>
        </div>
        <SelectorVideo modulo="procesamiento" proyectoId={proyectoId} videoId={videoId} />
      </header>

      {sinConexion && (
        <p className="mensaje-aviso-barra" role="status">
          Sin respuesta del servidor. El trabajo sigue ejecutándose allí; se reintentará la consulta automáticamente.
        </p>
      )}
      {error !== null && <p className="mensaje-error" role="alert">{error}</p>}

      <section className="proc-hero" aria-label="Estado general">
        <div className="proc-visor" data-activo={situacion === "procesando" ? "true" : undefined}>
          {fotogramaMs !== null ? (
            // Fotograma del análisis de video ya guardado.
            // eslint-disable-next-line @next/next/no-img-element
            <img src={urlMiniaturaVideo(videoId, fotogramaMs)} alt="" decoding="async" />
          ) : (
            <span className="miniatura-vacia">Sin miniatura todavía</span>
          )}
          <span className="proc-barrido" aria-hidden="true" />
        </div>

        <div className="proc-resumen" role="status" aria-live="polite">
          <span className={`proc-estado proc-estado-${situacion}`}>{ETIQUETA_SITUACION[situacion]}</span>
          <p className="proc-ahora">
            {situacion === "procesando" && actual !== null && (
              <>Ahora: <strong>{actual.titulo}</strong>{progresoActual !== null ? ` · ${progresoActual} %` : ""}</>
            )}
            {situacion === "en_cola" && actual !== null && (
              <>Esperando turno en la cola: <strong>{actual.titulo}</strong>. Empieza cuando terminen los trabajos anteriores.</>
            )}
            {situacion === "completado" && "El análisis terminó."}
            {situacion === "completado_avisos" && "El análisis terminó. Una etapa opcional no se pudo completar."}
            {situacion === "error" && "El procesamiento se detuvo por un error."}
            {situacion === "sin_iniciar" && (sinHistorial ? "Este video todavía no se ha procesado." : "No hay trabajos en curso.")}
          </p>
          <dl className="proc-datos">
            <div><dt>Duración del video</dt><dd>{formatearDuracion(video.duracion_segundos)}</dd></div>
            <div>
              <dt>{enCurso ? "Tiempo transcurrido" : "Tiempo de proceso"}</dt>
              <dd>
                {enCurso
                  ? inicio !== null ? formatearTranscurrido(ahora - inicio) : "—"
                  : total !== null ? formatearSegundos(total) : "—"}
              </dd>
            </div>
            <div>
              <dt>Etapas</dt>
              <dd>{solicitadas.length > 0 ? `${listas} de ${solicitadas.length} completadas` : "—"}</dd>
            </div>
          </dl>
          {solicitadas.length > 0 && (
            <ol className="proc-segmentos" aria-hidden="true">
              {solicitadas.map((e) => (
                <li key={e.id} data-visible={estadoVisible(e)} />
              ))}
            </ol>
          )}
          {enCurso && <p className="texto-secundario">Sigue en segundo plano: puede salir de esta pantalla y volver, el estado se recupera del servidor.</p>}
        </div>
      </section>

      <section className="modulo-bloque" aria-labelledby="t-etapas">
        <h2 id="t-etapas" className="modulo-subtitulo">Etapas</h2>
        <ol className="proc-lineas">
          {etapas.map((etapa, indice) => {
            const visible = estadoVisible(etapa);
            const porcentaje = progresoReal(etapa);
            return (
              <li key={etapa.id} className="proc-linea" data-visible={visible} data-etapa={etapa.id}>
                <span className="proc-nodo" aria-hidden="true">{visible === "completada" || visible === "parcial" ? "✓" : visible === "error" ? "!" : indice + 1}</span>
                <div className="proc-linea-cuerpo">
                  <div className="proc-linea-cabecera">
                    <strong>{etapa.titulo}</strong>
                    <span className={`insignia ${CLASE_INSIGNIA[visible]}`}>
                      {ETIQUETA_VISIBLE[visible]}
                      {visible === "procesando" && porcentaje !== null ? ` · ${porcentaje} %` : ""}
                    </span>
                    {etapa.opcional && <span className="texto-secundario">Opcional</span>}
                  </div>
                  <p className="texto-secundario proc-linea-detalle">
                    {visible === "no_solicitada" ? `No se pidió en este procesamiento. ${QUE_HACE[etapa.id]}` : visible === "pendiente" || visible === "completada" ? `${QUE_HACE[etapa.id]} ${etapa.detalle}` : etapa.detalle}
                  </p>
                  {visible === "procesando" && (
                    porcentaje !== null ? (
                      <progress className="pipeline-barra" max={100} value={porcentaje} aria-label={`${etapa.titulo}: ${porcentaje} %`} />
                    ) : (
                      <span className="proc-indeterminado" role="progressbar" aria-label={`${etapa.titulo}: en proceso, sin porcentaje disponible`} />
                    )
                  )}
                  <span className="texto-secundario pipeline-pie">
                    {etapa.segundos !== null && <span title="Incluye la espera en la cola">{formatearSegundos(etapa.segundos)}</span>}
                    {etapa.fecha !== null && visible !== "pendiente" && <time dateTime={etapa.fecha}>{formatearFecha(etapa.fecha)}</time>}
                  </span>
                </div>
              </li>
            );
          })}
        </ol>
      </section>

      {conError.length > 0 && (
        <section className="proc-error" data-opcional={soloOpcionales ? "true" : undefined} role="alert" aria-labelledby="t-error">
          <h2 id="t-error">{soloOpcionales ? "Una etapa opcional no se completó" : "Algo falló"}</h2>
          <ul>
            {conError.map((e) => (
              <li key={e.id}><strong>{e.titulo}:</strong> {e.detalle}</li>
            ))}
          </ul>
          {soloOpcionales && (
            <p>Los candidatos ya se pueden revisar: la etapa opcional solo añade información.</p>
          )}
          <p className="texto-secundario">
            Nada se reinicia solo. Al reintentar se encola únicamente lo que falta o falló; lo ya completado no se repite.
          </p>
          <FormularioProcesar
            videoId={videoId}
            deshabilitado={enCurso || !video.disponible}
            etiqueta="Reintentar lo que falló"
            alIniciar={() => {
              setAviso("Reintento en cola.");
              void cargar().catch(() => undefined);
            }}
          />
        </section>
      )}

      {terminado && (
        <section className="proc-final" aria-labelledby="t-final">
          <h2 id="t-final">Análisis finalizado</h2>
          <p>
            <strong>{produccion.conteos.detectados}</strong> candidatos detectados, <strong>{produccion.conteos.recomendados}</strong> recomendados
            {total !== null ? `, en ${formatearSegundos(total)}` : ""}.
          </p>
          {omitidas.length > 0 && (
            <p className="texto-secundario">No se pidieron: {omitidas.map((e) => e.titulo.toLowerCase()).join(", ")}.</p>
          )}
          <div className="fila-acciones">
            <Link className="boton" href={`/analisis?proyecto=${proyectoId}&video=${videoId}`}>Ver el análisis</Link>
            <Link className="boton secundario" href={`/biblioteca?proyecto=${proyectoId}&video=${videoId}`}>Abrir la biblioteca</Link>
          </div>
        </section>
      )}

      {situacion === "sin_iniciar" && (
        <section className="modulo-bloque" aria-labelledby="t-iniciar">
          <h2 id="t-iniciar" className="modulo-subtitulo">{sinHistorial ? "Iniciar el análisis" : "Completar lo que falta"}</h2>
          {!video.disponible && <p className="mensaje-error" role="alert">El archivo del video no está disponible en este equipo.</p>}
          <FormularioProcesar
            videoId={videoId}
            deshabilitado={enCurso || !video.disponible}
            etiqueta={sinHistorial ? "Analizar video" : "Completar"}
            alIniciar={() => {
              setAviso("Procesamiento en cola.");
              void cargar().catch(() => undefined);
            }}
          />
        </section>
      )}

      {aviso !== null && <p className="texto-secundario" role="status">{aviso}</p>}
    </div>
  );
}
