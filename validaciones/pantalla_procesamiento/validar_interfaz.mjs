// Prueba de la pantalla de procesamiento: Chrome headless por DevTools y un análisis REAL en una copia aislada.
// Datos: carpeta aislada con un fragmento de 4 minutos de Warzone.mp4 ($KIROCREW_SCRATCH\proc_real), backend 8000 y
// next start 3000 apuntando a esa carpeta. La base principal no se toca.
// Las partes F y G usan respuestas de la API alteradas a propósito (SIMULADAS) y se rotulan como tales.
// Sin capturas (las hace Jose a mano): comprobaciones del DOM contra la API.
// Uso: node validar_interfaz.mjs   ->   resultados_interfaz.json
import { spawn } from "node:child_process";
import { writeFileSync } from "node:fs";

const RAIZ = "C:\\Jose\\ClipperAI\\validaciones\\pantalla_procesamiento";
const VIDEO_RUTA = `${process.env.KIROCREW_SCRATCH}\\proc_real\\corto.mp4`;
const ORIGEN = "http://127.0.0.1:3000";
const PUERTO = 9301;
const res = { pruebas: [], excepciones: [], red_http: [], muestras: [] };
const prueba = (nombre, ok, detalle = {}) => {
  res.pruebas.push({ nombre, ok: !!ok, ...detalle });
  console.log(ok ? "OK   " : "FALLA", nombre, JSON.stringify(detalle).slice(0, 300));
};
const dormir = (ms) => new Promise((r) => setTimeout(r, ms));
const hdr = { Origin: ORIGEN, "Content-Type": "application/json" };
const api = async (ruta, cuerpo) => {
  const r = await fetch(`${ORIGEN}/api/backend/${ruta}`, cuerpo === undefined ? { headers: hdr } : { method: "POST", headers: hdr, body: JSON.stringify(cuerpo) });
  return r.json();
};

const chrome = spawn("C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe", [
  "--headless=new", `--remote-debugging-port=${PUERTO}`, `--user-data-dir=${process.env.KIROCREW_SCRATCH}\\perfil_proc`, "--no-first-run", "about:blank",
], { stdio: "ignore" });
let pagina;
for (let i = 0; i < 60 && !pagina; i++) {
  try { pagina = (await (await fetch(`http://127.0.0.1:${PUERTO}/json/list`)).json()).find((t) => t.type === "page"); } catch { await dormir(500); }
}
const ws = new WebSocket(pagina.webSocketDebuggerUrl);
await new Promise((ok, mal) => { ws.onopen = ok; ws.onerror = mal; });
let n = 0;
const pend = new Map();
let manejadorPausa = null;
// Respuestas de producción que recibió la propia página: la pantalla debe mostrar exactamente lo que dicen.
const pedidosPagina = new Map();
const respuestasPagina = [];
let ignorarRed = false;
ws.onmessage = (m) => {
  const msg = JSON.parse(m.data);
  if (msg.id !== undefined) { const p = pend.get(msg.id); pend.delete(msg.id); msg.error ? p.mal(new Error(msg.error.message)) : p.ok(msg.result); return; }
  if (msg.method === "Runtime.exceptionThrown") res.excepciones.push(msg.params.exceptionDetails.exception?.description ?? msg.params.exceptionDetails.text);
  else if (msg.method === "Network.responseReceived" && msg.params.response.status >= 400 && !ignorarRed && !msg.params.response.url.endsWith("/favicon.ico")) res.red_http.push({ url: msg.params.response.url, estado: msg.params.response.status });
  else if (msg.method === "Fetch.requestPaused" && manejadorPausa) void manejadorPausa(msg.params);
  if (msg.method === "Network.responseReceived" && /\/produccion\?video_id=/.test(msg.params.response.url)) pedidosPagina.set(msg.params.requestId, true);
  if (msg.method === "Network.loadingFinished" && pedidosPagina.has(msg.params.requestId)) {
    pedidosPagina.delete(msg.params.requestId);
    enviar("Network.getResponseBody", { requestId: msg.params.requestId })
      .then((r) => { const v = JSON.parse(r.body).videos[0]; respuestasPagina.push(Object.fromEntries(v.etapas.map((e) => [e.id, e]))); })
      .catch(() => undefined);
  }
};
const enviar = (method, params = {}) => new Promise((ok, mal) => { const id = ++n; pend.set(id, { ok, mal }); ws.send(JSON.stringify({ id, method, params })); });
const ev = async (e) => {
  const r = await enviar("Runtime.evaluate", { expression: e, returnByValue: true, awaitPromise: true });
  if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description ?? "error");
  return r.result.value;
};
const esperar = async (e, lim = 45000) => { const t = Date.now(); while (Date.now() - t < lim) { if (await ev(e).catch(() => false)) return; await dormir(200); } throw new Error(`Tiempo agotado: ${e}`); };
const raton = (tipo, x, y) => enviar("Input.dispatchMouseEvent", { type: tipo, x, y, button: tipo === "mouseMoved" ? "none" : "left", buttons: tipo === "mouseReleased" ? 0 : 1, clickCount: 1 });
async function clic(expr) {
  const r = await ev(`(() => { const e = (${expr}); if (!e) return null; e.scrollIntoView({ block: 'center' }); const b = e.getBoundingClientRect(); return { x: b.left + b.width / 2, y: b.top + b.height / 2, dis: !!e.disabled }; })()`);
  if (r === null) throw new Error(`No existe: ${expr}`);
  if (r.dis) throw new Error(`Deshabilitado: ${expr}`);
  await raton("mouseMoved", r.x, r.y); await raton("mousePressed", r.x, r.y); await raton("mouseReleased", r.x, r.y);
  await dormir(250);
}
const abrir = async (url, listo) => { await enviar("Page.navigate", { url: `${ORIGEN}${url}` }); await esperar(listo); await dormir(1200); };
const tam = (w, h, mobile = false) => enviar("Emulation.setDeviceMetricsOverride", { width: w, height: h, deviceScaleFactor: 1, mobile });

// Lo que debe mostrar la pantalla para una etapa del backend.
const visibleEsperado = (e) => {
  if (e.estado === "completado") return "Completada";
  if (e.estado === "atencion") return "Completada en parte";
  if (e.estado === "error") return "Error";
  if (e.estado === "en_progreso") return e.en_cola ? "En cola" : "En proceso";
  if (e.estado === "no_iniciado") return e.opcional ? "No solicitada" : "Pendiente";
  return "Pendiente";
};
const IDS = ["audio", "video", "seleccion", "contexto_visual", "transcripcion"];
const leerPantalla = () => ev(`(() => ({
  situacion: document.querySelector('.pantalla-proc')?.dataset.situacion ?? null,
  estado: document.querySelector('.proc-estado')?.textContent ?? null,
  ahora: document.querySelector('.proc-ahora')?.textContent ?? '',
  transcurrido: [...document.querySelectorAll('.proc-datos > div')].find(d => d.querySelector('dt').textContent.includes('Tiempo'))?.querySelector('dd').textContent ?? null,
  etapas: Object.fromEntries([...document.querySelectorAll('.proc-linea')].map(l => [l.dataset.etapa, { texto: l.querySelector('.insignia').textContent.trim(), barra: !!l.querySelector('progress'), indeterminada: !!l.querySelector('.proc-indeterminado') }])),
}))()`);

await enviar("Runtime.enable"); await enviar("Network.enable"); await enviar("Page.enable");
await tam(1920, 1080);

const RANGO = { "Pendiente": 0, "No solicitada": 0, "En cola": 1, "En proceso": 2, "Completada": 3, "Completada en parte": 3, "Error": 3 };
const TERMINADO = (s) => s === "completado" || s === "completado_avisos";

try {
  await enviar("Page.navigate", { url: `${ORIGEN}/` }); await dormir(2000); await ev("localStorage.clear()");
  // ===== A. ESTADOS VACÍOS (base aislada, sin proyectos) =====
  await abrir(`/procesamiento`, `!!document.querySelector('.vacio-modulo')`);
  const vacio = await ev(`document.querySelector('.vacio-modulo').textContent`);
  prueba("A. Sin videos: estado vacío con acción", vacio.includes("Todavía no hay videos") && (await ev(`!!document.querySelector('.vacio-modulo a')`)), { texto: vacio.slice(0, 120) });

  const proyecto = await api("proyectos", { nombre: "Prueba procesamiento" });
  const video = await api("videos", { proyecto_id: proyecto.id, ruta: VIDEO_RUTA });
  if (!video.id) throw new Error(`No se importó el video: ${JSON.stringify(video)}`);
  const P = proyecto.id, V = video.id;
  const prod = async () => (await api(`proyectos/${P}/produccion?video_id=${V}`)).videos[0];

  // ===== B. VIDEO SIN PROCESAR =====
  await abrir(`/procesamiento?proyecto=${P}&video=${V}`, `!!document.querySelector('.pantalla-proc .proc-ahora')`);
  let s = await leerPantalla();
  prueba("B. Sin procesar: situación 'Sin iniciar' y formulario para empezar", s.situacion === "sin_iniciar" && (await ev(`!!document.querySelector('.modulo-procesar')`)), { s: s.estado, ahora: s.ahora });
  prueba("B. Sin procesar: etapas opcionales como 'No solicitada', obligatorias 'Pendiente'", s.etapas.contexto_visual.texto === "No solicitada" && s.etapas.audio.texto === "Pendiente", { etapas: s.etapas });
  prueba("B. Sin procesar: ningún porcentaje ni barra inventados", Object.values(s.etapas).every((e) => !e.barra && !e.indeterminada && !e.texto.includes("%")));
  prueba("B. Duración del video mostrada", (await ev(`document.querySelector('.proc-datos').textContent.includes('Duración del video')`)));

  // ===== C. ANÁLISIS REAL: inicio desde Análisis =====
  await abrir(`/analisis?proyecto=${P}&video=${V}`, `!!document.querySelector('.modulo-procesar')`);
  await clic(`[...document.querySelectorAll('.modulo-procesar button')].find(b => b.textContent.includes('Analizar video'))`);
  await esperar(`location.pathname === '/procesamiento'`, 30000);
  prueba("C. Al iniciar el análisis se abre la pantalla de procesamiento", (await ev("location.search")) === `?proyecto=${P}&video=${V}`);
  await esperar(`!!document.querySelector('.proc-linea')`);

  let reiniciado = false, probadoMenu = false, t0 = null, t1 = null;
  const vistos = new Set();
  const incoherencias = [];
  const historial = []; // estados esperados por muestra, para tolerar el desfase entre la lectura de la API y la del DOM
  const inicio = Date.now();
  let final = null;
  while (Date.now() - inicio < 15 * 60 * 1000) {
    const [p, pantalla] = [await prod(), await leerPantalla()];
    const mapa = Object.fromEntries(p.etapas.map((e) => [e.id, e]));
    // Da tiempo a que llegue el cuerpo de la última respuesta que la página ya pudo haber pintado.
    await dormir(400);
    historial.push({
      api: Object.fromEntries(IDS.map((id) => [id, visibleEsperado(mapa[id])])),
      pct: Object.fromEntries(IDS.map((id) => [id, mapa[id].estado === "en_progreso" && !mapa[id].en_cola && mapa[id].progreso > 0 ? mapa[id].progreso : null])),
      pantalla: Object.fromEntries(IDS.map((id) => [id, pantalla.etapas[id]?.texto ?? ""])),
      t: Math.round((Date.now() - inicio) / 1000),
      respuestas: respuestasPagina.slice(-3),
    });
    for (const id of IDS) vistos.add(`${id}:${visibleEsperado(mapa[id])}`);
    res.muestras.push({ s: Math.round((Date.now() - inicio) / 1000), situacion: pantalla.situacion, etapas: Object.fromEntries(IDS.map((id) => [id, pantalla.etapas[id]?.texto])), transcurrido: pantalla.transcurrido });
    if (pantalla.situacion === "procesando" && t0 === null) { t0 = { v: pantalla.transcurrido, t: Date.now() }; }
    if (t0 !== null && t1 === null && Date.now() - t0.t > 4000 && !TERMINADO(pantalla.situacion)) { t1 = pantalla.transcurrido; }
    // Recuperación: actualizar el navegador a mitad del procesamiento.
    if (!reiniciado && pantalla.situacion === "procesando" && IDS.some((id) => mapa[id].estado === "en_progreso" && mapa[id].en_cola)) {
      const antes = Object.fromEntries(IDS.map((id) => [id, visibleEsperado(mapa[id])]));
      await enviar("Page.reload");
      await esperar(`!!document.querySelector('.proc-linea')`);
      await dormir(800);
      const despues = await leerPantalla();
      const pNuevo = await prod();
      const esperado = Object.fromEntries(IDS.map((id) => [id, visibleEsperado(pNuevo.etapas.find((e) => e.id === id))]));
      const real = Object.fromEntries(IDS.map((id) => [id, despues.etapas[id]?.texto.replace(/ · \d+ %$/, "")]));
      prueba("C. Recuperación tras actualizar el navegador a mitad del proceso", JSON.stringify(real) === JSON.stringify(esperado) && despues.situacion !== "sin_iniciar", { antes, despues: real });
      reiniciado = true;
    }
    // Volver al módulo desde otra pantalla por el menú lateral.
    if (!probadoMenu && reiniciado && !TERMINADO(pantalla.situacion)) {
      await abrir(`/biblioteca?proyecto=${P}`, `document.body.innerText.length > 100`);
      await clic(`[...document.querySelectorAll('.barra-lateral a.opcion')].find(a => a.textContent.trim() === 'Procesamiento')`);
      await esperar(`location.pathname === '/procesamiento' && location.search.includes('video=') && !!document.querySelector('.proc-linea')`);
      prueba("C. Volver al módulo por el menú recupera el mismo video en curso", (await ev("location.search")) === `?proyecto=${P}&video=${V}`);
      probadoMenu = true;
    }
    if (TERMINADO(pantalla.situacion)) { final = pantalla; break; }
    if (pantalla.situacion === "error") { final = pantalla; break; }
    await dormir(1500);
  }
  // Cada muestra de pantalla se compara con las tres últimas respuestas que recibió la página (React puede ir un
  // render por detrás y el cuerpo de la última llega en paralelo): estado y porcentaje deben salir de ellas, sin inventar nada.
  historial.forEach((h) => {
    const base = h.respuestas;
    if (base.length === 0) return;
    for (const id of IDS) {
      const real = h.pantalla[id].replace(/ · \d+ %$/, "");
      if (!base.some((r) => visibleEsperado(r[id]) === real)) incoherencias.push({ id, pantalla: real, pagina: base.map((r) => visibleEsperado(r[id])), t: h.t });
      const pct = /· (\d+) %/.exec(h.pantalla[id])?.[1];
      if (pct !== undefined && !base.some((r) => r[id].estado === "en_progreso" && !r[id].en_cola && r[id].progreso === Number(pct))) incoherencias.push({ id, porcentaje_no_informado: pct, pagina: base.map((r) => r[id].progreso), t: h.t });
    }
  });
  const estadosVistos = [...vistos].sort();
  prueba("C. Estados de la pantalla = estados reales del backend en cada muestra", incoherencias.length === 0, { muestras: res.muestras.length, incoherencias: incoherencias.slice(0, 5) });
  prueba("C. Se observó 'En cola' y 'En proceso' en etapas reales", estadosVistos.some((x) => x.endsWith(":En cola")) && estadosVistos.some((x) => x.endsWith(":En proceso")), { estadosVistos });
  prueba("C. El tiempo transcurrido avanza con el reloj", t0 !== null && t1 !== null && t0.v !== t1, { primero: t0?.v, despues: t1 });
  prueba("C. El análisis real terminó (obligatorias completas)", TERMINADO(final?.situacion), { situacion: final?.situacion, segundos: Math.round((Date.now() - inicio) / 1000) });
  // Si una etapa opcional falló de verdad (p. ej. transcripción sin voz), la pantalla debe decirlo sin dar el análisis por fallido.
  const pReal = await prod();
  const opcionalFallida = pReal.etapas.find((e) => e.opcional && e.estado === "error");
  if (opcionalFallida) {
    const caja = await ev(`document.querySelector('.proc-error')?.textContent ?? ''`);
    prueba(`C (REAL). Error de una etapa opcional (${opcionalFallida.id}): se informa con su motivo y no invalida el análisis`,
      final.situacion === "completado_avisos" && caja.includes(opcionalFallida.titulo) && caja.includes("no se completó") && (await ev(`!!document.querySelector('.proc-final')`)),
      { detalle: opcionalFallida.detalle, caja: caja.slice(0, 200) });
  }

  // ===== D. FINALIZACIÓN =====
  const pFinal = await prod();
  prueba("D. Etapas obligatorias y contexto visual completadas en el backend", ["audio", "video", "seleccion", "contexto_visual"].every((id) => pFinal.etapas.find((e) => e.id === id).estado === "completado"), { etapas: Object.fromEntries(pFinal.etapas.slice(1, 6).map((e) => [e.id, e.estado])) });
  const textoFinal = await ev(`document.querySelector('.proc-final')?.textContent ?? ''`);
  prueba("D. Resumen final con el número real de candidatos", textoFinal.includes(`${pFinal.conteos.detectados}`) && textoFinal.includes("candidatos detectados"), { texto: textoFinal.slice(0, 160), detectados: pFinal.conteos.detectados });
  const enlaces = await ev(`[...document.querySelectorAll('.proc-final a')].map(a => a.getAttribute('href'))`);
  prueba("D. Enlaces a Análisis y Biblioteca", enlaces.length === 2 && enlaces[0].startsWith("/analisis") && enlaces[1].startsWith("/biblioteca"), { enlaces });
  s = await leerPantalla();
  prueba("D. Terminado: ya no consulta ni muestra reloj en vivo", s.transcurrido !== null && !(await ev(`document.querySelector('.proc-datos').textContent.includes('Tiempo transcurrido')`)));
  await clic(`document.querySelector('.proc-final a')`);
  await esperar(`location.pathname === '/analisis'`);
  prueba("D. 'Ver el análisis' abre Análisis del mismo video", (await ev("location.search")) === `?proyecto=${P}&video=${V}`);

  // ===== E. RECARGA YA TERMINADO =====
  await abrir(`/procesamiento?proyecto=${P}&video=${V}`, `!!document.querySelector('.proc-final')`);
  prueba("E. Al volver a un análisis terminado se muestra su resumen", true);

  // ===== F. SIMULADO: error en una etapa =====
  const base = await prod();
  const pausa = (modificar) => async (p) => {
    const url = p.request.url;
    try {
      const real = await (await fetch(url, { headers: { Origin: ORIGEN } })).json();
      const cuerpo = Buffer.from(JSON.stringify(modificar(real))).toString("base64");
      await enviar("Fetch.fulfillRequest", { requestId: p.requestId, responseCode: 200, responseHeaders: [{ name: "Content-Type", value: "application/json" }], body: cuerpo });
    } catch { await enviar("Fetch.continueRequest", { requestId: p.requestId }).catch(() => undefined); }
  };
  let posts = 0;
  const contarPost = (p) => { if (p.request.method === "POST" && p.request.url.includes("/produccion")) posts += 1; };
  manejadorPausa = async (p) => { contarPost(p); if (p.request.method === "GET" && p.request.url.includes("/produccion")) return pausa((r) => { const v = r.videos[0]; const e = v.etapas.find((x) => x.id === "video"); e.estado = "error"; e.detalle = "SIMULADO: el análisis de video no terminó."; v.en_curso = []; return r; })(p); await enviar("Fetch.continueRequest", { requestId: p.requestId }); };
  await enviar("Fetch.enable", { patterns: [{ urlPattern: "*produccion*" }] });
  await abrir(`/procesamiento?proyecto=${P}&video=${V}`, `!!document.querySelector('.proc-error')`);
  const err = await ev(`document.querySelector('.proc-error').textContent`);
  prueba("F (SIMULADO). Error: dice la etapa y el motivo", err.includes("Análisis de video") && err.includes("SIMULADO"), { texto: err.slice(0, 160) });
  s = await leerPantalla();
  prueba("F (SIMULADO). Error: situación 'Con error' y etapa en rojo", s.situacion === "error" && s.etapas.video.texto === "Error");
  prueba("F (SIMULADO). Error: no se reinició nada solo", posts === 0, { posts });
  await clic(`[...document.querySelectorAll('.proc-error button')].find(b => b.textContent.includes('Reintentar'))`);
  await dormir(1500);
  prueba("F (SIMULADO). Reintentar usa el endpoint existente (una sola petición POST de producción)", posts === 1, { posts });
  await enviar("Fetch.disable");

  // ===== G. SIMULADO: pérdida de conexión durante el procesamiento =====
  let respuestas = 0;
  manejadorPausa = async (p) => {
    if (!p.request.url.includes("/produccion") || p.request.method !== "GET") return enviar("Fetch.continueRequest", { requestId: p.requestId });
    respuestas += 1;
    if (respuestas <= 1) return pausa((r) => { const v = r.videos[0]; const e = v.etapas.find((x) => x.id === "contexto_visual"); e.estado = "en_progreso"; e.en_cola = false; e.progreso = 0; e.detalle = "SIMULADO"; v.en_curso = ["contexto_visual"]; return r; })(p);
    return enviar("Fetch.failRequest", { requestId: p.requestId, errorReason: "ConnectionRefused" });
  };
  ignorarRed = true;
  await enviar("Fetch.enable", { patterns: [{ urlPattern: "*produccion*" }] });
  await abrir(`/procesamiento?proyecto=${P}&video=${V}`, `document.querySelector('.pantalla-proc')?.dataset.situacion === 'procesando'`);
  prueba("G (SIMULADO). Etapa en proceso sin porcentaje: barra indeterminada, sin cifra", (await ev(`!!document.querySelector('.proc-linea[data-etapa=contexto_visual] .proc-indeterminado') && !document.querySelector('.proc-linea[data-etapa=contexto_visual] .insignia').textContent.includes('%')`)));
  await esperar(`!!document.querySelector('.mensaje-aviso-barra')`, 20000);
  prueba("G (SIMULADO). Sin conexión: avisa que el trabajo sigue en el servidor", (await ev(`document.querySelector('.mensaje-aviso-barra').textContent.includes('sigue ejecutándose')`)));
  manejadorPausa = null;
  await enviar("Fetch.disable");
  ignorarRed = false;
  await esperar(`!document.querySelector('.mensaje-aviso-barra')`, 30000);
  prueba("G (SIMULADO). Al volver la conexión el aviso desaparece y el estado se recupera", TERMINADO((await leerPantalla()).situacion));

  // ===== H. RESPONSIVE =====
  for (const [w, h, mobile] of [[1920, 1080, false], [1366, 768, false], [1024, 768, false], [390, 844, true]]) {
    await tam(w, h, mobile);
    await abrir(`/procesamiento?proyecto=${P}&video=${V}`, `!!document.querySelector('.proc-final')`);
    const d = await ev(`(() => ({ scroll: document.documentElement.scrollWidth, fuera: [...document.querySelectorAll('.pantalla-proc *')].filter(e => { const b = e.getBoundingClientRect(); return b.width > 0 && b.right > ${w} + 1; }).map(e => e.className || e.tagName).slice(0, 5) }))()`);
    prueba(`H. ${w}x${h}: sin desbordamiento horizontal`, d.scroll <= w + 1 && d.fuera.length === 0, d);
  }
  await tam(1920, 1080);

  // ===== I. NO REGRESIÓN =====
  for (const [ruta, listo, nombre] of [
    [`/analisis?proyecto=${P}&video=${V}`, `!!document.querySelector('.pipeline')`, "Análisis"],
    [`/exportacion?proyecto=${P}&video=${V}`, `!!document.querySelector('.modulo-titulo')`, "Exportación"],
    [`/biblioteca?proyecto=${P}`, `document.body.innerText.length > 200`, "Biblioteca"],
    [`/proyectos/${P}`, `document.querySelectorAll('.produccion-fila').length > 0`, "Proyecto"],
    [`/proyectos/${P}/videos/${V}/revision`, `!!document.querySelector('.produccion-panel')`, "Revisión"],
  ]) { await abrir(ruta, listo); prueba(`I. ${nombre} sigue cargando`, true); }
} catch (e) {
  prueba("Ejecución de la prueba", false, { error: String(e.message ?? e) });
}

prueba("Sin excepciones en la consola del navegador", res.excepciones.length === 0, { excepciones: res.excepciones.slice(0, 3) });
prueba("Sin respuestas HTTP >= 400 de la API (fuera de las pruebas simuladas)", res.red_http.length === 0, { red_http: res.red_http.slice(0, 5) });
writeFileSync(`${RAIZ}\\resultados_interfaz.json`, JSON.stringify(res, null, 2));
const fallas = res.pruebas.filter((p) => !p.ok).length;
console.log(`\n${res.pruebas.length - fallas} de ${res.pruebas.length} pruebas pasan`);
chrome.kill();
ws.close();
process.exit(fallas === 0 ? 0 : 1);
