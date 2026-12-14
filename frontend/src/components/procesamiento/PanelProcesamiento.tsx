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
import { ErrorApi } from "@/lib/api/cliente";
import type { Analisis, Generacion } from "@/lib/api/tipos";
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
  const activo = useRef(true);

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
  }, [recargar]);

  const estados: Record<Paso, EstadoPaso> = {
    analisis: estadoAnalisis(analisis ?? []),
    candidatos: estadoCandidatos(generaciones ?? []),
    transcripcion: estadoTranscripcion(transcripciones ?? []),
  };

  // Si algo ya estaba en curso al abrir la pantalla (por ejemplo, tras recargar), se sigue su avance.
  const hayTrabajoEnCurso = estados.analisis === "en_curso" || estados.transcripcion === "en_curso";
  useEffect(() => {
    if (!hayTrabajoEnCurso || trabajando !== null) return;
    const temporizador = window.setInterval(() => {
      recargar().catch(() => undefined);
    }, INTERVALO_MS);
    return () => window.clearInterval(temporizador);
  }, [hayTrabajoEnCurso, trabajando, recargar]);

  async function ejecutarAnalisis() {
    setMensaje("Analizando audio y video…");
    await iniciarAnalisis(videoId);
    for (;;) {
      await esperar(INTERVALO_MS);
      if (!activo.current) throw new Error("Se interrumpió el seguimiento. El análisis sigue en el servidor.");
      const { a } = await recargar();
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
    setMensaje("Generando candidatos…");
    const { trabajo_id: trabajoId } = await crearGeneracion(videoId, perfilId);
    for (;;) {
      await esperar(1000);
      if (!activo.current) throw new Error("Se interrumpió el seguimiento. La generación sigue en el servidor.");
      const trabajo = await consultarTrabajo(trabajoId);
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
    setMensaje("Transcribiendo el audio. Puede tardar varios minutos…");
    await solicitarTranscripcion(videoId);
    for (;;) {
      await esperar(INTERVALO_MS);
      if (!activo.current) throw new Error("Se interrumpió el seguimiento. La transcripción sigue en el servidor.");
      const { t } = await recargar();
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
    setTrabajando(quien);
    try {
      for (const paso of pasos) await paso();
      if (activo.current) setMensaje("Listo.");
    } catch (e) {
      if (activo.current) {
        setError(mensajeDe(e));
        setMensaje(null);
      }
      recargar().catch(() => undefined);
    } finally {
      if (activo.current) setTrabajando(null);
    }
  }

  const ocupado = trabajando !== null;
  const analisisListo = estados.analisis === "completo";
  const perfilElegido = perfiles.find((p) => p.id === perfilId);

  return (
    <section aria-labelledby="titulo-procesamiento" className="bloque procesamiento">
      <h2 id="titulo-procesamiento" className="titulo-seccion">Procesar video</h2>
      <p className="texto-secundario">
        Analiza el audio y el video, propone candidatos con el perfil elegido y, si lo desea, transcribe el audio
        para los subtítulos. Todo ocurre en este equipo.
      </p>

      <ol className="procesamiento-pasos">
        <li>
          <span className={claseInsignia(estados.analisis)}>{ETIQUETA_ESTADO[estados.analisis]}</span>
          <span>1. Analizar audio y video</span>
        </li>
        <li>
          <span className={claseInsignia(estados.candidatos)}>{ETIQUETA_ESTADO[estados.candidatos]}</span>
          <span>
            2. Proponer candidatos
            {generaciones !== null && generaciones.length > 0 ? ` (${generaciones.length} generación(es))` : ""}
          </span>
        </li>
        <li>
          <span className={claseInsignia(estados.transcripcion)}>{ETIQUETA_ESTADO[estados.transcripcion]}</span>
          <span>3. Transcribir (subtítulos y textos con contexto)</span>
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
      {error !== null && <p className="mensaje-error" role="alert">{error}</p>}
    </section>
  );
}
