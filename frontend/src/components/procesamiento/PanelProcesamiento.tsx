"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import { listarAnalisis } from "@/lib/api/inicio";
import {
  consultarTrabajo,
  crearGeneracion,
  iniciarAnalisis,
  listarPerfiles,
  listarTranscripciones,
  solicitarTranscripcion,
  type PerfilDisponible,
  type TranscripcionVideo,
} from "@/lib/api/procesamiento";
import { listarGeneraciones } from "@/lib/api/revision";
import { obtenerVideo } from "@/lib/api/videos";
import { ErrorApi } from "@/lib/api/cliente";
import type { Analisis, Generacion, Video } from "@/lib/api/tipos";
import {
  estadoAnalisis,
  estadoCandidatos,
  estadoTranscripcion,
  ETIQUETA_ESTADO,
  perfilPorDefecto,
  type EstadoPaso,
} from "@/lib/procesamiento/estado";

/** Intervalo de consulta del estado de los trabajos (D-010). */
const INTERVALO_MS = 2000;
const ESTADOS_FINALES = new Set(["completado", "fallido", "cancelado"]);
/** Consultas fallidas seguidas que se toleran mientras se sigue un trabajo que continúa en el servidor. */
const MAXIMO_FALLOS_SEGUIDOS = 3;

type Props = {
  videoId: number;
  /** Se llama cuando se crea una generación nueva, para que la revisión recargue sus candidatos. */
  alCrearGeneracion: () => void;
};

type Paso = "analisis" | "candidatos" | "transcripcion";

function mensajeDe(error: unknown): string {
  if (error instanceof ErrorApi || error instanceof Error) return error.message;
  return "Ocurrió un error inesperado.";
}

function esperar(ms: number): Promise<void> {
  return new Promise((resolver) => window.setTimeout(resolver, ms));
}

/** Repite una consulta de seguimiento. Un corte breve no debe dar por perdido un trabajo que sigue en el servidor. */
async function consultarConReintento<T>(consulta: () => Promise<T>): Promise<T> {
  for (let fallos = 1; ; fallos++) {
    try {
      return await consulta();
    } catch (e) {
      if (fallos >= MAXIMO_FALLOS_SEGUIDOS) throw e;
      await esperar(INTERVALO_MS);
    }
  }
}

function formatearDuracion(segundos: number | null): string {
  if (segundos === null) return "duración desconocida";
  const horas = Math.floor(segundos / 3600);
  const minutos = Math.floor((segundos % 3600) / 60);
  return horas > 0 ? `${horas} h ${minutos} min` : `${minutos} min ${Math.floor(segundos % 60)} s`;
}

function claseInsignia(estado: EstadoPaso): string {
  if (estado === "completo") return "insignia ok";
  if (estado === "error") return "insignia error";
  if (estado === "en_curso") return "insignia aviso";
  return "insignia neutral";
}

export function PanelProcesamiento({ videoId, alCrearGeneracion }: Props) {
  const [analisis, setAnalisis] = useState<Analisis[] | null>(null);
  const [generaciones, setGeneraciones] = useState<Generacion[] | null>(null);
  const [transcripciones, setTranscripciones] = useState<TranscripcionVideo[] | null>(null);
  const [perfiles, setPerfiles] = useState<PerfilDisponible[]>([]);
  const [perfilId, setPerfilId] = useState("");
  const [transcribir, setTranscribir] = useState(true);
  const [trabajando, setTrabajando] = useState<Paso | "todo" | null>(null);
  const [mensaje, setMensaje] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [sinConexion, setSinConexion] = useState(false);
  const [video, setVideo] = useState<Video | null>(null);
  const [pasoActual, setPasoActual] = useState<Paso | null>(null);
  const [pasoFallido, setPasoFallido] = useState<Paso | null>(null);
  const activo = useRef(true);
  const pasoRef = useRef<Paso | null>(null);

  function marcarPaso(paso: Paso) {
    pasoRef.current = paso;
    setPasoActual(paso);
  }

  const recargar = useCallback(async () => {
    const [a, g, t] = await Promise.all([
      listarAnalisis(videoId),
      listarGeneraciones(videoId),
      listarTranscripciones(videoId),
    ]);
    if (!activo.current) return { a, g, t };
    setAnalisis(a);
    setGeneraciones(g);
    setTranscripciones(t);
    return { a, g, t };
  }, [videoId]);

  useEffect(() => {
    activo.current = true;
    recargar().catch((e) => activo.current && setError(mensajeDe(e)));
    obtenerVideo(videoId)
      .then((v) => activo.current && setVideo(v))
      .catch((e) => activo.current && setError(mensajeDe(e)));
    listarPerfiles()
      .then((lista) => {
        if (!activo.current) return;
        setPerfiles(lista);
        setPerfilId((actual) => actual || perfilPorDefecto(lista.map((p) => p.id)));
      })
      .catch((e) => activo.current && setError(mensajeDe(e)));
    return () => {
      activo.current = false;
    };
  }, [recargar, videoId]);

  const estados: Record<Paso, EstadoPaso> = {
    analisis: estadoAnalisis(analisis ?? []),
    candidatos: estadoCandidatos(generaciones ?? []),
    transcripcion: estadoTranscripcion(transcripciones ?? []),
  };

  // Si algo ya estaba en curso al abrir la pantalla (por ejemplo, tras volver a ella), se sigue su avance.
  const hayTrabajoEnCurso = estados.analisis === "en_curso" || estados.transcripcion === "en_curso";
  useEffect(() => {
    if (!hayTrabajoEnCurso || trabajando !== null) return;
    const temporizador = window.setInterval(() => {
      recargar()
        .then(() => activo.current && setSinConexion(false))
        .catch(() => activo.current && setSinConexion(true));
    }, INTERVALO_MS);
    return () => window.clearInterval(temporizador);
  }, [hayTrabajoEnCurso, trabajando, recargar]);

  async function ejecutarAnalisis() {
    marcarPaso("analisis");
    setMensaje("Analizando audio y video…");
    await iniciarAnalisis(videoId);
    for (;;) {
      await esperar(INTERVALO_MS);
      if (!activo.current) throw new Error("Se interrumpió el seguimiento. El análisis sigue en el servidor.");
      const { a } = await consultarConReintento(recargar);
      const estado = estadoAnalisis(a);
      if (estado === "completo") return;
      if (estado === "error") {
        const fallido = a.find((x) => x.estado === "fallido");
        throw new Error(`El análisis de ${fallido?.analizador ?? "audio o video"} falló: ${fallido?.error ?? "sin detalle"}`);
      }
      if (estado === "pendiente") throw new Error("El análisis no se inició. Vuelva a intentarlo.");
    }
  }

  async function ejecutarCandidatos() {
    if (perfilId === "") throw new Error("No hay un perfil elegido.");
    marcarPaso("candidatos");
    setMensaje("Generando candidatos…");
    const { trabajo_id: trabajoId } = await crearGeneracion(videoId, perfilId);
    for (;;) {
      await esperar(1000);
      if (!activo.current) throw new Error("Se interrumpió el seguimiento. La generación sigue en el servidor.");
      const trabajo = await consultarConReintento(() => consultarTrabajo(trabajoId));
      if (ESTADOS_FINALES.has(trabajo.estado)) {
        if (trabajo.estado !== "completado") {
          throw new Error(`La generación de candidatos terminó como ${trabajo.estado}: ${trabajo.error ?? "sin detalle"}`);
        }
        break;
      }
    }
    await recargar();
    alCrearGeneracion();
  }

  async function ejecutarTranscripcion() {
    marcarPaso("transcripcion");
    setMensaje("Transcribiendo el audio. En un video largo puede tardar bastante…");
    await solicitarTranscripcion(videoId);
    for (;;) {
      await esperar(INTERVALO_MS);
      if (!activo.current) throw new Error("Se interrumpió el seguimiento. La transcripción sigue en el servidor.");
      const { t } = await consultarConReintento(recargar);
      const estado = estadoTranscripcion(t);
      if (estado === "completo") return;
      if (estado === "error") {
        const fallida = [...t].sort((x, y) => y.id - x.id)[0];
        throw new Error(`La transcripción falló: ${fallida?.error ?? "sin detalle"}`);
      }
    }
  }

  async function correr(quien: Paso | "todo", pasos: Array<() => Promise<void>>) {
    setError(null);
    setPasoFallido(null);
    setTrabajando(quien);
    try {
      for (const paso of pasos) await paso();
      if (activo.current) setMensaje("Listo.");
    } catch (e) {
      if (activo.current) {
        setError(mensajeDe(e));
        setMensaje(null);
        setPasoFallido(pasoRef.current);
      }
      recargar().catch(() => undefined);
    } finally {
      pasoRef.current = null;
      if (activo.current) {
        setTrabajando(null);
        setPasoActual(null);
      }
    }
  }

  // También se bloquea si el trabajo sigue en el servidor y esta pantalla no lo lanzó (por ejemplo, tras volver a ella).
  const ocupado = trabajando !== null || hayTrabajoEnCurso;
  const estadoVisible = (paso: Paso): EstadoPaso =>
    pasoActual === paso ? "en_curso" : pasoFallido === paso ? "error" : estados[paso];
  const transcripcionEnCurso = (transcripciones ?? []).find((t) => t.estado === "procesando");
  const progresoTranscripcion = transcripcionEnCurso !== undefined ? ` (${transcripcionEnCurso.progreso} %)` : "";
  const analisisListo = estados.analisis === "completo";
  const perfilElegido = perfiles.find((p) => p.id === perfilId);

  return (
    <section aria-labelledby="titulo-procesamiento" className="bloque procesamiento">
      <h2 id="titulo-procesamiento" className="titulo-seccion">Procesar video</h2>
      <p className="texto-secundario">
        Analiza el audio y el video, propone candidatos con el perfil elegido y, si lo desea, transcribe el audio
        para los subtítulos. Todo ocurre en este equipo.
      </p>
      <p className="texto-secundario" aria-live="polite">
        <strong>Video:</strong> {video !== null ? `${video.nombre} (${formatearDuracion(video.duracion_segundos)})` : "cargando…"}
        {" · "}
        <strong>Perfil:</strong> {perfilElegido !== undefined ? `${perfilElegido.nombre} ${perfilElegido.version}` : "cargando…"}
      </p>

      <ol className="procesamiento-pasos">
        <li>
          <span className={claseInsignia(estadoVisible("analisis"))}>{ETIQUETA_ESTADO[estadoVisible("analisis")]}</span>
          <span>1. Analizar audio y video</span>
        </li>
        <li>
          <span className={claseInsignia(estadoVisible("candidatos"))}>{ETIQUETA_ESTADO[estadoVisible("candidatos")]}</span>
          <span>
            2. Proponer candidatos
            {generaciones !== null && generaciones.length > 0 ? ` (${generaciones.length} generación(es))` : ""}
          </span>
        </li>
        <li>
          <span className={claseInsignia(estadoVisible("transcripcion"))}>{ETIQUETA_ESTADO[estadoVisible("transcripcion")]}</span>
          <span>3. Transcribir (subtítulos y textos con contexto){progresoTranscripcion}</span>
        </li>
      </ol>

      <div className="procesamiento-controles">
        <label className="procesamiento-campo">
          Perfil de selección
          <select value={perfilId} onChange={(e) => setPerfilId(e.target.value)} disabled={ocupado || perfiles.length === 0}>
            {perfiles.map((p) => (
              <option key={p.id} value={p.id}>
                {p.nombre} {p.version} (hasta {p.maximo_candidatos})
              </option>
            ))}
          </select>
        </label>
        <label className="procesamiento-campo procesamiento-casilla">
          <input type="checkbox" checked={transcribir} onChange={(e) => setTranscribir(e.target.checked)} disabled={ocupado} />
          Transcribir también
        </label>
      </div>
      {perfilElegido !== undefined && <p className="texto-secundario">{perfilElegido.descripcion}</p>}
      {hayTrabajoEnCurso && trabajando === null && (
        <p className="texto-secundario" role="status">
          Hay un trabajo en curso en el servidor. Los botones se activan cuando termine.
        </p>
      )}

      <div className="procesamiento-acciones">
        <button
          type="button"
          className="boton"
          disabled={ocupado || perfilId === ""}
          onClick={() =>
            correr("todo", [
              ...(analisisListo ? [] : [ejecutarAnalisis]),
              ejecutarCandidatos,
              ...(transcribir && estados.transcripcion !== "completo" ? [ejecutarTranscripcion] : []),
            ])
          }
        >
          {ocupado ? "Procesando…" : "Procesar video completo"}
        </button>
        <button type="button" className="boton secundario" disabled={ocupado} onClick={() => correr("analisis", [ejecutarAnalisis])}>
          Solo analizar
        </button>
        <button
          type="button"
          className="boton secundario"
          disabled={ocupado || !analisisListo || perfilId === ""}
          onClick={() => correr("candidatos", [ejecutarCandidatos])}
        >
          Generar candidatos
        </button>
        <button
          type="button"
          className="boton secundario"
          disabled={ocupado || estados.transcripcion === "completo"}
          onClick={() => correr("transcripcion", [ejecutarTranscripcion])}
        >
          Solo transcribir
        </button>
      </div>

      {mensaje !== null && error === null && <p className="texto-secundario" role="status">{mensaje}</p>}
      {mensaje === null && error === null && trabajando === null && estados.analisis === "completo" && estados.candidatos === "completo" && (
        <p className="texto-secundario" role="status">Este video ya tiene candidatos. Puede revisarlos abajo.</p>
      )}
      {sinConexion && (
        <p className="mensaje-error" role="alert">
          No se puede consultar el servidor. El trabajo puede seguir en marcha; se reintenta cada 2 segundos.
        </p>
      )}
      {error !== null && <p className="mensaje-error" role="alert">{error}</p>}
    </section>
  );
}
