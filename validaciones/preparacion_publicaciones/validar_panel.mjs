// Validación visual y funcional del panel "Preparar publicación" (D-101). Chrome headless por CDP, con ratón y teclado reales.
// Playwright no está instalado y no se instala. Trabaja sobre la copia aislada de Warzone2 (datos en $KIROCREW_SCRATCH\w2_copia),
// con el backend y el frontend de prueba en los puertos 8000 y 3000. No toca la base principal.
import { spawn } from "node:child_process";
import { existsSync, mkdirSync, readdirSync, readFileSync, statSync, writeFileSync } from "node:fs";

const RAIZ = "C:\\Jose\\ClipperAI\\validaciones\\preparacion_publicaciones";
const CAPTURAS = `${RAIZ}\\capturas`;
const DESCARGAS = `${RAIZ}\\descargas`;
const PERFIL = `${process.env.KIROCREW_SCRATCH}\\perfil_chrome_prep`;
const ORIGEN = "http://127.0.0.1:3000";
const PUERTO = 9231;
mkdirSync(CAPTURAS, { recursive: true });
mkdirSync(DESCARGAS, { recursive: true });

const res = { pruebas: [], consola: [], excepciones: [], red_fallos: [], red_http: [], responsive: [], mediciones: {} };
const prueba = (nombre, ok, detalle = {}) => {
  res.pruebas.push({ nombre, ok, ...detalle });
  console.log(ok ? "OK   " : "FALLA", nombre, JSON.stringify(detalle).slice(0, 300));
};
const dormir = (ms) => new Promise((r) => setTimeout(r, ms));
const api = async (ruta) => (await fetch(`${ORIGEN}/api/backend/${ruta}`, { headers: { Origin: ORIGEN } })).json();

const chrome = spawn("C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe", [
  "--headless=new", `--remote-debugging-port=${PUERTO}`, `--user-data-dir=${PERFIL}`, "--no-first-run", "about:blank",
], { stdio: "ignore" });
let pagina;
for (let i = 0; i < 60 && !pagina; i++) {
  try { pagina = (await (await fetch(`http://127.0.0.1:${PUERTO}/json/list`)).json()).find((t) => t.type === "page"); } catch { await dormir(500); }
}
const ws = new WebSocket(pagina.webSocketDebuggerUrl);
await new Promise((ok, mal) => { ws.onopen = ok; ws.onerror = mal; });
let n = 0;
const pend = new Map();
const urls = new Map();
ws.onmessage = (m) => {
  const msg = JSON.parse(m.data);
  if (msg.id !== undefined) { const p = pend.get(msg.id); pend.delete(msg.id); msg.error ? p.mal(new Error(msg.error.message)) : p.ok(msg.result); return; }
  const { method: me, params: pa } = msg;
  if (me === "Runtime.consoleAPICalled") res.consola.push({ tipo: pa.type, texto: pa.args.map((a) => a.value ?? a.description ?? "").join(" ") });
  else if (me === "Runtime.exceptionThrown") res.excepciones.push(pa.exceptionDetails.exception?.description ?? pa.exceptionDetails.text);
  else if (me === "Log.entryAdded") res.consola.push({ tipo: `log.${pa.entry.level}`, texto: pa.entry.text, url: pa.entry.url });
  else if (me === "Network.requestWillBeSent") urls.set(pa.requestId, pa.request.url);
  else if (me === "Network.loadingFailed") res.red_fallos.push({ url: urls.get(pa.requestId), error: pa.errorText, cancelado: pa.canceled === true });
  else if (me === "Network.responseReceived" && pa.response.status >= 400) res.red_http.push({ url: pa.response.url, estado: pa.response.status });
  else if (me === "Page.javascriptDialogOpening") { res.dialogos = [...(res.dialogos ?? []), pa.message]; enviar("Page.handleJavaScriptDialog", { accept: true }); }
};
const enviar = (method, params = {}) => new Promise((ok, mal) => { const id = ++n; pend.set(id, { ok, mal }); ws.send(JSON.stringify({ id, method, params })); });
const ev = async (e) => {
  const r = await enviar("Runtime.evaluate", { expression: e, returnByValue: true, awaitPromise: true });
  if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description ?? "error");
  return r.result.value;
};
const esperar = async (e, lim = 60000) => { const t = Date.now(); while (Date.now() - t < lim) { if (await ev(e).catch(() => false)) return; await dormir(200); } throw new Error(`Tiempo agotado: ${e}`); };
const vp = (w, h) => enviar("Emulation.setDeviceMetricsOverride", { width: w, height: h, deviceScaleFactor: 1, mobile: false });

// --- Entrada real ---
const raton = (tipo, x, y) => enviar("Input.dispatchMouseEvent", { type: tipo, x, y, button: tipo === "mouseMoved" ? "none" : "left", buttons: tipo === "mouseReleased" ? 0 : 1, clickCount: 1 });
/** Hace visible el elemento que devuelve `expr` y lo pulsa con el ratón en su centro. */
async function clic(expr) {
  const r = await ev(`(() => { const e = (${expr}); if (!e) return null; e.scrollIntoView({ block: 'center' }); const b = e.getBoundingClientRect(); return { x: b.left + b.width / 2, y: b.top + b.height / 2, dis: !!e.disabled }; })()`);
  if (r === null) throw new Error(`No existe: ${expr}`);
  if (r.dis) throw new Error(`Deshabilitado: ${expr}`);
  await raton("mouseMoved", r.x, r.y); await raton("mousePressed", r.x, r.y); await raton("mouseReleased", r.x, r.y);
  await dormir(150);
}
const tecla = async (key, code, extra = {}) => {
  await enviar("Input.dispatchKeyEvent", { type: "keyDown", key, code, ...extra });
  await enviar("Input.dispatchKeyEvent", { type: "keyUp", key, code });
};
async function teclear(texto) {
  for (const c of texto) {
    await enviar("Input.dispatchKeyEvent", { type: "keyDown", key: c, text: c });
    await enviar("Input.dispatchKeyEvent", { type: "keyUp", key: c });
  }
}
/** Pulsa el campo con el ratón, selecciona todo su contenido y escribe `texto` tecla a tecla. */
async function escribir(expr, texto) {
  await clic(expr);
  await ev(`document.activeElement.select && document.activeElement.select()`);
  await tecla("Backspace", "Backspace");
  await teclear(texto);
}
const panelJs = `document.querySelector('.panel-publicacion')`;
const campos = `[...${panelJs}.querySelectorAll('[role=tabpanel] input, [role=tabpanel] textarea')]`;
const campo = (i) => `${campos}[${i}]`;
const valores = () => ev(`${campos}.map(e => e.value)`);
const pestana = async (nombre) => {
  await clic(`[...${panelJs}.querySelectorAll('[role=tab]')].find(b => b.textContent.trim() === ${JSON.stringify(nombre)})`);
  await esperar(`${panelJs}.querySelector('[role=tab][aria-selected=true]').textContent.trim() === ${JSON.stringify(nombre)}`);
  await dormir(200);
};
const boton = (texto) => `[...${panelJs}.querySelectorAll('button, a')].find(b => b.textContent.trim().includes(${JSON.stringify(texto)}))`;
const textoPanel = () => ev(`${panelJs}.innerText`);
async function foto(nombre) {
  const r = await ev(`(() => { const e = ${panelJs}; e.scrollIntoView({ block: 'start' }); const b = e.getBoundingClientRect(); return { x: Math.max(0, b.left + scrollX), y: b.top + scrollY, w: b.width, h: b.height }; })()`);
  const s = await enviar("Page.captureScreenshot", { format: "png", captureBeyondViewport: true, clip: { x: r.x, y: r.y, width: Math.ceil(r.w), height: Math.ceil(r.h), scale: 1 } });
  writeFileSync(`${CAPTURAS}\\${nombre}`, Buffer.from(s.data, "base64"));
  console.log("CAPTURA", nombre, `${Math.round(r.w)}x${Math.round(r.h)}`);
}
const urlEditor = (c) => `${ORIGEN}/proyectos/1/videos/1/editor?candidato=${c}`;
async function abrirPanel(c) {
  await enviar("Page.navigate", { url: urlEditor(c) });
  await esperar(`!!document.querySelector('#titulo-editor')`, 90000);
  await esperar(`[...document.querySelectorAll('button')].some(b => b.textContent.includes('Preparar títulos y textos'))`, 90000);
  await dormir(800);
  await clic(`[...document.querySelectorAll('button')].find(b => b.textContent.includes('Preparar títulos y textos'))`);
  await esperar(`!!${panelJs} && !${panelJs}.innerText.includes('Cargando')`, 30000);
  await dormir(300);
}
/** Mide desbordamiento, solapes, tamaño de texto y acciones visibles de la pestaña actual. */
const medir = () => ev(`(() => {
  const panel = ${panelJs}; const W = innerWidth;
  const vis = [...panel.querySelectorAll('button, input, textarea, a, [role=tab]')].filter(e => { const b = e.getBoundingClientRect(); return b.width > 0 && b.height > 0; });
  const cajas = vis.map(e => ({ e, b: e.getBoundingClientRect() }));
  const solapes = [];
  for (let i = 0; i < cajas.length; i++) for (let j = i + 1; j < cajas.length; j++) {
    const a = cajas[i].b, c = cajas[j].b;
    const w = Math.min(a.right, c.right) - Math.max(a.left, c.left), h = Math.min(a.bottom, c.bottom) - Math.max(a.top, c.top);
    if (w > 1 && h > 1) solapes.push([cajas[i].e.textContent.trim().slice(0, 25) || cajas[i].e.tagName, cajas[j].e.textContent.trim().slice(0, 25) || cajas[j].e.tagName]);
  }
  const fuera = cajas.filter(x => x.b.right > W + 1 || x.b.left < -1).map(x => x.e.textContent.trim().slice(0, 25) || x.e.tagName);
  const pequenos = [...panel.querySelectorAll('*')].filter(e => e.childNodes.length && [...e.childNodes].some(n => n.nodeType === 3 && n.textContent.trim()) && parseFloat(getComputedStyle(e).fontSize) < 12).length;
  // Campos con la fuente del tema y fondo oscuro: un input sin estilo sale blanco y con fuente de 13 px del navegador.
  const camposMal = [...panel.querySelectorAll('input, textarea')].filter(e => { const c = getComputedStyle(e); const fondo = c.backgroundColor.match(/\\d+/g).map(Number); return parseFloat(c.fontSize) < 14 || fondo.slice(0, 3).reduce((a, b) => a + b, 0) > 300; }).map(e => e.value.slice(0, 20));
  const guardar = [...panel.querySelectorAll('button')].find(b => b.textContent.includes('Guardar como nueva versión'));
  let accionesOk = null;
  if (guardar) { guardar.scrollIntoView({ block: 'center' }); const b = guardar.getBoundingClientRect(); accionesOk = b.top >= 0 && b.bottom <= innerHeight && b.left >= 0 && b.right <= W; }
  const tabs = [...panel.querySelectorAll('[role=tab]')].map(t => t.getBoundingClientRect());
  return { ancho: W, scrollWidth: document.documentElement.scrollWidth, desborda: document.documentElement.scrollWidth > W, solapes, fuera, textosPequenos: pequenos, camposSinEstilo: camposMal, accionesVisibles: accionesOk, pestanasFilas: new Set(tabs.map(t => Math.round(t.top))).size, pestanasDentro: tabs.every(t => t.right <= W + 1 && t.left >= -1) };
})()`);

// ============ 1. Panel en 1920x1080, candidato 33 ============
await enviar("Runtime.enable"); await enviar("Network.enable"); await enviar("Log.enable"); await enviar("Page.enable");
await enviar("Browser.setDownloadBehavior", { behavior: "allow", downloadPath: DESCARGAS });
await vp(1920, 1080);
const C = 33;
const antes = await api(`candidatos/${C}/contenido`);
await abrirPanel(C);
const pestanas = await ev(`[...${panelJs}.querySelectorAll('[role=tab]')].map(t => t.textContent.trim())`);
prueba("Pestañas presentes", JSON.stringify(pestanas) === JSON.stringify(["General", "TikTok", "YouTube Shorts", "Instagram Reels", "Subtítulos", "Resumen", "Versiones"]), { pestanas });

// --- General ---
const v0 = await valores();
const t0 = await textoPanel();
prueba("General: muestra título y descripción guardados", v0[0] === antes.vigente.titulo && v0[1] === antes.vigente.descripcion, { titulo: v0[0] });
prueba("General: contadores de caracteres", /\d+ \/ 120/.test(t0) && /\d+ \/ 2000/.test(t0) && /\d+ \/ 500/.test(t0));
prueba("General: indicador 'Todo guardado' al abrir", t0.includes("Todo guardado"));
prueba("General: Guardar deshabilitado sin cambios", await ev(`${boton("Guardar como nueva versión")}.disabled`));
await foto("01-panel-general.png");
await clic(campo(0)); await tecla("End", "End"); await teclear(" - editado");
const t1 = await textoPanel();
prueba("General: indicador 'Cambios sin guardar' al editar", t1.includes("Cambios sin guardar"));
prueba("General: contador sube con el texto", t1.includes(`${(antes.vigente.titulo + " - editado").length} / 120`));
await foto("01b-general-con-cambios.png");
await clic(boton("Descartar cambios"));
const v1 = await valores();
prueba("General: descartar restaura el valor guardado", v1[0] === antes.vigente.titulo && (await textoPanel()).includes("Todo guardado"));
await escribir(campo(0), "Titulo editado desde la interfaz");
await clic(boton("Guardar como nueva versión"));
await esperar(`${panelJs}.innerText.includes('Versión guardada')`);
const d1 = await api(`candidatos/${C}/contenido`);
prueba("General: guardar crea una versión manual nueva", d1.vigente.numero === antes.vigente.numero + 1 && d1.vigente.origen === "manual" && d1.vigente.titulo === "Titulo editado desde la interfaz", { numero: d1.vigente.numero });
prueba("General: tras guardar vuelve a 'Todo guardado'", (await textoPanel()).includes("Todo guardado"));

// --- TikTok ---
await pestana("TikTok");
const tk0 = await valores();
prueba("TikTok: texto y hashtags propios", tk0.length === 2 && tk0[0].length > 0 && tk0[1].includes("#"), { texto: tk0[0], hashtags: tk0[1] });
await foto("02-tiktok.png");
await escribir(campo(0), "Texto de TikTok escrito a mano");
await escribir(campo(1), "#warzone #clip");
prueba("TikTok: contador de hashtags", (await textoPanel()).includes("2 / 5"));
await clic(boton("Guardar como nueva versión"));
await esperar(`${panelJs}.innerText.includes('Versión guardada')`);
const d2 = await api(`candidatos/${C}/contenido`);
const tkApi = d2.plataformas.textos.tiktok;
prueba("TikTok: edición persistida en el backend", tkApi.texto === "Texto de TikTok escrito a mano" && tkApi.hashtags.join(" ") === "#warzone #clip", tkApi);
prueba("TikTok: conserva el título general anterior", d2.vigente.titulo === "Titulo editado desde la interfaz");

// --- YouTube Shorts ---
await pestana("YouTube Shorts");
const ys0 = await valores();
prueba("Shorts: título, descripción y hashtags", ys0.length === 3 && ys0[0].length > 0 && ys0[1].length > 0, { titulo: ys0[0] });
await foto("03-youtube-shorts.png");
await escribir(campo(0), "Titulo Shorts manual");
await escribir(campo(1), "Descripcion Shorts escrita a mano.");
await clic(boton("Guardar como nueva versión"));
await esperar(`${panelJs}.innerText.includes('Versión guardada')`);
const d3 = await api(`candidatos/${C}/contenido`);
const ysApi = d3.plataformas.textos.youtube_shorts;
prueba("Shorts: edición persistida", ysApi.titulo === "Titulo Shorts manual" && ysApi.texto === "Descripcion Shorts escrita a mano.", ysApi);
prueba("Shorts: no pierde la edición de TikTok", d3.plataformas.textos.tiktok.texto === "Texto de TikTok escrito a mano");

// --- Instagram Reels ---
await pestana("Instagram Reels");
const ir0 = await valores();
prueba("Reels: texto propio distinto al de TikTok", ir0.length === 2 && ir0[0].length > 0 && ir0[0] !== "Texto de TikTok escrito a mano", { texto: ir0[0] });
await foto("04-instagram-reels.png");
await escribir(campo(0), "Descripcion natural para Reels.");
await clic(boton("Guardar como nueva versión"));
await esperar(`${panelJs}.innerText.includes('Versión guardada')`);
const d4 = await api(`candidatos/${C}/contenido`);
prueba("Reels: edición persistida", d4.plataformas.textos.instagram_reels.texto === "Descripcion natural para Reels.");

// --- Persistencia tras recargar la página ---
await abrirPanel(C);
const persist = {};
await pestana("TikTok"); persist.tiktok = await valores();
await pestana("YouTube Shorts"); persist.shorts = await valores();
await pestana("Instagram Reels"); persist.reels = await valores();
prueba("Persistencia tras recargar: TikTok", persist.tiktok[0] === "Texto de TikTok escrito a mano" && persist.tiktok[1] === "#warzone #clip", persist.tiktok);
prueba("Persistencia tras recargar: Shorts", persist.shorts[0] === "Titulo Shorts manual" && persist.shorts[1] === "Descripcion Shorts escrita a mano.", persist.shorts);
prueba("Persistencia tras recargar: Reels", persist.reels[0] === "Descripcion natural para Reels.", persist.reels);

// --- Subtítulos (sin voz en este clip) ---
await pestana("Subtítulos");
const ts = await textoPanel();
prueba("Subtítulos: estado 'No disponibles' con motivo", ts.includes("No disponibles") && ts.includes("no tiene palabras en el intervalo"), { motivo: ts.split("\n").find((l) => l.includes("transcripción")) });
prueba("Subtítulos: sin enlace de descarga cuando no hay SRT", !ts.includes("Descargar SRT"));
await foto("05-subtitulos.png");

// --- Resumen ---
await pestana("Resumen");
const tr = await textoPanel();
const prep = await api(`candidatos/${C}/preparacion`);
prueba("Resumen: intervalo, duración y título", tr.includes("00:28") && tr.includes("29,0 s") && tr.includes("Titulo editado desde la interfaz"));
prueba("Resumen: estado de recursos coincide con el backend", prep.recursos.every((r) => tr.includes(r.etiqueta)) && tr.includes("Listo para el paquete"), { faltantes: prep.faltantes });
prueba("Resumen: estado de exportaciones", tr.includes("Exportación original") && tr.includes("Exportado"), { original: prep.exportaciones.original.estado, vertical: prep.exportaciones.vertical_9_16.estado });
await foto("06-resumen.png");

// --- Versiones ---
await pestana("Versiones");
const verAntes = (await api(`candidatos/${C}/contenido`)).versiones;
await foto("07-versiones.png");
const numPrimera = verAntes[verAntes.length - 1].numero;
const nBotones = await ev(`[...${panelJs}.querySelectorAll('button')].filter(b => b.textContent.includes('Restaurar esta versión')).length`);
prueba("Versiones: lista el historial completo", (await ev(`${panelJs}.querySelectorAll('.lista-versiones li').length`)) === verAntes.length, { versiones: verAntes.length });
prueba("Versiones: la vigente no ofrece restaurar", nBotones === verAntes.length - 1, { botones: nBotones });
// Se restaura la versión 1 pulsando su botón (último de la lista).
await clic(`[...${panelJs}.querySelectorAll('button')].filter(b => b.textContent.includes('Restaurar esta versión')).pop()`);
await esperar(`${panelJs}.innerText.includes('Se creó una versión nueva')`);
await dormir(300);
const verDespues = (await api(`candidatos/${C}/contenido`)).versiones;
const idsAntes = new Set(verAntes.map((v) => v.id));
prueba("Restaurar crea una versión nueva", verDespues.length === verAntes.length + 1 && verDespues[0].restaurada_de === numPrimera && verDespues[0].numero === verAntes[0].numero + 1, { nueva: verDespues[0].numero, restaurada_de: verDespues[0].restaurada_de });
prueba("Restaurar conserva el historial anterior sin cambios", verAntes.every((v) => { const d = verDespues.find((x) => x.id === v.id); return d && d.titulo === v.titulo && d.creado === v.creado; }));
prueba("Restaurar: la interfaz muestra la versión nueva como vigente", (await textoPanel()).includes(`Versión ${verDespues[0].numero}`) && verDespues[0].titulo === verAntes[verAntes.length - 1].titulo);
await foto("07b-versiones-tras-restaurar.png");

// ============ 2. Responsive ============
async function recorrer(ancho, alto, foto08) {
  await vp(ancho, alto);
  await abrirPanel(C);
  for (const nombre of ["General", "TikTok", "YouTube Shorts", "Instagram Reels", "Subtítulos", "Resumen", "Versiones"]) {
    await pestana(nombre);
    const m = await medir();
    res.responsive.push({ viewport: `${ancho}x${alto}`, pestana: nombre, ...m });
    prueba(`Responsive ${ancho}x${alto} · ${nombre}`, !m.desborda && m.solapes.length === 0 && m.fuera.length === 0 && m.pestanasDentro && m.textosPequenos === 0 && m.camposSinEstilo.length === 0 && (m.accionesVisibles ?? true), m);
    if (foto08 && nombre === "General") await foto(foto08);
  }
}
await recorrer(1920, 1080, null);
await recorrer(1366, 768, "08-panel-1366x768.png");
await vp(1920, 1080);

// ============ 3. Subtítulos disponibles (transcripción sintética en la copia) y regeneración con transcripción ============
const C2 = 34;
await abrirPanel(C2);
await pestana("Subtítulos");
const ts2 = await textoPanel();
prueba("Subtítulos disponibles: estado y bloques", ts2.includes("Disponibles") && /\d+ bloques? de subtítulo/.test(ts2) && ts2.includes("Descargar SRT"), { texto: ts2.split("\n").slice(0, 6) });
await foto("05b-subtitulos-disponibles.png");
// Se detecta por fecha de modificación: si el nombre ya existía, Chrome lo reemplaza o le añade un sufijo.
const inicioDescarga = Date.now() - 1000;
await clic(boton("Descargar SRT"));
let nuevos = [];
for (let i = 0; i < 20 && nuevos.length === 0; i++) {
  await dormir(500);
  nuevos = readdirSync(DESCARGAS).filter((f) => f.endsWith(".srt") && statSync(`${DESCARGAS}\\${f}`).mtimeMs >= inicioDescarga);
}
const srt = nuevos.length ? readFileSync(`${DESCARGAS}\\${nuevos[0]}`, "utf-8") : "";
// El clip 34 empieza en 122,0 s y la primera palabra está en 123,0 s: el primer bloque debe empezar en 00:00:01,000.
prueba("Subtítulos: la descarga SRT guarda un archivo con tiempos relativos al inicio vigente", nuevos.length === 1 && srt.startsWith("1\n00:00:01,000 --> ") && srt.includes("equipo"), { archivo: nuevos[0], inicio: srt.slice(0, 80) });
await pestana("General");
await clic(boton("Regenerar contenido"));
await esperar(`${panelJs}.innerText.includes('Se generó una versión nueva')`);
const g2 = await api(`candidatos/${C2}/contenido`);
prueba("Regenerar con transcripción fiable: el título sale del audio", g2.vigente.fuente === "transcripcion" && g2.vigente.titulo.includes("equipo"), { titulo: g2.vigente.titulo, fuente: g2.vigente.fuente });
await pestana("Instagram Reels");
prueba("Reels con transcripción: cita la frase con otra redacción", (await valores())[0].includes("Se oye"), { texto: (await valores())[0] });
await foto("04b-reels-con-transcripcion.png");

// ============ 4. ZIP desde la interfaz ============
await enviar("Page.navigate", { url: `${ORIGEN}/proyectos/1/videos/1/exportacion` });
await esperar(`!!document.querySelector('#titulo-paquete')`, 90000);
await dormir(2500);
const idViejo = await ev(`(() => { const a = [...document.querySelectorAll('a')].find(a => a.textContent.includes('Descargar último ZIP')); return a ? a.getAttribute('href') : null; })()`);
await clic(`[...document.querySelectorAll('button')].find(b => b.textContent.includes('Crear paquete ZIP'))`);
await esperar(`(() => { const a = [...document.querySelectorAll('a')].find(a => a.textContent.includes('Descargar último ZIP')); return !!a && a.getAttribute('href') !== ${JSON.stringify(idViejo)}; })()`, 180000);
const textoPaquete = await ev(`document.querySelector('#titulo-paquete').closest('section').innerText`);
prueba("Paquete: la vista previa informa archivos de plataforma, subtítulos y total", /Textos de publicación/.test(textoPaquete) && /Archivos en el ZIP/.test(textoPaquete), { extracto: textoPaquete.split("\n").filter((l) => /ZIP|Subt|Clips/.test(l)).slice(0, 6) });
await enviar("Page.captureScreenshot", { format: "png" }).then((s) => writeFileSync(`${CAPTURAS}\\09-exportacion-paquete.png`, Buffer.from(s.data, "base64")));
// Por fecha de modificación: dos paquetes del mismo minuto tienen el mismo nombre y Chrome reemplaza el archivo.
const inicioZip = Date.now() - 1000;
const zipNuevo = () => readdirSync(DESCARGAS).filter((x) => x.endsWith(".zip") && statSync(`${DESCARGAS}\\${x}`).mtimeMs >= inicioZip && !existsSync(`${DESCARGAS}\\${x}.crdownload`));
await clic(`[...document.querySelectorAll('a')].find(a => a.textContent.includes('Descargar último ZIP'))`);
for (let i = 0; i < 90 && zipNuevo().length === 0; i++) await dormir(1000);
await dormir(1500);
const zips = zipNuevo();
prueba("Paquete: el ZIP se descarga desde la interfaz", zips.length === 1, { zips });
res.zip_descargado = zips[0] ?? null;

res.mediciones.consola_errores = res.consola.filter((c) => ["error", "log.error", "assert"].includes(c.tipo));
writeFileSync(`${RAIZ}\\resultados_visuales.json`, JSON.stringify(res, null, 2));
const falla = res.pruebas.filter((p) => !p.ok);
console.log(`\nPRUEBAS: ${res.pruebas.length - falla.length}/${res.pruebas.length} OK. Errores de consola: ${res.mediciones.consola_errores.length}. Excepciones: ${res.excepciones.length}. HTTP>=400: ${res.red_http.length}`);
for (const f of falla) console.log("FALLA:", f.nombre);
chrome.kill();
ws.close();
process.exit(0);
