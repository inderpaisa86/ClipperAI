"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";

import { EtapasProduccion } from "@/components/produccion/EtapasProduccion";
import { ErrorApi } from "@/lib/api/cliente";
import { listarPerfiles, type PerfilDisponible } from "@/lib/api/procesamiento";
import {
  obtenerProduccion,
  procesarVideo,
  type PasoProcesamiento,
  type RespuestaProduccion,
} from "@/lib/api/produccion";
import { perfilPorDefecto } from "@/lib/procesamiento/estado";

/** Intervalo de consulta mientras haya trabajos en curso (D-010). */
const INTERVALO_MS = 2000;

const NOMBRE_PASO: Readonly<Record<PasoProcesamiento["paso"], string>> = {
  audio: "audio",
  video: "video",
  candidatos: "candidatos",
  contexto_visual: "contexto visual",
  transcripcion: "transcripción",
};

type Props = {
  proyectoId: number;
  /** Cambia cuando la página importa o elimina un video. */
  version: number;
};

function mensajeDe(error: unknown): string {
  if (error instanceof ErrorApi || error instanceof Error) return error.message;
  return "Ocurrió un error inesperado.";
}

/** Texto breve con lo que hizo el servidor al pedir el procesamiento. */
function resumirPasos(nombre: string, pasos: PasoProcesamiento[]): string {
  const encolados = pasos.filter((p) => p.accion === "iniciado").map((p) => NOMBRE_PASO[p.paso]);
  const errores = pasos.filter((p) => p.accion === "error").map((p) => `${NOMBRE_PASO[p.paso]}: ${p.detalle ?? "error"}`);
  const partes = [encolados.length > 0 ? `en cola ${encolados.join(", ")}` : "nada nuevo que encolar"];
  if (errores.length > 0) partes.push(`no se pudo iniciar ${errores.join("; ")}`);
  return `${nombre}: ${partes.join(". ")}.`;
}

/** Estado de producción de todos los videos del proyecto, con la siguiente acción de cada uno (D-105). */
export function ResumenProyecto({ proyectoId, version }: Props) {
  const router = useRouter();
  const [datos, setDatos] = useState<RespuestaProduccion | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [perfiles, setPerfiles] = useState<PerfilDisponible[]>([]);
  const [perfilId, setPerfilId] = useState("");
  const [conContexto, setConContexto] = useState(true);
  const [conTranscripcion, setConTranscripcion] = useState(true);
  const [procesando, setProcesando] = useState<number | "todos" | null>(null);
  const [mensajes, setMensajes] = useState<string[]>([]);
  const [abiertos, setAbiertos] = useState<ReadonlySet<number>>(new Set());
  const [refresco, setRefresco] = useState(0);

  const cargar = useCallback(
    (signal?: AbortSignal) =>
      obtenerProduccion(proyectoId, null, signal).then((nuevos) => {
        setDatos(nuevos);
        setError(null);
      }),
    [proyectoId],
  );

  useEffect(() => {
    const control = new AbortController();
    cargar(control.signal).catch((e: unknown) => {
      if (!control.signal.aborted) setError(mensajeDe(e));
    });
    return () => control.abort();
  }, [cargar, version, refresco]);

  useEffect(() => {
    listarPerfiles()
      .then((lista) => {
        setPerfiles(lista);
        setPerfilId((actual) => actual || perfilPorDefecto(lista.map((p) => p.id)));
      })
      .catch((e: unknown) => setError(mensajeDe(e)));
  }, []);

  // Mientras algo siga en el servidor, se consulta cada 2 s. Al salir de la pantalla se deja de consultar, pero los
  // trabajos siguen: al volver, el estado se lee de nuevo.
  const enCurso = datos?.en_curso === true;
  useEffect(() => {
    if (!enCurso) return;
    const temporizador = window.setInterval(() => {
      cargar().catch(() => undefined);
    }, INTERVALO_MS);
    return () => window.clearInterval(temporizador);
  }, [enCurso, cargar]);

  async function procesar(ids: number[], quien: number | "todos") {
    if (perfilId === "" || datos === null) return;
    setProcesando(quien);
    setError(null);
    const resumen: string[] = [];
    try {
      // Uno tras otro: así la cola recibe los trabajos de cada video juntos y en orden.
      for (const id of ids) {
        const nombre = datos.videos.find((v) => v.id === id)?.nombre ?? `Video ${id}`;
        try {
          const r = await procesarVideo(id, perfilId, { contexto_visual: conContexto, transcripcion: conTranscripcion });
          resumen.push(resumirPasos(nombre, r.pasos));
        } catch (e) {
          resumen.push(`${nombre}: ${mensajeDe(e)}`);
        }
      }
      setMensajes(resumen);
      // Un solo video: se pasa a la pantalla de procesamiento para seguirlo en vivo.
      if (ids.length === 1 && quien !== "todos") router.push(`/procesamiento?proyecto=${proyectoId}&video=${ids[0]}`);
    } finally {
      setProcesando(null);
      setRefresco((n) => n + 1);
    }
  }

  if (datos === null) {
    return error !== null ? (
      <p className="mensaje-error" role="alert">{error}</p>
    ) : (
      <p className="texto-secundario">Cargando el estado de producción…</p>
    );
  }
  if (datos.videos.length === 0) return null;

  const t = datos.totales;
  const disponibles = datos.videos.filter((v) => v.disponible).map((v) => v.id);
  const alternar = (id: number) =>
    setAbiertos((actual) => {
      const nuevo = new Set(actual);
      if (nuevo.has(id)) nuevo.delete(id);
      else nuevo.add(id);
      return nuevo;
    });

  return (
    <section className="bloque produccion-proyecto" aria-labelledby="titulo-produccion">
      <div className="produccion-cabecera">
        <h2 id="titulo-produccion" className="titulo-seccion">Producción de clips</h2>
        <Link className="boton secundario pequeno" href={`/biblioteca?proyecto=${proyectoId}`}>
          Abrir la biblioteca
        </Link>
      </div>
      <ul className="produccion-totales" aria-label="Totales del proyecto">
        <li><strong>{t.detectados}</strong> detectados</li>
        <li><strong>{t.recomendados}</strong> recomendados</li>
        <li><strong>{t.aceptados}</strong> aceptados</li>
        <li><strong>{t.editados}</strong> editados</li>
        <li><strong>{t.contenido_preparado}</strong> con publicación preparada</li>
        <li><strong>{t.exportados}</strong> exportados</li>
        <li><strong>{t.en_paquete}</strong> en un ZIP</li>
      </ul>

      <div className="procesamiento-controles">
        <label className="procesamiento-campo">
          Perfil de selección
          <select value={perfilId} onChange={(e) => setPerfilId(e.target.value)} disabled={procesando !== null || perfiles.length === 0}>
            {perfiles.map((p) => (
              <option key={p.id} value={p.id}>
                {p.nombre} {p.version}
              </option>
            ))}
          </select>
        </label>
        <label className="procesamiento-campo procesamiento-casilla">
          <input type="checkbox" checked={conContexto} onChange={(e) => setConContexto(e.target.checked)} disabled={procesando !== null} />
          Contexto visual
        </label>
        <label className="procesamiento-campo procesamiento-casilla">
          <input
            type="checkbox"
            checked={conTranscripcion}
            onChange={(e) => setConTranscripcion(e.target.checked)}
            disabled={procesando !== null}
          />
          Transcripción (tarda en videos largos)
        </label>
        <button
          type="button"
          className="boton"
          disabled={procesando !== null || perfilId === "" || disponibles.length === 0}
          onClick={() => procesar(disponibles, "todos")}
        >
          {procesando === "todos" ? "Encolando…" : "Procesar todos los videos"}
        </button>
      </div>
      <p className="texto-secundario">
        Lo que ya está hecho o en curso no se repite. Todo corre en segundo plano en este equipo, de a un trabajo por
        vez: puede salir de esta pantalla y volver.
      </p>
      {mensajes.length > 0 && (
        <ul className="texto-secundario produccion-mensajes" role="status">
          {mensajes.map((m) => (
            <li key={m}>{m}</li>
          ))}
        </ul>
      )}
      {error !== null && <p className="mensaje-error" role="alert">{error}</p>}

      <ul className="produccion-lista" aria-label="Estado de cada video">
        {datos.videos.map((video) => {
          const abierto = abiertos.has(video.id);
          return (
            <li key={video.id} className="produccion-fila" data-video={video.id}>
              <div className="produccion-fila-cabecera">
                <h3 className="video-nombre" title={video.nombre}>{video.nombre}</h3>
                <span className="texto-secundario">
                  {video.conteos.detectados} detectados · {video.conteos.recomendados} recomendados ·{" "}
                  {video.conteos.aceptados} aceptados · {video.conteos.exportados} exportados
                </span>
                {video.en_curso.length > 0 && (
                  <Link className="boton pequeno" href={`/procesamiento?proyecto=${proyectoId}&video=${video.id}`}>
                    Ver procesamiento
                  </Link>
                )}
                <button
                  type="button"
                  className="boton secundario pequeno"
                  aria-expanded={abierto}
                  onClick={() => alternar(video.id)}
                >
                  {abierto ? "Ocultar etapas" : "Ver etapas"}
                </button>
              </div>
              <EtapasProduccion
                proyectoId={proyectoId}
                video={video}
                compacto={!abierto}
                alProcesar={() => procesar([video.id], video.id)}
                procesando={procesando !== null}
              />
            </li>
          );
        })}
      </ul>
    </section>
  );
}
