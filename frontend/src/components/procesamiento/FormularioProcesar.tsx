"use client";

import { useEffect, useState } from "react";

import { listarPerfiles, type PerfilDisponible } from "@/lib/api/procesamiento";
import { procesarVideo, type PasoProcesamiento } from "@/lib/api/produccion";
import { perfilPorDefecto } from "@/lib/procesamiento/estado";

type Props = {
  videoId: number;
  /** El archivo del video no está en este equipo o ya hay trabajos en curso. */
  deshabilitado: boolean;
  etiqueta: string;
  /** Se llama cuando el servidor aceptó el pedido, con lo que hizo con cada paso. */
  alIniciar: (pasos: PasoProcesamiento[]) => void;
};

/** Perfil y pasos opcionales para procesar un video. Usa el mismo endpoint de producción: encola lo que falta y no repite lo hecho. */
export function FormularioProcesar({ videoId, deshabilitado, etiqueta, alIniciar }: Props) {
  const [perfiles, setPerfiles] = useState<PerfilDisponible[]>([]);
  const [perfilId, setPerfilId] = useState("");
  const [conContexto, setConContexto] = useState(true);
  const [conTranscripcion, setConTranscripcion] = useState(true);
  const [enviando, setEnviando] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    listarPerfiles()
      .then((lista) => {
        setPerfiles(lista);
        setPerfilId((actual) => actual || perfilPorDefecto(lista.map((p) => p.id)));
      })
      .catch(() => setError("No se pudieron leer los perfiles."));
  }, []);

  async function iniciar() {
    if (perfilId === "") return;
    setEnviando(true);
    setError(null);
    try {
      const r = await procesarVideo(videoId, perfilId, { contexto_visual: conContexto, transcripcion: conTranscripcion });
      alIniciar(r.pasos);
    } catch (e) {
      setError(e instanceof Error ? e.message : "No se pudo iniciar el procesamiento.");
    } finally {
      setEnviando(false);
    }
  }

  return (
    <div className="modulo-procesar">
      <label>
        <span>Perfil</span>
        <select value={perfilId} onChange={(e) => setPerfilId(e.target.value)} disabled={enviando || perfiles.length === 0}>
          {perfiles.map((p) => (
            <option key={p.id} value={p.id}>{p.nombre} {p.version}</option>
          ))}
        </select>
      </label>
      <label className="casilla">
        <input type="checkbox" checked={conContexto} onChange={(e) => setConContexto(e.target.checked)} disabled={enviando} />
        Contexto visual
      </label>
      <label className="casilla">
        <input type="checkbox" checked={conTranscripcion} onChange={(e) => setConTranscripcion(e.target.checked)} disabled={enviando} />
        Transcripción
      </label>
      <button type="button" className="boton" disabled={enviando || perfilId === "" || deshabilitado} onClick={() => void iniciar()}>
        {enviando ? "Encolando…" : etiqueta}
      </button>
      {error !== null && <p className="mensaje-error" role="alert">{error}</p>}
      <p className="texto-secundario">Lo que ya está hecho o en curso no se repite. Corre en segundo plano: puede salir de esta pantalla.</p>
    </div>
  );
}
