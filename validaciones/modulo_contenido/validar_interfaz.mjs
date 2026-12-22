// Prueba del módulo Contenido en la base principal, SOLO LECTURA: no pulsa Generar ni Guardar.
// Datos reales: proyecto 7, video 13 (Campeando en Warzone). Chrome headless por DevTools. Sin capturas.
// Uso: node validar_interfaz.mjs   ->   resultados_interfaz.json
import { spawn } from "node:child_process";
import { writeFileSync } from "node:fs";

const RAIZ = "C:\\Jose\\ClipperAI\\validaciones\\modulo_contenido";
const O = "http://127.0.0.1:3000";
const PUERTO = 9331;
const P = 7;
const V = 13;
const res = { pruebas: [], excepciones: [], red_http: [] };
const prueba = (nombre, ok, detalle = {}) => {
  res.pruebas.push({ nombre, ok: !!ok, ...detalle });
  console.log(ok ? "OK   " : "FALLA", nombre, JSON.stringify(detalle).slice(0, 260));
};
const dormir = (ms) => new Promise((r) => setTimeout(r, ms));
const api = async (ruta) => (await fetch(`${O}/api/backend/${ruta}`, { headers: { Origin: O } })).json();

const chrome = spawn("C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe", [
  "--headless=new", `--remote-debugging-port=${PUERTO}`, `--user-data-dir=${process.env.KIROCREW_SCRATCH}\\perfil_contenido`, "--no-first-run", "about:blank",
], { stdio: "ignore" });
let pagina;
for (let i = 0; i < 60 && !pagina; i++) {
  try { pagina = (await (await fetch(`http://127.0.0.1:${PUERTO}/json/list`)).json()).find((t) => t.type === "page"); } catch { await dormir(500); }
}
const ws = new WebSocket(pagina.webSocketDebuggerUrl);
await new Promise((ok) => { ws.onopen = ok; });
let n = 0;
const pend = new Map();
const posts = [];
ws.onmessage = (m) => {
  const msg = JSON.parse(m.data);
  if (msg.id !== undefined) { const p = pend.get(msg.id); pend.delete(msg.id); p(msg.result); return; }
  if (msg.method === "Runtime.exceptionThrown") res.excepciones.push(msg.params.exceptionDetails.exception?.description ?? msg.params.exceptionDetails.text);
  else if (msg.method === "Network.responseReceived" && msg.params.response.status >= 400 && !msg.params.response.url.endsWith("/favicon.ico")) res.red_http.push(`${msg.params.response.status} ${msg.params.response.url}`);
  else if (msg.method === "Network.requestWillBeSent" && msg.params.request.method === "POST") posts.push(msg.params.request.url);
};
const enviar = (method, params = {}) => new Promise((ok) => { const id = ++n; pend.set(id, ok); ws.send(JSON.stringify({ id, method, params })); });
const ev = async (e) => (await enviar("Runtime.evaluate", { expression: e, returnByValue: true, awaitPromise: true })).result.value;
const esperar = async (e, lim = 30000) => { const t = Date.now(); while (Date.now() - t < lim) { if (await ev(e).catch(() => false)) return; await dormir(200); } throw new Error(`Tiempo agotado: ${e}`); };
const raton = (tipo, x, y) => enviar("Input.dispatchMouseEvent", { type: tipo, x, y, button: tipo === "mouseMoved" ? "none" : "left", buttons: tipo === "mouseReleased" ? 0 : 1, clickCount: 1 });
async function clic(expr) {
  const r = await ev(`(() => { const e = (${expr}); if (!e) return null; e.scrollIntoView({ block: 'center' }); const b = e.getBoundingClientRect(); return { x: b.left + b.width / 2, y: b.top + b.height / 2 }; })()`);
  if (r === null) throw new Error(`No existe: ${expr}`);
  await raton("mouseMoved", r.x, r.y); await raton("mousePressed", r.x, r.y); await raton("mouseReleased", r.x, r.y);
  await dormir(300);
}
const abrir = async (url, listo) => { await enviar("Page.navigate", { url: `${O}${url}` }); await esperar(listo); await dormir(1500); };
const tam = (w, h, mobile = false) => enviar("Emulation.setDeviceMetricsOverride", { width: w, height: h, deviceScaleFactor: 1, mobile });

await enviar("Runtime.enable"); await enviar("Network.enable"); await enviar("Page.enable");
await tam(1366, 768);

try {
  const bib = await api(`proyectos/${P}/biblioteca?revision=aceptado&video_id=${V}&orden=id&direccion=asc&pagina=1&tamano=100`);
  const ids = bib.clips.map((c) => c.id);
  const listosApi = bib.clips.filter((c) => c.contenido.estado === "completado").length;

  // 1. Menú lateral
  await abrir(`/analisis?proyecto=${P}&video=${V}`, `!!document.querySelector('.pipeline')`);
  const menu = await ev(`[...document.querySelectorAll('.barra-lateral a.opcion')].map(a => [a.textContent.trim(), a.getAttribute('href')])`);
  prueba("Menú: 'Contenido' visible en la sección Producción", menu.some(([t]) => t === "Contenido"), { menu });
  // Fuera de una ruta de proyecto el enlace no lleva parámetros: la pantalla abre el último video visto (como Análisis y Exportación).
  await clic(`[...document.querySelectorAll('.barra-lateral a.opcion')].find(a => a.textContent.trim() === 'Contenido')`);
  await esperar(`location.pathname === '/contenido' && location.search.includes('video=') && !!document.querySelector('.contenido-clip')`);
  prueba("Menú: el clic en 'Contenido' abre el video que se estaba viendo", (await ev("location.search")).startsWith(`?proyecto=${P}&video=${V}`), { url: await ev("location.search") });
  await abrir(`/analisis?proyecto=${P}&video=${V}`, `!!document.querySelector('.pipeline')`);

  // 2. Paso 6 de la barra: enlace
  const chip = await ev(`[...document.querySelectorAll('.flujo-chip a')].map(a => [a.textContent.trim(), a.getAttribute('href')])`);
  prueba("Barra de pasos: '6. Contenido' es un enlace al módulo", chip.some(([t, h]) => t.startsWith("6. Contenido") && h === `/contenido?proyecto=${P}&video=${V}`), { chip });
  await clic(`[...document.querySelectorAll('.flujo-chip a')].find(a => a.textContent.trim().startsWith('6. Contenido'))`);
  await esperar(`location.pathname === '/contenido' && !!document.querySelector('.contenido-clip')`);
  await dormir(2500);
  prueba("Barra de pasos: el clic abre el módulo Contenido", (await ev("location.search")).startsWith(`?proyecto=${P}&video=${V}`));

  // 3. Lista y selección automática
  const lista = await ev(`[...document.querySelectorAll('.contenido-clip')].map(b => ({ id: Number(b.querySelector('strong').textContent.slice(1)), actual: b.getAttribute('aria-current') === 'true', estado: b.querySelector('.insignia').textContent }))`);
  prueba("Lista: un elemento por clip aceptado", JSON.stringify(lista.map((x) => x.id)) === JSON.stringify(ids), { pantalla: lista.map((x) => x.id), api: ids });
  const primeroPendiente = bib.clips.find((c) => c.contenido.estado !== "completado")?.id ?? ids[0];
  prueba("Lista: abre solo el primer clip sin preparar", lista.filter((x) => x.actual).length === 1 && lista.find((x) => x.actual).id === primeroPendiente, { elegido: lista.find((x) => x.actual)?.id, esperado: primeroPendiente });
  prueba("Lista: contador 'N de M listos' = backend", (await ev(`document.querySelector('.contenido-lista .insignia').textContent`)) === `${listosApi} de ${ids.length} listos`);

  // 4. El editor se ve en la primera pantalla
  await ev("window.scrollTo(0, 0)");
  const editor = await ev(`(() => { const s = document.querySelector('.contenido-editor .panel-publicacion'); const r = s.getBoundingClientRect(); const g = [...s.querySelectorAll('button')].find(b => /Generar contenido|Regenerar contenido/.test(b.textContent)); return { top: Math.round(r.top), alto: innerHeight, titulo: s.querySelector('h3').textContent, generar: g ? { texto: g.textContent, deshabilitado: g.disabled } : null }; })()`);
  prueba("Editor: el panel empieza dentro de la primera pantalla (1366x768)", editor.top < editor.alto * 0.6, editor);
  prueba("Editor: el botón 'Generar contenido' existe y está habilitado", editor.generar !== null && !editor.generar.deshabilitado, { generar: editor.generar });
  prueba("Editor: el título dice qué clip es", editor.titulo.includes(`#${primeroPendiente}`), { titulo: editor.titulo });

  // 5. Cambiar de clip
  const otro = ids.find((id) => id !== primeroPendiente);
  await clic(`[...document.querySelectorAll('.contenido-clip')].find(b => b.querySelector('strong').textContent === '#${otro}')`);
  await esperar(`document.querySelector('.contenido-editor h3')?.textContent.includes('#${otro}')`);
  prueba("Elegir otro clip cambia el editor y la URL", (await ev("location.search")).endsWith(`&clip=${otro}`));
  await enviar("Page.reload");
  await esperar(`document.querySelector('.contenido-editor h3')?.textContent.includes('#${otro}')`);
  prueba("Al actualizar el navegador vuelve al mismo clip", true);

  // 6. Exportación y proyecto apuntan al módulo
  await abrir(`/exportacion?proyecto=${P}&video=${V}`, `!!document.querySelector('.clip-exportable')`);
  const hrefs = await ev(`[...document.querySelectorAll('.clip-exportable a')].filter(a => a.textContent.trim() === 'Preparar contenido').map(a => a.getAttribute('href'))`);
  prueba("Exportación: 'Preparar contenido' lleva al clip en el módulo", hrefs.length === ids.length && hrefs.every((h, i) => h === `/contenido?proyecto=${P}&video=${V}&clip=${ids[i]}`), { hrefs });
  const prod = (await api(`proyectos/${P}/produccion?video_id=${V}`)).videos[0];
  await abrir(`/proyectos/${P}`, `document.querySelectorAll('.produccion-fila').length > 0`);
  const accion = await ev(`[...document.querySelectorAll('.produccion-fila[data-video="${V}"] .produccion-accion a')].map(a => a.getAttribute('href'))[0] ?? null`);
  if (prod.siguiente_accion.codigo === "preparar_contenido") {
    prueba("Proyecto: 'Siguiente paso: preparar contenido' abre el módulo", accion?.startsWith(`/contenido?proyecto=${P}&video=${V}`), { accion });
  } else {
    prueba("Proyecto: la siguiente acción no es preparar contenido (no aplica)", true, { codigo: prod.siguiente_accion.codigo });
  }

  // 7. Vacío y responsive
  await abrir(`/contenido?proyecto=1&video=10`, `!!document.querySelector('.vacio-modulo')`);
  prueba("Video sin clips aceptados: estado vacío con enlace a revisar", (await ev(`document.querySelector('.vacio-modulo').textContent`)).includes("No hay clips aceptados"));
  for (const [w, h, m] of [[1920, 1080, false], [1024, 768, false], [390, 844, true]]) {
    await tam(w, h, m);
    await abrir(`/contenido?proyecto=${P}&video=${V}`, `!!document.querySelector('.contenido-editor .panel-publicacion')`);
    const d = await ev(`({ scroll: document.documentElement.scrollWidth, fuera: [...document.querySelectorAll('.modulo *')].filter(e => { const b = e.getBoundingClientRect(); return b.width > 0 && b.right > ${w} + 1 && !e.closest('.tabla-contenedor'); }).map(e => e.className || e.tagName).slice(0, 5) })`);
    prueba(`${w}x${h}: sin desbordamiento horizontal`, d.scroll <= w + 1 && d.fuera.length === 0, d);
  }
} catch (e) {
  prueba("Ejecución de la prueba", false, { error: String(e.message ?? e) });
}

// `paquetes/previa` es un POST de solo lectura que la pantalla de Exportación ya hacía antes: calcula, no crea.
const escrituras = posts.filter((u) => !/\/paquetes\/previa$/.test(u));
prueba("Solo lectura: ningún POST que escriba (solo vistas previas del ZIP)", escrituras.length === 0, { escrituras, previas: posts.length - escrituras.length });
prueba("Sin excepciones en la consola", res.excepciones.length === 0, { excepciones: res.excepciones.slice(0, 3) });
prueba("Sin respuestas HTTP >= 400", res.red_http.length === 0, { red: res.red_http.slice(0, 5) });
writeFileSync(`${RAIZ}\\resultados_interfaz.json`, JSON.stringify(res, null, 2));
const fallas = res.pruebas.filter((p) => !p.ok).length;
console.log(`\n${res.pruebas.length - fallas} de ${res.pruebas.length} pruebas pasan`);
chrome.kill();
ws.close();
process.exit(fallas === 0 ? 0 : 1);
