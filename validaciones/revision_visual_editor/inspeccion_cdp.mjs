// Inspección visual del editor de clips con Chrome headless controlado por el protocolo DevTools (CDP).
// Playwright no está disponible en el proyecto ni en el entorno, y no se instaló nada: se usa el Chrome ya
// instalado y el WebSocket integrado de Node. No modifica código de la aplicación ni guarda ajustes.
import { spawn } from "node:child_process";
import { mkdirSync, writeFileSync } from "node:fs";

const RAIZ = "C:\\Jose\\ClipperAI\\validaciones\\revision_visual_editor";
const CAPTURAS = `${RAIZ}\\capturas`;
const URL = "http://127.0.0.1:3000/proyectos/1/videos/1/editor?candidato=4";
const CHROME = "C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe";
const PUERTO = 9223;
mkdirSync(CAPTURAS, { recursive: true });

const resultado = { acciones: [], consola: [], excepciones: [], red_fallos: [], red_http_error: [], mediciones: {} };
const accion = (texto, datos = {}) => {
  resultado.acciones.push({ texto, ...datos });
  console.log("ACCION:", texto, JSON.stringify(datos));
};
const dormir = (ms) => new Promise((r) => setTimeout(r, ms));

const chrome = spawn(
  CHROME,
  [
    "--headless=new",
    `--remote-debugging-port=${PUERTO}`,
    `--user-data-dir=${RAIZ}\\perfil_navegador`,
    "--no-first-run",
    "--no-default-browser-check",
    "--autoplay-policy=no-user-gesture-required",
    "--window-size=1920,1080",
    "about:blank",
  ],
  { stdio: "ignore" },
);

async function esperarNavegador() {
  for (let i = 0; i < 60; i++) {
    try {
      const r = await fetch(`http://127.0.0.1:${PUERTO}/json/list`);
      const lista = await r.json();
      const pagina = lista.find((t) => t.type === "page");
      if (pagina) return pagina;
    } catch {
      /* aún no está listo */
    }
    await dormir(500);
  }
  throw new Error("Chrome no abrió el puerto de depuración.");
}

const pagina = await esperarNavegador();
const ws = new WebSocket(pagina.webSocketDebuggerUrl);
await new Promise((ok, mal) => {
  ws.onopen = ok;
  ws.onerror = mal;
});
let contador = 0;
const pendientes = new Map();
const urls = new Map();
ws.onmessage = (m) => {
  const msg = JSON.parse(m.data);
  if (msg.id !== undefined) {
    const p = pendientes.get(msg.id);
    pendientes.delete(msg.id);
    if (msg.error) p.mal(new Error(`${msg.error.message}`));
    else p.ok(msg.result);
    return;
  }
  const { method, params } = msg;
  if (method === "Runtime.consoleAPICalled") {
    resultado.consola.push({ tipo: params.type, texto: params.args.map((a) => a.value ?? a.description ?? "").join(" ") });
  } else if (method === "Runtime.exceptionThrown") {
    resultado.excepciones.push(params.exceptionDetails.exception?.description ?? params.exceptionDetails.text);
  } else if (method === "Log.entryAdded") {
    resultado.consola.push({ tipo: `log.${params.entry.level}`, texto: params.entry.text, url: params.entry.url });
  } else if (method === "Network.requestWillBeSent") {
    urls.set(params.requestId, params.request.url);
  } else if (method === "Network.loadingFailed") {
    resultado.red_fallos.push({ url: urls.get(params.requestId), error: params.errorText, cancelado: params.canceled === true });
  } else if (method === "Network.responseReceived" && params.response.status >= 400) {
    resultado.red_http_error.push({ url: params.response.url, estado: params.response.status });
  }
};
const enviar = (method, params = {}) =>
  new Promise((ok, mal) => {
    const id = ++contador;
    pendientes.set(id, { ok, mal });
    ws.send(JSON.stringify({ id, method, params }));
  });
const evaluar = async (expresion) => {
  const r = await enviar("Runtime.evaluate", { expression: expresion, returnByValue: true, awaitPromise: true });
  if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description ?? "error al evaluar");
  return r.result.value;
};
const esperarHasta = async (expresion, limiteMs = 60000, nombre = expresion) => {
  const inicio = Date.now();
  while (Date.now() - inicio < limiteMs) {
    if (await evaluar(expresion).catch(() => false)) return true;
    await dormir(250);
  }
  throw new Error(`Tiempo agotado esperando: ${nombre}`);
};
async function capturar(nombre, { completa = true } = {}) {
  let clip;
  if (completa) {
    const m = await enviar("Page.getLayoutMetrics");
    clip = { x: 0, y: 0, width: Math.ceil(m.cssContentSize.width), height: Math.ceil(m.cssContentSize.height), scale: 1 };
  }
  const r = await enviar("Page.captureScreenshot", { format: "png", captureBeyondViewport: completa, ...(clip ? { clip } : {}) });
  writeFileSync(`${CAPTURAS}\\${nombre}`, Buffer.from(r.data, "base64"));
  accion(`Captura guardada: ${nombre}`, { completa, ...(clip ? { ancho: clip.width, alto: clip.height } : {}) });
}
async function viewport(ancho, alto) {
  await enviar("Emulation.setDeviceMetricsOverride", { width: ancho, height: alto, deviceScaleFactor: 1, mobile: false });
  accion(`Viewport ${ancho}x${alto}`);
}
async function raton(tipo, x, y) {
  await enviar("Input.dispatchMouseEvent", { type: tipo, x, y, button: tipo === "mouseMoved" ? "none" : "left", buttons: tipo === "mouseReleased" ? 0 : 1, clickCount: 1 });
}
const rectDe = (selector, indice = 0) =>
  evaluar(`(() => { const e = document.querySelectorAll(${JSON.stringify(selector)})[${indice}]; if (!e) return null; e.scrollIntoView({block:'center'}); const r = e.getBoundingClientRect(); return {x:r.x,y:r.y,w:r.width,h:r.height}; })()`);
const tiemposEditor = () =>
  evaluar(`[...document.querySelectorAll('.editor-tiempo')].map(e => e.textContent.trim())`);
const valoresAsas = () =>
  evaluar(`[...document.querySelectorAll('[role=slider]')].map(e => ({etiqueta: e.getAttribute('aria-label'), ms: Number(e.getAttribute('aria-valuenow')), texto: e.getAttribute('aria-valuetext')}))`);
const estadoVideo = () =>
  evaluar(`(() => { const v = document.querySelector('video'); return {t: v.currentTime, pausado: v.paused, listo: v.readyState, duracion: v.duration, terminado: v.ended, error: v.error ? v.error.code : null}; })()`);

try {
  await enviar("Page.enable");
  await enviar("Runtime.enable");
  await enviar("Log.enable");
  await enviar("Network.enable");

  // ---- 01 Editor inicial (1920x1080) ----------------------------------------------------------
  await viewport(1920, 1080);
  await enviar("Page.navigate", { url: URL });
  accion("Navegación al editor", { url: URL });
  await esperarHasta(`!!document.querySelector('#titulo-editor') && !!document.querySelector('video') && document.querySelectorAll('[role=slider]').length === 2`, 90000, "editor cargado");
  await esperarHasta(`document.querySelector('video').readyState >= 1`, 90000, "metadatos del video");
  await dormir(2500); // sugerencias, flujo y exportaciones terminan de cargar
  resultado.mediciones.titulo = await evaluar(`document.querySelector('#titulo-editor').textContent`);
  resultado.mediciones.inicial = {
    tiempos: await tiemposEditor(),
    asas: await valoresAsas(),
    video_src: await evaluar(`document.querySelector('video').currentSrc`),
    video: await estadoVideo(),
    botones: await evaluar(`[...document.querySelectorAll('button, a.boton')].map(b => ({texto: b.textContent.trim().replace(/\\s+/g,' '), deshabilitado: !!b.disabled}))`),
    mensaje_error_visible: await evaluar(`!!document.querySelector('.mensaje-error')`),
    badge: await evaluar(`[...document.querySelectorAll('.insignia')].map(e => e.textContent.trim()).slice(0, 20)`),
    flujo: await evaluar(`[...document.querySelectorAll('.flujo-paso')].map(e => e.innerText.replace(/\\n/g,' | '))`),
  };
  await evaluar(`window.scrollTo(0,0)`);
  await capturar("01-editor-inicial.png");

  // ---- 02 Reproductor ------------------------------------------------------------------------
  await rectDe("video");
  const antes = await estadoVideo();
  await evaluar(`document.querySelector('video').play().then(() => true)`);
  accion("Reproducción iniciada con video.play()", { antes });
  await dormir(4000);
  const durante = await estadoVideo();
  accion("Estado tras 4 s de reproducción", { durante });
  resultado.mediciones.reproduccion = { antes, durante, avance_s: durante.t - antes.t };
  await capturar("02-reproductor.png", { completa: false });
  await evaluar(`document.querySelector('video').pause()`);

  // ---- 03 Recorte con arrastre ---------------------------------------------------------------
  const tiempos0 = await tiemposEditor();
  const asas0 = await valoresAsas();
  const inicio = await rectDe("[role=slider]", 0);
  const x0 = inicio.x + inicio.w / 2;
  const y0 = inicio.y + inicio.h / 2;
  await raton("mouseMoved", x0, y0);
  await raton("mousePressed", x0, y0);
  for (let i = 1; i <= 10; i++) await raton("mouseMoved", x0 + i * 6, y0);
  await raton("mouseReleased", x0 + 60, y0);
  await dormir(600);
  const asasTrasInicio = await valoresAsas();
  accion("Arrastre del asa de inicio +60 px", { antes: asas0[0], despues: asasTrasInicio[0] });

  const fin = await rectDe("[role=slider]", 1);
  const x1 = fin.x + fin.w / 2;
  const y1 = fin.y + fin.h / 2;
  await raton("mouseMoved", x1, y1);
  await raton("mousePressed", x1, y1);
  for (let i = 1; i <= 10; i++) await raton("mouseMoved", x1 - i * 5, y1);
  await raton("mouseReleased", x1 - 50, y1);
  await dormir(600);
  const asasTrasFin = await valoresAsas();
  accion("Arrastre del asa de final -50 px", { antes: asasTrasInicio[1], despues: asasTrasFin[1] });

  // Botón de precisión (+1 s al inicio) y teclado en el asa de final.
  const antesBoton = (await valoresAsas())[0].ms;
  await evaluar(`[...document.querySelectorAll('[aria-label="Ajuste fino del inicio"] button')].find(b => b.textContent.includes('+0,1')).click()`);
  await dormir(300);
  const trasBoton = (await valoresAsas())[0].ms;
  accion("Botón +0,1 s del inicio", { antes_ms: antesBoton, despues_ms: trasBoton });
  await evaluar(`document.querySelectorAll('[role=slider]')[1].focus()`);
  const antesTecla = (await valoresAsas())[1].ms;
  await enviar("Input.dispatchKeyEvent", { type: "keyDown", key: "ArrowRight", code: "ArrowRight", windowsVirtualKeyCode: 39 });
  await enviar("Input.dispatchKeyEvent", { type: "keyUp", key: "ArrowRight", code: "ArrowRight", windowsVirtualKeyCode: 39 });
  await dormir(300);
  const trasTecla = (await valoresAsas())[1].ms;
  accion("Flecha derecha sobre el asa de final", { antes_ms: antesTecla, despues_ms: trasTecla });

  const tiempos1 = await tiemposEditor();
  const asas1 = await valoresAsas();
  resultado.mediciones.recorte = {
    tiempos_antes: tiempos0,
    tiempos_despues: tiempos1,
    asas_antes: asas0,
    asas_despues: asas1,
    indicador_sin_guardar: await evaluar(`[...document.querySelectorAll('.insignia')].some(e => e.textContent.includes('Cambios sin guardar'))`),
    boton_guardar_habilitado: await evaluar(`!![...document.querySelectorAll('button')].find(b => b.textContent.includes('Guardar ajuste') && !b.disabled)`),
  };
  await rectDe(".editor-pista");
  await dormir(300);
  await capturar("03-recorte.png", { completa: false });

  // ---- 04 Vista previa del fragmento ----------------------------------------------------------
  const intervalo = (await valoresAsas()).map((a) => a.ms);
  await evaluar(`[...document.querySelectorAll('button')].find(b => b.textContent.includes('Previsualizar fragmento')).click()`);
  accion("Clic en 'Previsualizar fragmento'", { inicio_ms: intervalo[0], fin_ms: intervalo[1] });
  await dormir(700);
  const muestras = [];
  let capturada = false;
  const t0 = Date.now();
  while (Date.now() - t0 < (intervalo[1] - intervalo[0]) + 15000) {
    const v = await estadoVideo();
    muestras.push({ ms_real: Date.now() - t0, t_video_ms: Math.round(v.t * 1000), pausado: v.pausado });
    if (!capturada && muestras.length > 6 && !v.pausado) {
      await rectDe("video");
      await capturar("04-vista-previa.png", { completa: false });
      capturada = true;
    }
    if (v.pausado && muestras.length > 3) break;
    await dormir(400);
  }
  const ultima = muestras[muestras.length - 1];
  const primera = muestras[0];
  resultado.mediciones.vista_previa = {
    intervalo_ms: intervalo,
    primera_muestra: primera,
    ultima_muestra: ultima,
    se_detuvo_en_el_final: ultima.pausado && Math.abs(ultima.t_video_ms - intervalo[1]) <= 250,
    max_t_video_ms: Math.max(...muestras.map((m) => m.t_video_ms)),
    min_t_video_ms: Math.min(...muestras.map((m) => m.t_video_ms)),
    n_muestras: muestras.length,
    captura_tomada_en_reproduccion: capturada,
  };
  accion("Vista previa terminada", resultado.mediciones.vista_previa);
  if (!capturada) await capturar("04-vista-previa.png", { completa: false });

  // ---- 05 Resolución compacta -----------------------------------------------------------------
  await viewport(1366, 768);
  await enviar("Page.navigate", { url: URL });
  await esperarHasta(`!!document.querySelector('#titulo-editor') && document.querySelectorAll('[role=slider]').length === 2`, 90000, "editor cargado (compacto)");
  await esperarHasta(`document.querySelector('video').readyState >= 1`, 90000, "metadatos (compacto)");
  await dormir(2500);
  resultado.mediciones.compacto = await evaluar(`(() => {
    const ancho = window.innerWidth;
    const desbordados = [...document.querySelectorAll('main *')].filter(e => { const r = e.getBoundingClientRect(); return r.width > 0 && (r.right > ancho + 1 || r.left < -1); })
      .slice(0, 15).map(e => e.tagName.toLowerCase() + '.' + (e.className || '').toString().slice(0, 40) + ' right=' + Math.round(e.getBoundingClientRect().right));
    const claves = [...document.querySelectorAll('main button, main a.boton, main [role=slider], main video')].map(e => ({ e, r: e.getBoundingClientRect() })).filter(x => x.r.width > 0);
    const solapes = [];
    for (let i = 0; i < claves.length; i++) for (let j = i + 1; j < claves.length; j++) {
      const a = claves[i].r, b = claves[j].r;
      if (claves[i].e.contains(claves[j].e) || claves[j].e.contains(claves[i].e)) continue;
      const w = Math.min(a.right, b.right) - Math.max(a.left, b.left), h = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
      if (w > 2 && h > 2) solapes.push((claves[i].e.getAttribute('aria-label') || claves[i].e.textContent.trim().slice(0, 30)) + ' x ' + (claves[j].e.getAttribute('aria-label') || claves[j].e.textContent.trim().slice(0, 30)));
    }
    return { ancho_ventana: ancho, scrollWidth: document.documentElement.scrollWidth, desborde_horizontal: document.documentElement.scrollWidth > ancho + 1, desbordados, solapes, alto_documento: document.documentElement.scrollHeight };
  })()`);
  await evaluar(`window.scrollTo(0,0)`);
  await capturar("05-editor-resolucion-compacta.png");
  accion("Medición de desborde y solapes en 1366x768", resultado.mediciones.compacto);
} catch (error) {
  resultado.error_fatal = String(error);
  console.error("ERROR:", error);
  try {
    await capturar("error-estado-final.png", { completa: false });
  } catch {
    /* sin captura posible */
  }
} finally {
  writeFileSync(`${RAIZ}\\resultados_inspeccion.json`, JSON.stringify(resultado, null, 1));
  ws.close();
  chrome.kill();
  process.exit(0);
}
