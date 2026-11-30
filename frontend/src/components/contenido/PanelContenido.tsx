"use client";

import { useEffect, useState, type FormEvent } from "react";

import {
  editarContenido,
  generarContenido,
  obtenerContenido,
  type HistorialContenido,
  type VersionContenido,
} from "@/lib/api/contenido";

type Props = {
  candidatoId: number;
  etiqueta: string;
  onCerrar: () => void;
};

type Formulario = {
  titulo: string;
  descripcion: string;
  copySocial: string;
  hashtags: string;
};

/** Etiqueta visible del origen. Separa el texto generado por señales del escrito a mano. */
export function etiquetaOrigen(version: VersionContenido): string {
  if (version.origen === "manual") return "Escrito a mano";
  if (version.fuente === "transcripcion") return "Generado con transcripción";
  if (version.fuente === "senales") return "Generado con señales técnicas";
  return "Sin datos suficientes";
}

export function PanelContenido({ candidatoId, etiqueta, onCerrar }: Props) {
  const [historial, setHistorial] = useState<HistorialContenido | null>(null);
  const [formulario, setFormulario] = useState<Formulario | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [ocupado, setOcupado] = useState(false);

  useEffect(() => {
    let activo = true;
    obtenerContenido(candidatoId)
      .then((datos) => {
        if (activo) setHistorial(datos);
      })
      .catch((err: unknown) => {
        if (activo) setError(mensajeDe(err));
      });
    return () => {
      activo = false;
    };
  }, [candidatoId]);

  async function recargar(): Promise<void> {
    setHistorial(await obtenerContenido(candidatoId));
  }

  async function regenerar() {
    setError(null);
    setOcupado(true);
    try {
      await generarContenido(candidatoId);
      await recargar();
    } catch (err) {
      setError(mensajeDe(err));
    } finally {
      setOcupado(false);
    }
  }

  function abrirEdicion() {
    const base = historial?.vigente;
    setFormulario({
      titulo: base?.titulo ?? "",
      descripcion: base?.descripcion ?? "",
      copySocial: base?.copy_social ?? "",
      hashtags: (base?.hashtags ?? []).join(" "),
    });
  }

  async function guardarEdicion(evento: FormEvent<HTMLFormElement>) {
    evento.preventDefault();
    if (formulario === null) return;
    setError(null);
    setOcupado(true);
    try {
      await editarContenido(candidatoId, {
        titulo: formulario.titulo,
        descripcion: formulario.descripcion.trim() || null,
        copy_social: formulario.copySocial.trim() || null,
        hashtags: formulario.hashtags.split(/[\s,]+/).filter((h) => h.length > 0),
      });
      setFormulario(null);
      await recargar();
    } catch (err) {
      setError(mensajeDe(err));
    } finally {
      setOcupado(false);
    }
  }

  const vigente = historial?.vigente ?? null;

  return (
    <section className="tarjeta" aria-labelledby={`contenido-${candidatoId}`}>
      <div className="encabezado-revision">
        <h3 id={`contenido-${candidatoId}`}>Contenido del clip {etiqueta}</h3>
        <button className="boton secundario pequeno" type="button" onClick={onCerrar}>
          Cerrar
        </button>
      </div>

      {error !== null && <p className="mensaje-error" role="alert">{error}</p>}
      {historial === null && error === null && <p className="texto-secundario">Cargando…</p>}

      {historial !== null && (
        <>
          {historial.estado_revision !== "aceptado" && (
            <p className="texto-secundario">Este candidato no está aceptado. Solo se lee su contenido.</p>
          )}

          {vigente === null && <p className="texto-secundario">Todavía no hay texto para este clip.</p>}

          {vigente !== null && (
            <>
              <p>
                <span className={`insignia ${vigente.origen === "manual" ? "neutral" : "aviso"}`}>
                  {etiquetaOrigen(vigente)}
                </span>{" "}
                <span className="texto-secundario">
                  Versión {vigente.numero}, perfil {vigente.perfil_id}, idioma {vigente.idioma}
                </span>
              </p>
              {historial.desactualizado && (
                <p className="mensaje-error" role="status">
                  Los datos medidos de este candidato cambiaron. Regenere el texto para que coincida.
                </p>
              )}
              {vigente.avisos.map((aviso) => (
                <p key={aviso} className="texto-secundario">{aviso}</p>
              ))}
            </>
          )}

          {vigente !== null && formulario === null && (
            <dl>
              <dt>Título</dt>
              <dd>{vigente.titulo ?? "—"}</dd>
              <dt>Descripción</dt>
              <dd>{vigente.descripcion ?? "—"}</dd>
              <dt>Copy para redes</dt>
              <dd>{vigente.copy_social ?? "—"}</dd>
              <dt>Etiquetas</dt>
              <dd>{vigente.hashtags.length > 0 ? vigente.hashtags.join(" ") : "—"}</dd>
            </dl>
          )}

          {formulario !== null && (
            <form onSubmit={(e) => void guardarEdicion(e)} aria-label="Editar contenido">
              <label>
                Título
                <input
                  value={formulario.titulo}
                  maxLength={120}
                  required
                  onChange={(e) => setFormulario({ ...formulario, titulo: e.target.value })}
                />
              </label>
              <label>
                Descripción
                <textarea
                  value={formulario.descripcion}
                  maxLength={2000}
                  rows={4}
                  onChange={(e) => setFormulario({ ...formulario, descripcion: e.target.value })}
                />
              </label>
              <label>
                Copy para redes
                <textarea
                  value={formulario.copySocial}
                  maxLength={500}
                  rows={2}
                  onChange={(e) => setFormulario({ ...formulario, copySocial: e.target.value })}
                />
              </label>
              <label>
                Etiquetas (separadas por espacios o comas)
                <input
                  value={formulario.hashtags}
                  onChange={(e) => setFormulario({ ...formulario, hashtags: e.target.value })}
                />
              </label>
              <div className="fila-acciones">
                <button className="boton" type="submit" disabled={ocupado}>
                  Guardar como nueva versión
                </button>
                <button
                  className="boton secundario"
                  type="button"
                  disabled={ocupado}
                  onClick={() => setFormulario(null)}
                >
                  Cancelar
                </button>
              </div>
            </form>
          )}

          {formulario === null && historial.estado_revision === "aceptado" && (
            <div className="fila-acciones">
              <button className="boton" type="button" disabled={ocupado} onClick={() => void regenerar()}>
                {vigente === null ? "Generar con señales" : "Regenerar con señales"}
              </button>
              <button className="boton secundario" type="button" disabled={ocupado} onClick={abrirEdicion}>
                {vigente === null ? "Escribir a mano" : "Editar"}
              </button>
            </div>
          )}

          {historial.versiones.length > 1 && (
            <details>
              <summary>Historial ({historial.versiones.length} versiones)</summary>
              <ol>
                {historial.versiones.map((v) => (
                  <li key={v.id}>
                    Versión {v.numero}: {etiquetaOrigen(v)}. {v.titulo ?? "Sin título"}
                  </li>
                ))}
              </ol>
            </details>
          )}
        </>
      )}
    </section>
  );
}

function mensajeDe(error: unknown): string {
  return error instanceof Error ? error.message : "Error inesperado.";
}
