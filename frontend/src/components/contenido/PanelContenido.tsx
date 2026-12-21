"use client";

import { useCallback, useEffect, useMemo, useState, type KeyboardEvent } from "react";

import {
  editarContenido,
  generarContenido,
  obtenerContenido,
  obtenerEstadoSubtitulos,
  obtenerPreparacion,
  restaurarContenido,
  urlDescargaSubtitulos,
  type EstadoSubtitulos,
  type HistorialContenido,
  type Plataforma,
  type PreparacionClip,
  type TextoPlataforma,
  type VersionContenido,
} from "@/lib/api/contenido";
import { formatearTiempoMs } from "@/components/revision/revision";

type Props = {
  candidatoId: number;
  etiqueta: string;
  onCerrar: () => void;
  /** Se llama después de guardar, regenerar o restaurar, para refrescar el flujo de la pantalla. */
  alCambiar?: () => void;
};

type TextoEditable = { titulo: string; texto: string; hashtags: string };

type Borrador = {
  titulo: string;
  descripcion: string;
  copySocial: string;
  hashtags: string;
  plataformas: Record<Plataforma, TextoEditable>;
};

type PestanaId = "general" | Plataforma | "subtitulos" | "resumen" | "versiones";

type LimitesTexto = Record<Plataforma, { titulo: number; texto: number; hashtags: number }>;

const LIMITE_TITULO = 120;
const LIMITE_DESCRIPCION = 2000;
const LIMITE_COPY = 500;

/** Respaldo si el backend no envía `limites_texto`. Reflejan LIMITES_PLATAFORMA del backend. */
const LIMITES_RESPALDO: LimitesTexto = {
  tiktok: { titulo: 0, texto: 300, hashtags: 5 },
  youtube_shorts: { titulo: 100, texto: 500, hashtags: 3 },
  instagram_reels: { titulo: 0, texto: 500, hashtags: 10 },
};

const PLATAFORMAS: { id: Plataforma; nombre: string; ayuda: string }[] = [
  { id: "tiktok", nombre: "TikTok", ayuda: "Texto breve y directo, con pocas etiquetas." },
  { id: "youtube_shorts", nombre: "YouTube Shorts", ayuda: "Título específico y una descripción que identifique el clip." },
  { id: "instagram_reels", nombre: "Instagram Reels", ayuda: "Descripción más natural, con más etiquetas." },
];

const PESTANAS: { id: PestanaId; nombre: string }[] = [
  { id: "general", nombre: "General" },
  ...PLATAFORMAS.map((p) => ({ id: p.id as PestanaId, nombre: p.nombre })),
  { id: "subtitulos", nombre: "Subtítulos" },
  { id: "resumen", nombre: "Resumen" },
  { id: "versiones", nombre: "Versiones" },
];

const ETIQUETA_RECURSO = { listo: "Listo", falta: "Falta", opcional: "No disponible" } as const;
const CLASE_RECURSO = { listo: "ok", falta: "error", opcional: "neutral" } as const;
const ETIQUETA_EXPORTACION = {
  listo: "Exportado",
  en_curso: "En curso",
  fallido: "Falló",
  otros_limites: "Otros límites",
  sin_exportar: "Sin exportar",
} as const;
const CLASE_EXPORTACION = {
  listo: "ok",
  en_curso: "aviso",
  fallido: "error",
  otros_limites: "aviso",
  sin_exportar: "neutral",
} as const;

/** Etiqueta visible del origen. Separa el texto generado por señales del escrito a mano. */
export function etiquetaOrigen(version: VersionContenido): string {
  if (version.origen === "manual") return "Escrito a mano";
  if (version.fuente === "transcripcion") return "Generado con transcripción";
  if (version.fuente === "senales") return "Generado con señales técnicas";
  return "Sin datos suficientes";
}

function aEditable(texto: TextoPlataforma | undefined): TextoEditable {
  return {
    titulo: texto?.titulo ?? "",
    texto: texto?.texto ?? "",
    hashtags: (texto?.hashtags ?? []).join(" "),
  };
}

function separarEtiquetas(valor: string): string[] {
  return valor.split(/[\s,]+/).filter((h) => h.length > 0);
}

/** Borrador que corresponde a lo guardado. Sirve de punto de partida y para detectar cambios sin guardar. */
function desdeHistorial(historial: HistorialContenido): Borrador {
  const base = historial.vigente;
  const textos = historial.plataformas?.textos;
  return {
    titulo: base?.titulo ?? "",
    descripcion: base?.descripcion ?? "",
    copySocial: base?.copy_social ?? "",
    hashtags: (base?.hashtags ?? []).join(" "),
    plataformas: {
      tiktok: aEditable(textos?.tiktok),
      youtube_shorts: aEditable(textos?.youtube_shorts),
      instagram_reels: aEditable(textos?.instagram_reels),
    },
  };
}

function Contador({ valor, maximo }: { valor: number; maximo: number }) {
  return (
    <span className={`contador${valor > maximo ? " excedido" : ""}`} aria-live="polite">
      {valor} / {maximo}
    </span>
  );
}

export function PanelContenido({ candidatoId, etiqueta, onCerrar, alCambiar }: Props) {
  const [historial, setHistorial] = useState<HistorialContenido | null>(null);
  const [borrador, setBorrador] = useState<Borrador | null>(null);
  const [subtitulos, setSubtitulos] = useState<EstadoSubtitulos | null>(null);
  const [preparacion, setPreparacion] = useState<PreparacionClip | null>(null);
  const [pestana, setPestana] = useState<PestanaId>("general");
  const [error, setError] = useState<string | null>(null);
  const [aviso, setAviso] = useState<string | null>(null);
  const [ocupado, setOcupado] = useState(false);

  const aplicar = useCallback((datos: HistorialContenido) => {
    setHistorial(datos);
    setBorrador(desdeHistorial(datos));
  }, []);

  /** Recarga lo que depende del texto guardado y de los límites del clip. */
  const cargarDerivados = useCallback(async () => {
    const [estado, vista] = await Promise.all([obtenerEstadoSubtitulos(candidatoId), obtenerPreparacion(candidatoId)]);
    setSubtitulos(estado);
    setPreparacion(vista);
  }, [candidatoId]);

  useEffect(() => {
    let activo = true;
    Promise.all([
      obtenerContenido(candidatoId),
      obtenerEstadoSubtitulos(candidatoId),
      obtenerPreparacion(candidatoId),
    ])
      .then(([datos, estado, vista]) => {
        if (!activo) return;
        aplicar(datos);
        setSubtitulos(estado);
        setPreparacion(vista);
      })
      .catch((err: unknown) => {
        if (activo) setError(mensajeDe(err));
      });
    return () => {
      activo = false;
    };
  }, [candidatoId, aplicar]);

  const base = useMemo(() => (historial === null ? null : desdeHistorial(historial)), [historial]);
  const sucio = borrador !== null && base !== null && JSON.stringify(borrador) !== JSON.stringify(base);
  const plataformasCambiadas =
    borrador !== null && base !== null && JSON.stringify(borrador.plataformas) !== JSON.stringify(base.plataformas);
  const limites = historial?.limites_texto ?? LIMITES_RESPALDO;
  const editable = historial?.estado_revision === "aceptado";
  const vigente = historial?.vigente ?? null;

  const problemas = useMemo(() => {
    if (borrador === null) return [];
    const lista: string[] = [];
    if (borrador.titulo.trim() === "") lista.push("El título general es obligatorio.");
    for (const p of PLATAFORMAS) {
      const total = separarEtiquetas(borrador.plataformas[p.id].hashtags).length;
      if (total > limites[p.id].hashtags) {
        lista.push(`${p.nombre} admite como máximo ${limites[p.id].hashtags} etiquetas.`);
      }
    }
    return lista;
  }, [borrador, limites]);

  async function recargar(mensaje: string): Promise<void> {
    aplicar(await obtenerContenido(candidatoId));
    await cargarDerivados();
    setAviso(mensaje);
    alCambiar?.();
  }

  async function ejecutar(accion: () => Promise<void>) {
    setError(null);
    setAviso(null);
    setOcupado(true);
    try {
      await accion();
    } catch (err) {
      setError(mensajeDe(err));
    } finally {
      setOcupado(false);
    }
  }

  /** Pide confirmación antes de una acción que reemplaza el borrador. */
  function confirmarDescarte(): boolean {
    return !sucio || window.confirm("Hay cambios sin guardar. Si continúa, se descartan. ¿Continuar?");
  }

  function cambiar(campo: "titulo" | "descripcion" | "copySocial" | "hashtags", valor: string) {
    setBorrador((actual) => (actual === null ? actual : { ...actual, [campo]: valor }));
  }

  function cambiarPlataforma(id: Plataforma, campo: keyof TextoEditable, valor: string) {
    setBorrador((actual) =>
      actual === null
        ? actual
        : { ...actual, plataformas: { ...actual.plataformas, [id]: { ...actual.plataformas[id], [campo]: valor } } },
    );
  }

  function guardar() {
    if (borrador === null || problemas.length > 0) return;
    void ejecutar(async () => {
      await editarContenido(candidatoId, {
        titulo: borrador.titulo,
        descripcion: borrador.descripcion.trim() || null,
        copy_social: borrador.copySocial.trim() || null,
        hashtags: separarEtiquetas(borrador.hashtags),
        // Solo se envían si se tocaron: si no, el backend conserva los de la versión anterior.
        ...(plataformasCambiadas
          ? {
              plataformas: Object.fromEntries(
                PLATAFORMAS.map((p) => {
                  const campos = borrador.plataformas[p.id];
                  return [
                    p.id,
                    {
                      titulo: limites[p.id].titulo > 0 ? campos.titulo.trim() || null : null,
                      texto: campos.texto.trim() || null,
                      hashtags: separarEtiquetas(campos.hashtags),
                    },
                  ];
                }),
              ),
            }
          : {}),
      });
      await recargar("Versión guardada. La anterior sigue en el historial.");
    });
  }

  function regenerar() {
    if (!confirmarDescarte()) return;
    void ejecutar(async () => {
      await generarContenido(candidatoId);
      await recargar("Se generó una versión nueva. La anterior sigue en el historial.");
    });
  }

  function restaurar(numero: number) {
    if (!confirmarDescarte()) return;
    void ejecutar(async () => {
      await restaurarContenido(candidatoId, numero);
      await recargar(`Se creó una versión nueva con el contenido de la versión ${numero}. El historial se conserva.`);
    });
  }

  function descartarCambios() {
    if (base !== null) setBorrador(base);
  }

  function teclado(evento: KeyboardEvent<HTMLDivElement>) {
    const indice = PESTANAS.findIndex((p) => p.id === pestana);
    let siguiente = indice;
    if (evento.key === "ArrowRight") siguiente = (indice + 1) % PESTANAS.length;
    else if (evento.key === "ArrowLeft") siguiente = (indice - 1 + PESTANAS.length) % PESTANAS.length;
    else if (evento.key === "Home") siguiente = 0;
    else if (evento.key === "End") siguiente = PESTANAS.length - 1;
    else return;
    evento.preventDefault();
    setPestana(PESTANAS[siguiente].id);
    document.getElementById(`pestana-${candidatoId}-${PESTANAS[siguiente].id}`)?.focus();
  }

  const textosPlataforma = historial?.plataformas ?? null;
  const origenTextos = textosPlataforma?.origen ?? (textosPlataforma?.derivado ? "derivado" : "generado");
  const etiquetaOrigenTextos =
    origenTextos === "derivado"
      ? "Armado con el texto general. Edítelo para escribir uno propio de esta red."
      : origenTextos === "manual"
        ? "Texto de la versión escrita a mano."
        : "Texto generado para esta red a partir de los mismos hechos del clip.";

  return (
    <section className="tarjeta panel-publicacion" aria-labelledby={`contenido-${candidatoId}`}>
      <div className="encabezado-revision">
        <h3 id={`contenido-${candidatoId}`}>Preparar publicación · clip {etiqueta}</h3>
        <button className="boton secundario pequeno" type="button" onClick={onCerrar}>
          Cerrar
        </button>
      </div>

      {error !== null && <p className="mensaje-error" role="alert">{error}</p>}
      {aviso !== null && <p className="texto-secundario" role="status">{aviso}</p>}
      {historial === null && error === null && <p className="texto-secundario">Cargando…</p>}

      {historial !== null && borrador !== null && (
        <>
          {!editable && (
            <p className="texto-secundario">Este candidato no está aceptado. Solo se lee su contenido.</p>
          )}
          {vigente !== null && (
            <p>
              <span className={`insignia ${vigente.origen === "manual" ? "neutral" : "aviso"}`}>
                {etiquetaOrigen(vigente)}
              </span>{" "}
              <span className="texto-secundario">
                Versión {vigente.numero}, perfil {vigente.perfil_id}, idioma {vigente.idioma}
              </span>
            </p>
          )}
          {historial.desactualizado && (
            <p className="mensaje-error" role="status">
              Los datos medidos de este candidato o sus límites cambiaron. Regenere el texto para que coincida.
            </p>
          )}

          <div className="pestanas" role="tablist" aria-label="Secciones de la publicación" onKeyDown={teclado}>
            {PESTANAS.map((p) => (
              <button
                key={p.id}
                id={`pestana-${candidatoId}-${p.id}`}
                type="button"
                role="tab"
                className={`pestana${pestana === p.id ? " activa" : ""}`}
                aria-selected={pestana === p.id}
                aria-controls={`panel-${candidatoId}-${p.id}`}
                tabIndex={pestana === p.id ? 0 : -1}
                onClick={() => setPestana(p.id)}
              >
                {p.nombre}
              </button>
            ))}
          </div>

          <div
            role="tabpanel"
            id={`panel-${candidatoId}-${pestana}`}
            aria-labelledby={`pestana-${candidatoId}-${pestana}`}
            className="pestana-contenido"
          >
            {pestana === "general" && (
              <div className="campos-publicacion">
                {vigente === null && (
                  <p className="texto-secundario">
                    Todavía no hay texto para este clip. Genere uno o escríbalo a mano. La falta de transcripción no
                    impide prepararlo.
                  </p>
                )}
                {vigente?.avisos.map((texto) => (
                  <p key={texto} className="texto-secundario">{texto}</p>
                ))}
                <label>
                  <span className="etiqueta-contador">
                    Título general <Contador valor={borrador.titulo.length} maximo={LIMITE_TITULO} />
                  </span>
                  <input
                    type="text"
                    value={borrador.titulo}
                    maxLength={LIMITE_TITULO}
                    disabled={!editable}
                    onChange={(e) => cambiar("titulo", e.target.value)}
                  />
                </label>
                <label>
                  <span className="etiqueta-contador">
                    Descripción general <Contador valor={borrador.descripcion.length} maximo={LIMITE_DESCRIPCION} />
                  </span>
                  <textarea
                    value={borrador.descripcion}
                    maxLength={LIMITE_DESCRIPCION}
                    rows={4}
                    disabled={!editable}
                    onChange={(e) => cambiar("descripcion", e.target.value)}
                  />
                </label>
                <label>
                  <span className="etiqueta-contador">
                    Copy para redes <Contador valor={borrador.copySocial.length} maximo={LIMITE_COPY} />
                  </span>
                  <textarea
                    value={borrador.copySocial}
                    maxLength={LIMITE_COPY}
                    rows={2}
                    disabled={!editable}
                    onChange={(e) => cambiar("copySocial", e.target.value)}
                  />
                </label>
                <label>
                  Hashtags (separados por espacios o comas)
                  <input
                    type="text"
                    value={borrador.hashtags}
                    disabled={!editable}
                    onChange={(e) => cambiar("hashtags", e.target.value)}
                  />
                </label>
              </div>
            )}

            {PLATAFORMAS.map((p) =>
              pestana === p.id ? (
                <div key={p.id} className="campos-publicacion">
                  <h4>{p.nombre}</h4>
                  <p className="texto-secundario">{p.ayuda}</p>
                  <p className="texto-secundario">{etiquetaOrigenTextos}</p>
                  {limites[p.id].titulo > 0 && (
                    <label>
                      <span className="etiqueta-contador">
                        Título <Contador valor={borrador.plataformas[p.id].titulo.length} maximo={limites[p.id].titulo} />
                      </span>
                      <input
                    type="text"
                        value={borrador.plataformas[p.id].titulo}
                        maxLength={limites[p.id].titulo}
                        disabled={!editable}
                        onChange={(e) => cambiarPlataforma(p.id, "titulo", e.target.value)}
                      />
                    </label>
                  )}
                  <label>
                    <span className="etiqueta-contador">
                      {limites[p.id].titulo > 0 ? "Descripción" : "Texto"}{" "}
                      <Contador valor={borrador.plataformas[p.id].texto.length} maximo={limites[p.id].texto} />
                    </span>
                    <textarea
                      value={borrador.plataformas[p.id].texto}
                      maxLength={limites[p.id].texto}
                      rows={4}
                      disabled={!editable}
                      onChange={(e) => cambiarPlataforma(p.id, "texto", e.target.value)}
                    />
                  </label>
                  <label>
                    <span className="etiqueta-contador">
                      Hashtags{" "}
                      <Contador
                        valor={separarEtiquetas(borrador.plataformas[p.id].hashtags).length}
                        maximo={limites[p.id].hashtags}
                      />
                    </span>
                    <input
                    type="text"
                      value={borrador.plataformas[p.id].hashtags}
                      disabled={!editable}
                      onChange={(e) => cambiarPlataforma(p.id, "hashtags", e.target.value)}
                    />
                  </label>
                  <p className="texto-secundario">
                    Los límites de caracteres son de ClipperAI, para que el texto se lea completo. No son los de la red.
                  </p>
                </div>
              ) : null,
            )}

            {pestana === "subtitulos" && (
              <div className="campos-publicacion">
                <h4>Subtítulos (SRT)</h4>
                {subtitulos === null ? (
                  <p className="texto-secundario">Cargando…</p>
                ) : (
                  <>
                    <p>
                      <span className={`insignia ${subtitulos.disponible ? "ok" : "neutral"}`}>
                        {subtitulos.disponible ? "Disponibles" : "No disponibles"}
                      </span>{" "}
                      <span className="texto-secundario">
                        Intervalo {formatearTiempoMs(subtitulos.inicio_ms)} a {formatearTiempoMs(subtitulos.fin_ms)}
                        {subtitulos.cobertura !== null && `. Cobertura de la transcripción: ${subtitulos.cobertura}`}
                      </span>
                    </p>
                    {subtitulos.disponible ? (
                      <>
                        <p className="texto-secundario">
                          {subtitulos.bloques} {subtitulos.bloques === 1 ? "bloque" : "bloques"} de subtítulo. Los tiempos empiezan en cero al inicio vigente del
                          clip.
                        </p>
                        <div className="fila-acciones">
                          <a className="boton secundario" href={urlDescargaSubtitulos(candidatoId)} download>
                            Descargar SRT
                          </a>
                        </div>
                      </>
                    ) : (
                      <p className="texto-secundario">{subtitulos.motivo}</p>
                    )}
                    <p className="texto-secundario">
                      La edición manual de subtítulos queda para una etapa posterior. Hoy se generan solo desde la
                      transcripción.
                    </p>
                  </>
                )}
              </div>
            )}

            {pestana === "resumen" && <ResumenPaquete preparacion={preparacion} sucio={sucio} />}

            {pestana === "versiones" && (
              <div className="campos-publicacion">
                <h4>Historial de versiones ({historial.versiones.length})</h4>
                {historial.versiones.length === 0 ? (
                  <p className="texto-secundario">Todavía no hay versiones guardadas.</p>
                ) : (
                  <ol className="lista-versiones">
                    {historial.versiones.map((v) => (
                      <li key={v.id}>
                        <div>
                          <strong>Versión {v.numero}</strong>
                          {v.id === vigente?.id && <span className="insignia ok"> Vigente</span>}{" "}
                          <span className="texto-secundario">
                            {etiquetaOrigen(v)}
                            {v.restaurada_de ? `, copia de la versión ${v.restaurada_de}` : ""} ·{" "}
                            {new Date(v.creado).toLocaleString("es")}
                          </span>
                        </div>
                        <div>{v.titulo ?? "Sin título"}</div>
                        {editable && v.id !== vigente?.id && (
                          <button
                            className="boton secundario pequeno"
                            type="button"
                            disabled={ocupado}
                            onClick={() => restaurar(v.numero)}
                          >
                            Restaurar esta versión
                          </button>
                        )}
                      </li>
                    ))}
                  </ol>
                )}
                <p className="texto-secundario">
                  Restaurar crea una versión nueva con ese contenido. Ninguna versión se borra ni se modifica.
                </p>
              </div>
            )}
          </div>

          {editable && (
            <div className="barra-guardado">
              {sucio ? (
                <span className="insignia aviso" role="status">Cambios sin guardar</span>
              ) : (
                <span className="texto-secundario" role="status">Todo guardado</span>
              )}
              <div className="fila-acciones">
                <button className="boton" type="button" disabled={ocupado || !sucio || problemas.length > 0} onClick={guardar}>
                  Guardar como nueva versión
                </button>
                <button className="boton secundario" type="button" disabled={ocupado || !sucio} onClick={descartarCambios}>
                  Descartar cambios
                </button>
                <button className="boton secundario" type="button" disabled={ocupado} onClick={regenerar}>
                  {vigente === null ? "Generar contenido" : "Regenerar contenido"}
                </button>
              </div>
              {problemas.map((texto) => (
                <p key={texto} className="mensaje-error" role="alert">{texto}</p>
              ))}
            </div>
          )}
        </>
      )}
    </section>
  );
}

function ResumenPaquete({ preparacion, sucio }: { preparacion: PreparacionClip | null; sucio: boolean }) {
  if (preparacion === null) return <p className="texto-secundario">Cargando…</p>;
  const listos = preparacion.recursos.filter((r) => r.estado === "listo").length;
  return (
    <div className="campos-publicacion">
      <h4>Resumen del paquete</h4>
      {sucio && (
        <p className="texto-secundario" role="status">
          Hay cambios sin guardar. El resumen muestra lo que está guardado.
        </p>
      )}
      <p>
        <span className={`insignia ${preparacion.listo_para_paquete ? "ok" : "aviso"}`}>
          {preparacion.listo_para_paquete ? "Listo para el paquete" : "Falta preparar recursos"}
        </span>{" "}
        <span className="texto-secundario">
          {listos} de {preparacion.recursos.length} recursos listos
        </span>
      </p>
      <dl className="datos-clip">
        <dt>Intervalo</dt>
        <dd>
          {formatearTiempoMs(preparacion.limites.inicio_ms)} a {formatearTiempoMs(preparacion.limites.fin_ms)}
          {preparacion.limites.editado ? " (ajustado)" : ""}
        </dd>
        <dt>Duración</dt>
        <dd>{(preparacion.limites.duracion_ms / 1000).toFixed(1).replace(".", ",")} s</dd>
        <dt>Título</dt>
        <dd>{preparacion.titulo ?? "—"}</dd>
        <dt>Descripción</dt>
        <dd>{preparacion.descripcion ?? "—"}</dd>
        <dt>Hashtags</dt>
        <dd>{preparacion.hashtags.length > 0 ? preparacion.hashtags.join(" ") : "—"}</dd>
      </dl>
      <ul className="lista-recursos">
        {preparacion.recursos.map((r) => (
          <li key={r.id}>
            <span className={`insignia ${CLASE_RECURSO[r.estado]}`}>{ETIQUETA_RECURSO[r.estado]}</span> {r.etiqueta}
            {r.detalle !== null && <span className="texto-secundario"> · {r.detalle}</span>}
          </li>
        ))}
      </ul>
      <p className="texto-secundario">
        Exportación original:{" "}
        <span className={`insignia ${CLASE_EXPORTACION[preparacion.exportaciones.original.estado]}`}>
          {ETIQUETA_EXPORTACION[preparacion.exportaciones.original.estado]}
        </span>{" "}
        Vertical 9:16:{" "}
        <span className={`insignia ${CLASE_EXPORTACION[preparacion.exportaciones.vertical_9_16.estado]}`}>
          {ETIQUETA_EXPORTACION[preparacion.exportaciones.vertical_9_16.estado]}
        </span>
      </p>
      <p className="texto-secundario">
        El ZIP con los videos, los textos por plataforma, los metadatos y el README se arma en la pantalla de
        exportación del video.
      </p>
    </div>
  );
}

function mensajeDe(error: unknown): string {
  return error instanceof Error ? error.message : "Error inesperado.";
}
