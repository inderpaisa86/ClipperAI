// Verificación funcional y capturas de las mejoras de UX del editor (Chrome headless por CDP; Playwright no está disponible).
// Trabaja sobre la copia aislada de Warzone2 (datos\clipperai.db de la carpeta revision_visual_editor). No toca la base principal.
import { spawn } from "node:child_process";
import { mkdirSync, writeFileSync } from "node:fs";

const RAIZ = "C:\\Jose\\ClipperAI\\validaciones\\revision_visual_editor";
const SALIDA = `${RAIZ}\\mejoras`;
const URL = "http://127.0.0.1:3000/proyectos/1/videos/1/editor?candidato=4";
const API = "http://127.0.0.1:3000/api/backend/candidatos/4/ajuste";
const PUERTO = 9224;
mkdirSync(SALIDA, { recursive: true });

const res = { pruebas: [], consola: [], excepciones: [], red_fallos: [], red_http: [], mediciones: {} };
const prueba = (nombre, ok, detalle = {}) => {
  res.pruebas.push({ nombre, ok, ...detalle });
  console.log(ok ? "OK   " : "FALLA", nombre, JSON.stringify(detalle));
};
const dormir = (ms) => new Promise((r) => setTimeout(r, ms));
const ajusteApi = async () => (await fetch(API, { headers: { Origin: "http://127.0.0.1:3000" } })).json();

const chrome = spawn("C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe", [
  "--headless=new", `--remote-debugging-port=${PUERTO}`, `--user-data-dir=${RAIZ}\\perfil_navegador_mejoras`,
  "--no-first-run", "--autoplay-policy=no-user-gesture-required", "about:blank",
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
};
const enviar = (method, params = {}) => new Promise((ok, mal) => { const id = ++n; pend.set(id, { ok, mal }); ws.send(JSON.stringify({ id, method, params })); });
const ev = async (e) => {
  const r = await enviar("Runtime.evaluate", { expression: e, returnByValue: true, awaitPromise: true });
  if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description ?? "error");
  return r.result.value;
};
const esperar = async (e, lim = 60000) => { const t = Date.now(); while (Date.now() - t < lim) { if (await ev(e).catch(() => false)) return; await dormir(250); } throw new Error(`Tiempo agotado: ${e}`); };
async function foto(nombre, completa) {
  let clip;
  if (completa) { const m = await enviar("Page.getLayoutMetrics"); clip = { x: 0, y: 0, width: Math.ceil(m.cssContentSize.width), height: Math.ceil(m.cssContentSize.height), scale: 1 }; }
  const r = await enviar("Page.captureScreenshot", { format: "png", captureBeyondViewport: completa, ...(clip ? { clip } : {}) });
  writeFileSync(`${SALIDA}\\${nombre}`, Buffer.from(r.data, "base64"));
  console.log("CAPTURA", nombre);
}
const vp = (w, h) => enviar("Emulation.setDeviceMetricsOverride", { width: w, height: h, deviceScaleFactor: 1, mobile: false });
const raton = (tipo, x, y) => enviar("Input.dispatchMouseEvent", { type: tipo, x, y, button: tipo === "mouseMoved" ? "none" : "left", buttons: tipo === "mouseReleased" ? 0 : 1, clickCount: 1 });
const asas = () => ev(`[...document.querySelectorAll('[role=slider]')].map(e => { const r = e.getBoundingClientRect(); return { ms: Number(e.getAttribute('aria-valuenow')), cx: r.left + r.width / 2, cy: r.top + r.height / 2, w: r.width, h: r.height }; })`);
const video = () => ev(`(() => { const v = document.querySelector('video'); return { t: Math.round(v.currentTime * 1000), pausado: v.paused }; })()`);
const clicBoton = (texto) => ev(`(() => { const b = [...document.querySelectorAll('button')].find(b => b.textContent.trim().includes(${JSON.stringify(texto)})); if (!b) return 'no existe'; if (b.disabled) return 'deshabilitado'; b.click(); return 'ok'; })()`);
const textoPanel = () => ev(`document.querySelector('.editor-panel').innerText`);
const cargar = async () => {
  await enviar("Page.navigate", { url: URL });
  await esperar(`!!document.querySelector('#titulo-editor') && document.querySelectorAll('[role=slider]').length === 2 && document.querySelector('video').readyState >= 1`, 90000);
  await dormir(2500);
};
async function arrastrar(indice, desdeDx, movDx) {
  await ev(`document.querySelectorAll('[role=slider]')[${indice}].scrollIntoView({block:'center'})`);
  await dormir(200);
  const antes = (await asas())[indice];
  const x = antes.cx + desdeDx, y = antes.cy;
  const golpe = await ev(`(() => { const e = document.elementFromPoint(${x}, ${y}); return e ? e.getAttribute('aria-label') : null; })()`);
  await raton("mouseMoved", x, y);
  await raton("mousePressed", x, y);
  await dormir(150);
  const trasPulsar = (await asas())[indice].ms;
  const pasos = 8;
  for (let i = 1; i <= pasos; i++) { await raton("mouseMoved", x + (movDx * i) / pasos, y); await dormir(30); }
  await raton("mouseReleased", x + movDx, y);
  await dormir(300);
  const despues = (await asas())[indice];
  return { antes_ms: antes.ms, tras_pulsar_ms: trasPulsar, despues_ms: despues.ms, golpe, ancho_visible: antes.w };
}

try {
  await enviar("Page.enable"); await enviar("Runtime.enable"); await enviar("Log.enable"); await enviar("Network.enable");
  const base = await ajusteApi();
  res.mediciones.estado_inicial_api = { numero: base.numero, inicio_ms: base.inicio_ms, fin_ms: base.fin_ms };

  // ===== Capturas =====
  await vp(1920, 1080);
  await cargar();
  await ev(`window.scrollTo(0,0)`);
  await foto("01-editor-completo-1920.png", true);
  await foto("02-primera-pantalla-1920.png", false);

  // Flujo compacto: 8 pasos, altura y detalle desplegable.
  const flujo = await ev(`(() => { const s = document.querySelector('.flujo-compacto'); const chips = [...s.querySelectorAll('.flujo-chip')]; const b = s.querySelector('button'); return { chips: chips.length, altura: Math.round(s.getBoundingClientRect().height), textos: chips.map(c => c.innerText.replace(/\\s+/g, ' ').trim()), estados: chips.map(c => c.dataset.estado), expandido: b.getAttribute('aria-expanded'), boton: b.textContent.trim() }; })()`);
  prueba("Flujo compacto: 8 etapas con estado", flujo.chips === 8 && flujo.estados.every((e) => ["completo", "en_curso", "pendiente", "error"].includes(e)), { ...flujo, textos: flujo.textos.slice(0, 8) });
  await clicBoton("Ver detalles");
  await dormir(300);
  const det = await ev(`({ tarjetas: document.querySelectorAll('.flujo-paso').length, altura: Math.round(document.querySelector('.flujo-compacto').getBoundingClientRect().height), expandido: document.querySelector('.flujo-compacto button').getAttribute('aria-expanded') })`);
  prueba("Flujo: 'Ver detalles' despliega las 8 tarjetas con su texto", det.tarjetas === 8 && det.expandido === "true", det);
  await foto("03-flujo-detalles-desplegados.png", false);
  await clicBoton("Ocultar detalles");
  await dormir(200);
  prueba("Flujo: 'Ocultar detalles' vuelve a la barra", (await ev(`document.querySelectorAll('.flujo-paso').length`)) === 0);

  // ===== Arrastre de asas (zona ampliada, sin saltos) =====
  const pos = await asas();
  const msPorPx = (pos[1].ms - pos[0].ms) / (pos[1].cx - pos[0].cx);
  res.mediciones.ms_por_pixel = msPorPx;
  const visible = pos[0].w;
  // Se agarra a 20 px del centro hacia afuera, fuera del asa visible (mitad = visible/2) pero dentro de la zona ampliada.
  const d1 = await arrastrar(0, -20, 50);
  const esperado1 = d1.antes_ms + 50 * msPorPx;
  prueba("Asa de inicio: agarre fuera del asa visible (-20 px) selecciona el asa", d1.golpe === "Inicio del clip", { ancho_visible_px: visible, golpe: d1.golpe });
  prueba("Asa de inicio: pulsar sin mover no cambia el tiempo (sin salto)", d1.tras_pulsar_ms === d1.antes_ms, { antes: d1.antes_ms, tras_pulsar: d1.tras_pulsar_ms });
  prueba("Asa de inicio: +50 px mueve el tiempo lo esperado (±200 ms)", Math.abs(d1.despues_ms - esperado1) <= 200, { antes: d1.antes_ms, despues: d1.despues_ms, esperado: Math.round(esperado1) });
  const d2 = await arrastrar(1, 20, -45);
  const esperado2 = d2.antes_ms - 45 * msPorPx;
  prueba("Asa de final: agarre fuera del asa visible (+20 px) selecciona el asa", d2.golpe === "Final del clip", { golpe: d2.golpe });
  prueba("Asa de final: pulsar sin mover no cambia el tiempo (sin salto)", d2.tras_pulsar_ms === d2.antes_ms, { antes: d2.antes_ms, tras_pulsar: d2.tras_pulsar_ms });
  prueba("Asa de final: -45 px mueve el tiempo lo esperado (±200 ms)", Math.abs(d2.despues_ms - esperado2) <= 200, { antes: d2.antes_ms, despues: d2.despues_ms, esperado: Math.round(esperado2) });
  prueba("Los tiempos arrastrados son múltiplos de 0,1 s", d1.despues_ms % 100 === 0 && d2.despues_ms % 100 === 0);
  const guardado = await ajusteApi();
  prueba("Arrastrar no cambia lo guardado", guardado.numero === base.numero && guardado.inicio_ms === base.inicio_ms && guardado.fin_ms === base.fin_ms);
  await ev(`document.querySelector('.editor-pista').scrollIntoView({block:'center'})`);
  await dormir(300);
  await foto("04-recorte-asas-1920.png", false);

  // ===== Vista previa: reproduce desde el inicio y se detiene en el final =====
  const lim = (await asas()).map((a) => a.ms);
  await clicBoton("Previsualizar fragmento");
  const muestras = [];
  const t0 = Date.now();
  while (Date.now() - t0 < lim[1] - lim[0] + 12000) {
    const v = await video();
    muestras.push({ ...v, ms: Date.now() - t0 });
    if (v.pausado && muestras.length > 3) break;
    await dormir(150);
  }
  const primera = muestras[0], ultima = muestras[muestras.length - 1];
  prueba("Vista previa: empieza en el inicio seleccionado", primera.t >= lim[0] - 100 && primera.t <= lim[0] + 1500, { inicio: lim[0], primera: primera.t });
  prueba("Vista previa: se detiene en el final seleccionado", ultima.pausado && Math.abs(ultima.t - lim[1]) <= 150, { fin: lim[1], ultima: ultima.t });
  prueba("Vista previa: nunca sale del intervalo", muestras.every((m) => m.t >= lim[0] - 100 && m.t <= lim[1] + 100), { min: Math.min(...muestras.map((m) => m.t)), max: Math.max(...muestras.map((m) => m.t)) });
  const trasPrev = await ajusteApi();
  prueba("Vista previa: no altera los límites guardados", trasPrev.numero === base.numero && trasPrev.fin_ms === base.fin_ms && trasPrev.inicio_ms === base.inicio_ms);

  // ===== Vista previa con cambio de límites durante la reproducción =====
  await clicBoton("Previsualizar fragmento");
  await dormir(1800);
  const antesCambio = await video();
  const finAntes = (await asas())[1].ms;
  await ev(`[...document.querySelectorAll('[aria-label="Ajuste fino del final"] button')].find(b => b.textContent.includes('+1 s')).click()`);
  await ev(`[...document.querySelectorAll('[aria-label="Ajuste fino del inicio"] button')].find(b => b.textContent.includes('+0,1')).click()`);
  const nuevo = (await asas()).map((a) => a.ms);
  const m2 = [];
  const t1 = Date.now();
  while (Date.now() - t1 < nuevo[1] - nuevo[0] + 12000) {
    const v = await video();
    m2.push({ ...v, ms: Date.now() - t1 });
    if (v.pausado && m2.length > 3) break;
    await dormir(150);
  }
  const ult2 = m2[m2.length - 1];
  const reinicio = m2.some((m, i) => i > 0 && m.t < m2[i - 1].t - 500);
  prueba("Cambio de límites durante la vista previa: se reinicia con la selección vigente", reinicio && m2.some((m) => Math.abs(m.t - nuevo[0]) < 1200), { antes_del_cambio_t: antesCambio.t, nuevos_limites: nuevo, finAntes });
  prueba("Cambio de límites durante la vista previa: se detiene en el nuevo final", ult2.pausado && Math.abs(ult2.t - nuevo[1]) <= 150, { nuevo_fin: nuevo[1], ultima: ult2.t });
  const trasPrev2 = await ajusteApi();
  prueba("Cambio durante vista previa: lo guardado sigue igual", trasPrev2.numero === base.numero && trasPrev2.fin_ms === base.fin_ms);

  // ===== Compacto 1366x768 (antes de guardar/restaurar, para mostrar el ajuste guardado) =====
  await vp(1366, 768);
  await cargar();
  await ev(`window.scrollTo(0,0)`);
  await foto("05-editor-compacto-1366.png", true);
  await foto("06-primera-pantalla-1366.png", false);
  res.mediciones.compacto = await ev(`(() => {
    const ancho = window.innerWidth, alto = window.innerHeight;
    const q = (s) => { const e = document.querySelector(s); if (!e) return null; const r = e.getBoundingClientRect(); return { x: Math.round(r.left), y: Math.round(r.top), w: Math.round(r.width), h: Math.round(r.height), bottom: Math.round(r.bottom) }; };
    const claves = [...document.querySelectorAll('main button, main a.boton, main [role=slider], main video')].map(e => ({ e, r: e.getBoundingClientRect() })).filter(x => x.r.width > 0);
    const solapes = [];
    for (let i = 0; i < claves.length; i++) for (let j = i + 1; j < claves.length; j++) {
      const a = claves[i].r, b = claves[j].r;
      if (claves[i].e.contains(claves[j].e) || claves[j].e.contains(claves[i].e)) continue;
      const w = Math.min(a.right, b.right) - Math.max(a.left, b.left), h = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
      if (w > 2 && h > 2) solapes.push((claves[i].e.getAttribute('aria-label') || claves[i].e.textContent.trim().slice(0, 25)) + ' x ' + (claves[j].e.getAttribute('aria-label') || claves[j].e.textContent.trim().slice(0, 25)));
    }
    const fuera = [...document.querySelectorAll('main *')].filter(e => { const r = e.getBoundingClientRect(); return r.width > 0 && (r.right > ancho + 1 || r.left < -1); }).length;
    return { ancho, alto, scrollWidth: document.documentElement.scrollWidth, elementos_fuera_horizontal: fuera, solapes, video: q('video'), pista: q('.editor-pista'), panel: q('.editor-panel'), flujo: q('.flujo-compacto'), acciones: q('.editor-acciones'), alto_documento: document.documentElement.scrollHeight };
  })()`);
  const c = res.mediciones.compacto;
  prueba("1366x768: sin desborde horizontal ni elementos fuera de la ventana", c.elementos_fuera_horizontal === 0 && c.scrollWidth <= c.ancho, c);
  prueba("1366x768: sin solapes entre botones, asas y video", c.solapes.length === 0, { solapes: c.solapes });
  prueba("1366x768: reproductor y línea de tiempo caben en la primera pantalla", c.pista.bottom <= c.alto && c.video.y >= 0, { pista_bottom: c.pista.bottom, alto: c.alto, video: c.video });
  const cortados = await ev(`[...document.querySelectorAll('.editor-acciones .boton, .flujo-compacto button, .editor-pasos .boton')].filter(b => b.scrollWidth > b.clientWidth + 1).map(b => b.textContent.trim())`);
  const alturaBoton = await ev(`(() => { const b = [...document.querySelectorAll('button')].find(b => b.textContent.includes('Previsualizar fragmento')); return Math.round(b.getBoundingClientRect().bottom); })()`);
  prueba("1366x768: botones sin texto cortado", cortados.length === 0, { cortados });
  prueba("1366x768: 'Previsualizar fragmento' visible sin desplazarse", alturaBoton <= 768, { bottom: alturaBoton });
  prueba("1366x768: el panel de edición va junto al reproductor", c.panel.x > c.video.x + c.video.w - 5, { video: c.video, panel: c.panel });

  // ===== Descartar, guardar y restaurar =====
  await vp(1920, 1080);
  await cargar();
  await clicBoton("+1 s"); // primer +1 s = inicio
  const trasMod = (await asas()).map((a) => a.ms);
  const sinGuardar = await ev(`document.body.innerText.includes('Cambios sin guardar')`);
  prueba("Modificar el borrador muestra 'Cambios sin guardar'", sinGuardar && trasMod[0] === base.inicio_ms + 1000, { inicio: trasMod[0] });
  await clicBoton("Descartar cambios");
  await dormir(300);
  const trasDescartar = (await asas()).map((a) => a.ms);
  prueba("Descartar vuelve al ajuste guardado y no toca la API", trasDescartar[0] === base.inicio_ms && trasDescartar[1] === base.fin_ms && (await ajusteApi()).numero === base.numero, { trasDescartar });

  await ev(`[...document.querySelectorAll('[aria-label="Ajuste fino del final"] button')].find(b => b.textContent.includes('1 s') && b.textContent.includes('−')).click()`);
  await clicBoton("Guardar ajuste");
  await dormir(1500);
  const trasGuardar = await ajusteApi();
  const textoGuardado = await textoPanel();
  prueba("Guardar crea el ajuste siguiente con el nuevo final", trasGuardar.numero === base.numero + 1 && trasGuardar.fin_ms === base.fin_ms - 1000 && trasGuardar.inicio_ms === base.inicio_ms, { numero: trasGuardar.numero, inicio: trasGuardar.inicio_ms, fin: trasGuardar.fin_ms });
  prueba("Tras guardar, la pantalla muestra 'Ajuste guardado'", textoGuardado.includes(`Ajuste guardado (versión ${trasGuardar.numero})`));
  prueba("El original se conserva en el historial y en el candidato", trasGuardar.original.inicio_ms === base.original.inicio_ms && trasGuardar.original.fin_ms === base.original.fin_ms && trasGuardar.historial.length === base.historial.length + 1, { historial: trasGuardar.historial.length });

  await clicBoton("Restaurar límites originales");
  await dormir(1500);
  const trasRestaurar = await ajusteApi();
  const textoRest = await textoPanel();
  prueba("Restaurar añade un ajuste con los límites originales", trasRestaurar.numero === base.numero + 2 && trasRestaurar.inicio_ms === base.original.inicio_ms && trasRestaurar.fin_ms === base.original.fin_ms && trasRestaurar.historial[0].origen === "restaurado" && trasRestaurar.historial.length === base.historial.length + 2, { numero: trasRestaurar.numero, historial: trasRestaurar.historial.length });
  prueba("Tras restaurar, la pantalla muestra 'Límites originales'", textoRest.includes("Límites originales"));
  res.mediciones.estado_final_api = { numero: trasRestaurar.numero, inicio_ms: trasRestaurar.inicio_ms, fin_ms: trasRestaurar.fin_ms };
} catch (e) {
  res.error_fatal = String(e);
  console.error("ERROR", e);
  try { await foto("error-estado-final.png", false); } catch { /* sin captura */ }
} finally {
  writeFileSync(`${SALIDA}\\resultados_mejoras.json`, JSON.stringify(res, null, 1));
  ws.close();
  chrome.kill();
  process.exit(0);
}
