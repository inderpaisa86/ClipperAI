// Prueba de interfaz del contexto visual (D-103): Chrome headless por DevTools, con ratón real. Sin Playwright.
// Datos: copia aislada de Warzone2 ya analizada ($KIROCREW_SCRATCH\ctx_warzone2), servida en 8000 (backend) y 3000 (next start).
// Sin capturas (las hace Jose a mano): solo comprobaciones del DOM y de la API. Resultado: resultados_interfaz.json.
import { spawn } from "node:child_process";
import { writeFileSync } from "node:fs";

const RAIZ = "C:\\Jose\\ClipperAI\\validaciones\\contexto_visual";
const ORIGEN = "http://127.0.0.1:3000";
const PUERTO = 9251;
const res = { pruebas: [], consola: [], excepciones: [], red_http: [] };
const prueba = (nombre, ok, detalle = {}) => {
  res.pruebas.push({ nombre, ok, ...detalle });
  console.log(ok ? "OK   " : "FALLA", nombre, JSON.stringify(detalle).slice(0, 240));
};
const dormir = (ms) => new Promise((r) => setTimeout(r, ms));
const api = async (ruta, metodo = "GET") =>
  (await fetch(`${ORIGEN}/api/backend/${ruta}`, { method: metodo, headers: { Origin: ORIGEN, "Content-Type": "application/json" } })).json();

const chrome = spawn("C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe", [
  "--headless=new", `--remote-debugging-port=${PUERTO}`, `--user-data-dir=${process.env.KIROCREW_SCRATCH}\\perfil_ctx`, "--no-first-run", "about:blank",
], { stdio: "ignore" });
let pagina;
for (let i = 0; i < 60 && !pagina; i++) {
  try { pagina = (await (await fetch(`http://127.0.0.1:${PUERTO}/json/list`)).json()).find((t) => t.type === "page"); } catch { await dormir(500); }
}
const ws = new WebSocket(pagina.webSocketDebuggerUrl);
await new Promise((ok, mal) => { ws.onopen = ok; ws.onerror = mal; });
let n = 0;
const pend = new Map();
ws.onmessage = (m) => {
  const msg = JSON.parse(m.data);
  if (msg.id !== undefined) { const p = pend.get(msg.id); pend.delete(msg.id); msg.error ? p.mal(new Error(msg.error.message)) : p.ok(msg.result); return; }
  const { method: me, params: pa } = msg;
  if (me === "Runtime.exceptionThrown") res.excepciones.push(pa.exceptionDetails.exception?.description ?? pa.exceptionDetails.text);
  else if (me === "Log.entryAdded" && pa.entry.level === "error") res.consola.push({ texto: pa.entry.text, url: pa.entry.url });
  else if (me === "Network.responseReceived" && pa.response.status >= 400) res.red_http.push({ url: pa.response.url, estado: pa.response.status });
};
const enviar = (method, params = {}) => new Promise((ok, mal) => { const id = ++n; pend.set(id, { ok, mal }); ws.send(JSON.stringify({ id, method, params })); });
const ev = async (e) => {
  const r = await enviar("Runtime.evaluate", { expression: e, returnByValue: true, awaitPromise: true });
  if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description ?? "error");
  return r.result.value;
};
const esperar = async (e, lim = 60000) => { const t = Date.now(); while (Date.now() - t < lim) { if (await ev(e).catch(() => false)) return; await dormir(150); } throw new Error(`Tiempo agotado: ${e}`); };
const raton = (tipo, x, y) => enviar("Input.dispatchMouseEvent", { type: tipo, x, y, button: tipo === "mouseMoved" ? "none" : "left", buttons: tipo === "mouseReleased" ? 0 : 1, clickCount: 1 });
async function clic(expr) {
  const r = await ev(`(() => { const e = (${expr}); if (!e) return null; e.scrollIntoView({ block: 'center' }); const b = e.getBoundingClientRect(); return { x: b.left + b.width / 2, y: b.top + b.height / 2, dis: !!e.disabled }; })()`);
  if (r === null) throw new Error(`No existe: ${expr}`);
  if (r.dis) throw new Error(`Deshabilitado: ${expr}`);
  await raton("mouseMoved", r.x, r.y); await raton("mousePressed", r.x, r.y); await raton("mouseReleased", r.x, r.y);
  await dormir(150);
}
const tarjeta = (id) => `[...document.querySelectorAll('.tarjeta-clip')].find(t => t.querySelector('h3').textContent.trim() === '#${id}')`;
const boton = (texto, raiz = "document") => `[...${raiz}.querySelectorAll('button, a')].find(b => b.textContent.trim() === ${JSON.stringify(texto)})`;

await enviar("Runtime.enable"); await enviar("Network.enable"); await enviar("Log.enable"); await enviar("Page.enable");
await enviar("Emulation.setDeviceMetricsOverride", { width: 1920, height: 1080, deviceScaleFactor: 1, mobile: false });

// 1. Biblioteca: indicador de contexto en las tarjetas, igual al backend.
const ref = await api("proyectos/1/biblioteca?tamano=100&orden=id&direccion=asc");
await enviar("Page.navigate", { url: `${ORIGEN}/biblioteca?proyecto=1` });
await esperar(`document.querySelectorAll('.tarjeta-clip').length > 0`);
await dormir(1500);
// El orden por defecto es por estado; se busca el #45 escribiendo en el buscador (pasa por la búsqueda real).
await clic(`document.querySelector('.biblioteca-controles input')`);
for (const c of "45") { await enviar("Input.dispatchKeyEvent", { type: "keyDown", key: c, text: c }); await enviar("Input.dispatchKeyEvent", { type: "keyUp", key: c }); }
await esperar(`!!${tarjeta(45)}`, 15000);
await dormir(600);
const ref45 = ref.clips.find((c) => c.id === 45).contexto;
const chip = await ev(`${tarjeta(45)}.querySelector('.tarjeta-clip-contexto')?.innerText ?? null`);
prueba("Biblioteca: la tarjeta #45 muestra el contexto, las advertencias y las sugerencias del backend",
  chip !== null && chip.includes("Gameplay") && chip.includes(`${Math.round(ref45.fraccion_gameplay * 100)} % gameplay`) && chip.includes(`⚠ ${ref45.advertencias.length}`) && chip.includes(`✂ ${ref45.sugerencias}`),
  { chip, backend: ref45 });
const titulo = await ev(`${tarjeta(45)}.querySelector('.tarjeta-clip-contexto').getAttribute('title')`);
prueba("Biblioteca: la advertencia se lee al pasar el cursor", titulo.includes("14 s de menú al inicio"), { titulo });

// 2. Detalle consolidado del #45.
await clic(`[...${tarjeta(45)}.querySelectorAll('button')].find(b => b.textContent.trim() === 'Ver detalle')`);
await esperar(`!!document.querySelector('#det-contexto') && !document.querySelector('.detalle-clip').innerText.includes('Cargando el detalle')`);
const det = await ev(`document.querySelector('#det-contexto').closest('section').innerText`);
const tramos = await ev(`[...document.querySelector('#det-contexto').closest('section').querySelectorAll('.banda-tramo')].map(t => t.className)`);
prueba("Detalle: sección de contexto con predominante, advertencia y sugerencia", det.includes("Predomina Gameplay") && det.includes("14 s de menú al inicio") && det.includes("Quitar menú del inicio"), { extracto: det.slice(0, 300) });
prueba("Detalle: banda con tramos de menú y gameplay", tramos.some((c) => c.includes("contexto-menu")) && tramos.some((c) => c.includes("contexto-gameplay")), { tramos });
prueba("Detalle: las sugerencias no se aplican solas y enlazan al editor", det.includes("no se aplican solas") && (await ev(`!!${boton("Ábralas en el editor", "document.querySelector('.detalle-clip')")}`)));
prueba("Detalle: botón para volver a analizar el contexto", det.includes("Volver a analizar el contexto"));
const ajusteAntes = await api("candidatos/45/ajuste");

// 3. Editor: banda sobre la línea de tiempo y sugerencia de contexto aplicable al borrador.
await clic(boton("Ábralas en el editor", "document.querySelector('.detalle-clip')"));
await esperar(`location.pathname.endsWith('/editor') && document.querySelectorAll('[role=slider]').length === 2 && !!document.querySelector('.banda-contexto')`, 60000);
await dormir(1000);
const banda = await ev(`({ tramos: document.querySelectorAll('.banda-contexto .banda-tramo').length, menu: !!document.querySelector('.banda-contexto .contexto-menu'), gameplay: !!document.querySelector('.banda-contexto .contexto-gameplay'), leyenda: document.querySelector('.banda-leyenda')?.innerText ?? '' })`);
prueba("Editor: banda de contexto sobre la línea de tiempo con leyenda", banda.tramos >= 2 && banda.menu && banda.gameplay && banda.leyenda.includes("Menú"), banda);
const sug = await ev(`[...document.querySelectorAll('.editor-sugerencia')].map(s => s.innerText)`);
prueba("Editor: la sugerencia de contexto aparece primero con su confianza", sug.length > 0 && sug[0].includes("Contexto visual · confianza media") && sug[0].includes("Quitar menú del inicio"), { primera: sug[0]?.slice(0, 200) });
const inicioAntes = await ev(`Number(document.querySelector('.editor-asa-inicio').getAttribute('aria-valuenow'))`);
await clic(`[...document.querySelectorAll('.editor-sugerencia')][0].querySelector('button')`);
await dormir(400);
const inicioDespues = await ev(`Number(document.querySelector('.editor-asa-inicio').getAttribute('aria-valuenow'))`);
prueba("Editor: aplicar la sugerencia mueve el inicio del borrador a 19:45", inicioAntes === 1176000 && inicioDespues === 1185000, { inicioAntes, inicioDespues });
const ajusteTras = await api("candidatos/45/ajuste");
prueba("Editor: aplicar no guarda nada en el backend (los límites siguen protegidos)", JSON.stringify(ajusteTras) === JSON.stringify(ajusteAntes) && ajusteTras.historial.length === 0);
// Ignorar: recargar sin guardar deja los límites como estaban.
await enviar("Page.reload");
await esperar(`document.querySelectorAll('[role=slider]').length === 2`, 60000);
await dormir(800);
prueba("Editor: al ignorarla (recargar sin guardar) el inicio vuelve al original", (await ev(`Number(document.querySelector('.editor-asa-inicio').getAttribute('aria-valuenow'))`)) === 1176000);

// 4. Lanzar un análisis desde la interfaz no bloquea: el estado avanza y la pantalla responde. Después se cancela.
await clic(boton("Volver a analizar el contexto"));
await esperar(`document.querySelector('.estado-contexto').innerText.includes('Contexto visual:')`, 20000);
const estadoTexto = await ev(`document.querySelector('.estado-contexto').innerText`);
const responde = await ev(`(() => { const a = document.querySelector('.editor-asa-fin'); a.focus(); return document.activeElement === a; })()`);
prueba("Análisis desde el editor: muestra el avance y la pantalla sigue respondiendo", estadoTexto.includes("Puede seguir trabajando") && responde, { estadoTexto });
const vid = await api("videos/1/contexto-visual");
const activo = vid.ultimo;
if (activo.trabajo_id) await api(`jobs/${activo.trabajo_id}/cancelacion`, "POST");
let final = null;
for (let i = 0; i < 60; i++) { final = (await api("videos/1/contexto-visual")).ultimo; if (["cancelado", "completado", "fallido"].includes(final.estado)) break; await dormir(1000); }
prueba("Análisis cancelado: el resultado anterior sigue disponible", final.estado === "cancelado" && (await api("videos/1/contexto-visual")).disponible === true, { estado: final.estado });

writeFileSync(`${RAIZ}\\resultados_interfaz.json`, JSON.stringify(res, null, 2));
const fallas = res.pruebas.filter((p) => !p.ok);
console.log(`\nPRUEBAS: ${res.pruebas.length - fallas.length}/${res.pruebas.length} OK. Excepciones: ${res.excepciones.length}. HTTP>=400: ${res.red_http.length}`);
for (const f of fallas) console.log("FALLA:", f.nombre);
chrome.kill();
ws.close();
process.exit(0);
