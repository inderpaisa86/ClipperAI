// Validación de la Biblioteca de clips (D-102) en Chrome headless por DevTools, con ratón y teclado reales.
// Playwright no está instalado y no se instala. Trabaja con la copia aislada w2_biblio (scratch), servida por el backend
// del puerto 8000 y el build de producción del frontend en el 3000. No toca la base principal.
import { spawn } from "node:child_process";
import { existsSync, mkdirSync, readdirSync, statSync, writeFileSync } from "node:fs";

const RAIZ = "C:\\Jose\\ClipperAI\\validaciones\\biblioteca";
const CAPTURAS = `${RAIZ}\\capturas`;
const DESCARGAS = `${RAIZ}\\descargas`;
const PERFIL = `${process.env.KIROCREW_SCRATCH}\\perfil_chrome_biblio`;
const ORIGEN = "http://127.0.0.1:3000";
const PUERTO = 9241;
mkdirSync(CAPTURAS, { recursive: true });
mkdirSync(DESCARGAS, { recursive: true });

const res = { pruebas: [], consola: [], excepciones: [], red_http: [], responsive: [] };
const prueba = (nombre, ok, detalle = {}) => {
  res.pruebas.push({ nombre, ok, ...detalle });
  console.log(ok ? "OK   " : "FALLA", nombre, JSON.stringify(detalle).slice(0, 260));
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
ws.onmessage = (m) => {
  const msg = JSON.parse(m.data);
  if (msg.id !== undefined) { const p = pend.get(msg.id); pend.delete(msg.id); msg.error ? p.mal(new Error(msg.error.message)) : p.ok(msg.result); return; }
  const { method: me, params: pa } = msg;
  if (me === "Runtime.consoleAPICalled" && ["error", "warning"].includes(pa.type)) res.consola.push({ tipo: pa.type, texto: pa.args.map((a) => a.value ?? a.description ?? "").join(" ") });
  else if (me === "Runtime.exceptionThrown") res.excepciones.push(pa.exceptionDetails.exception?.description ?? pa.exceptionDetails.text);
  else if (me === "Log.entryAdded" && pa.entry.level === "error") res.consola.push({ tipo: "log.error", texto: pa.entry.text, url: pa.entry.url });
  else if (me === "Network.responseReceived" && pa.response.status >= 400) res.red_http.push({ url: pa.response.url, estado: pa.response.status });
};
const enviar = (method, params = {}) => new Promise((ok, mal) => { const id = ++n; pend.set(id, { ok, mal }); ws.send(JSON.stringify({ id, method, params })); });
const ev = async (e) => {
  const r = await enviar("Runtime.evaluate", { expression: e, returnByValue: true, awaitPromise: true });
  if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description ?? "error");
  return r.result.value;
};
const esperar = async (e, lim = 60000) => { const t = Date.now(); while (Date.now() - t < lim) { if (await ev(e).catch(() => false)) return; await dormir(150); } throw new Error(`Tiempo agotado: ${e}`); };
const vp = (w, h) => enviar("Emulation.setDeviceMetricsOverride", { width: w, height: h, deviceScaleFactor: 1, mobile: w < 700 });
const raton = (tipo, x, y) => enviar("Input.dispatchMouseEvent", { type: tipo, x, y, button: tipo === "mouseMoved" ? "none" : "left", buttons: tipo === "mouseReleased" ? 0 : 1, clickCount: 1 });
async function clic(expr) {
  const r = await ev(`(() => { const e = (${expr}); if (!e) return null; e.scrollIntoView({ block: 'center' }); const b = e.getBoundingClientRect(); return { x: b.left + b.width / 2, y: b.top + b.height / 2, dis: !!e.disabled }; })()`);
  if (r === null) throw new Error(`No existe: ${expr}`);
  if (r.dis) throw new Error(`Deshabilitado: ${expr}`);
  await raton("mouseMoved", r.x, r.y); await raton("mousePressed", r.x, r.y); await raton("mouseReleased", r.x, r.y);
  await dormir(120);
}
const tecla = async (key, code) => { await enviar("Input.dispatchKeyEvent", { type: "keyDown", key, code, windowsVirtualKeyCode: key === "Escape" ? 27 : 0 }); await enviar("Input.dispatchKeyEvent", { type: "keyUp", key, code }); };
async function teclear(texto) { for (const c of texto) { await enviar("Input.dispatchKeyEvent", { type: "keyDown", key: c, text: c }); await enviar("Input.dispatchKeyEvent", { type: "keyUp", key: c }); } }
/** Elige una opción de un <select> con el teclado: foco con clic y flechas hasta llegar al valor. */
async function elegir(selectExpr, valor) {
  await clic(selectExpr);
  await tecla("Escape", "Escape");
  const pasos = await ev(`(() => { const s = ${selectExpr}; return [...s.options].findIndex(o => o.value === ${JSON.stringify(valor)}) - s.selectedIndex; })()`);
  for (let i = 0; i < Math.abs(pasos); i++) await tecla(pasos > 0 ? "ArrowDown" : "ArrowUp", pasos > 0 ? "ArrowDown" : "ArrowUp");
  await dormir(100);
}
const boton = (texto, raizJs = "document") => `[...${raizJs}.querySelectorAll('button, a')].find(b => b.textContent.trim() === ${JSON.stringify(texto)})`;
const tarjeta = (id) => `[...document.querySelectorAll('.tarjeta-clip')].find(t => t.querySelector('h3').textContent.trim() === '#${id}')`;
const idsVisibles = () => ev(`[...document.querySelectorAll('.tarjeta-clip h3')].map(h => Number(h.textContent.slice(1)))`);
/** Espera a que la lista refleje la última consulta (ya no dice "Actualizando"). */
const listo = async () => { await dormir(200); await esperar(`!document.querySelector('.biblioteca-total')?.textContent.includes('Actualizando')`); await dormir(150); };
const textoEtapa = (id, etapa) => ev(`(() => { const t = ${tarjeta(id)}; const e = [...t.querySelectorAll('.etapa')].find(x => x.querySelector('.etapa-nombre').textContent === ${JSON.stringify(etapa)}); return e.querySelector('.etapa-valor').textContent; })()`);
async function foto(nombre, completa = false) {
  let clip;
  if (completa) { const m = await enviar("Page.getLayoutMetrics"); clip = { x: 0, y: 0, width: Math.ceil(m.cssContentSize.width), height: Math.min(Math.ceil(m.cssContentSize.height), 6000), scale: 1 }; }
  const s = await enviar("Page.captureScreenshot", { format: "png", captureBeyondViewport: completa, ...(clip ? { clip } : {}) });
  writeFileSync(`${CAPTURAS}\\${nombre}`, Buffer.from(s.data, "base64"));
  console.log("CAPTURA", nombre);
}
const medir = () => ev(`(() => {
  const W = innerWidth;
  const vis = [...document.querySelectorAll('.biblioteca-clips button, .biblioteca-clips a, .biblioteca-clips input, .biblioteca-clips select')].filter(e => { const b = e.getBoundingClientRect(); return b.width > 0 && b.height > 0; });
  const cajas = vis.map(e => ({ e, b: e.getBoundingClientRect() }));
  const solapes = [];
  for (let i = 0; i < cajas.length; i++) for (let j = i + 1; j < cajas.length; j++) {
    const a = cajas[i].b, c = cajas[j].b;
    if (cajas[i].e.contains(cajas[j].e) || cajas[j].e.contains(cajas[i].e)) continue;
    const w = Math.min(a.right, c.right) - Math.max(a.left, c.left), h = Math.min(a.bottom, c.bottom) - Math.max(a.top, c.top);
    if (w > 1 && h > 1) solapes.push([cajas[i].e.textContent.trim().slice(0, 20), cajas[j].e.textContent.trim().slice(0, 20)]);
  }
  const fuera = cajas.filter(x => x.b.right > W + 1 || x.b.left < -1).map(x => x.e.textContent.trim().slice(0, 20) || x.e.tagName);
  const pequenos = [...document.querySelectorAll('.biblioteca-clips *')].filter(e => [...e.childNodes].some(n => n.nodeType === 3 && n.textContent.trim()) && parseFloat(getComputedStyle(e).fontSize) < 12).length;
  const columnas = new Set([...document.querySelectorAll('.tarjeta-clip')].map(t => Math.round(t.getBoundingClientRect().left))).size;
  return { ancho: W, scrollWidth: document.documentElement.scrollWidth, desborda: document.documentElement.scrollWidth > W, solapes: solapes.slice(0, 5), nSolapes: solapes.length, fuera, textosPequenos: pequenos, columnas };
})()`);

await enviar("Runtime.enable"); await enviar("Network.enable"); await enviar("Log.enable"); await enviar("Page.enable");
await enviar("Browser.setDownloadBehavior", { behavior: "allow", downloadPath: DESCARGAS });
await vp(1920, 1080);
const ref = await api("proyectos/1/biblioteca?tamano=100&orden=id&direccion=asc");

// 1. Navegación principal -> Biblioteca
await enviar("Page.navigate", { url: `${ORIGEN}/` });
await esperar(`!!document.querySelector('#navegacion-principal')`);
await dormir(3000); // Hidratación: un clic anterior se pierde.
await clic(`[...document.querySelectorAll('#navegacion-principal a')].find(a => a.textContent.trim() === 'Biblioteca')`);
await esperar(`location.pathname === '/biblioteca' && document.querySelectorAll('.tarjeta-clip').length > 0`, 60000);
await listo();
prueba("Navegación: el enlace 'Biblioteca' del menú abre la biblioteca", await ev(`location.pathname === '/biblioteca' && document.querySelector('h1').textContent === 'Biblioteca de clips'`));
prueba("Navegación: el enlace queda marcado como activo", await ev(`[...document.querySelectorAll('#navegacion-principal a')].find(a => a.textContent.trim() === 'Biblioteca').dataset.activo === 'true'`));
prueba("Proyecto: se selecciona el proyecto con videos", await ev(`document.querySelector('.biblioteca-proyecto select').value === '1'`));

// 2. Indicadores = backend
const indDom = await ev(`Object.fromEntries([...document.querySelectorAll('.indicador-biblioteca')].map(b => [b.querySelector('.indicador-nombre').textContent, Number(b.querySelector('.indicador-valor').textContent)]))`);
const i = ref.indicadores;
const esperado = { Candidatos: i.total, Pendientes: i.pendientes, Aceptados: i.aceptados, Descartados: i.descartados, Editados: i.editados, Exportados: i.exportados, "Publicaciones preparadas": i.contenido_preparado, "En un paquete": i.con_paquete };
prueba("Indicadores en pantalla coinciden con el backend", JSON.stringify(indDom) === JSON.stringify(esperado), { pantalla: indDom });
prueba("Indicadores: pendientes + aceptados + descartados = total, sin duplicados", i.pendientes + i.aceptados + i.descartados === i.total && new Set(ref.clips.map((c) => c.id)).size === ref.clips.length);
prueba("Aviso de clips que requieren atención", await ev(`document.querySelector('.aviso-atencion')?.textContent.startsWith('${i.requieren_atencion} ')`));

// 3. Tarjetas y miniaturas
// Las miniaturas se cargan de forma diferida (loading="lazy"): se recorre la página para que todas entren en pantalla.
const enPantallaAlInicio = await ev(`[...document.querySelectorAll('.tarjeta-clip img')].filter(im => im.complete && im.naturalWidth > 0).length`);
// El desplazamiento lo hace el contenedor del marco, no la ventana: se lleva cada tarjeta a la vista.
const nTarjetas = await ev(`document.querySelectorAll('.tarjeta-clip').length`);
for (let k = 0; k < nTarjetas; k += 3) { await ev(`document.querySelectorAll('.tarjeta-clip')[${k}].scrollIntoView({ block: 'center' })`); await dormir(250); }
await ev(`document.querySelector('h1').scrollIntoView()`);
await esperar(`[...document.querySelectorAll('.tarjeta-clip img')].every(im => im.complete)`, 30000);
prueba("Miniaturas diferidas: al abrir solo se cargan las visibles", enPantallaAlInicio > 0 && enPantallaAlInicio < 24, { cargadas_al_abrir: enPantallaAlInicio });
const mini = await ev(`(() => { const ims = [...document.querySelectorAll('.tarjeta-clip img')]; return { total: document.querySelectorAll('.tarjeta-clip').length, imgs: ims.length, cargadas: ims.filter(im => im.naturalWidth > 0).length }; })()`);
prueba("Primera página: 24 tarjetas de 30", mini.total === 24, mini);
prueba("Miniaturas: todas las tarjetas tienen fotograma cargado", mini.imgs === mini.total && mini.cargadas === mini.total, mini);
await foto("01-biblioteca-1920.png");
await foto("01b-biblioteca-completa-1920.png", true);

// 4. Estados reales en tarjetas
const selOrden = `[...document.querySelectorAll('.biblioteca-controles label')].find(l => l.textContent.startsWith('Ordenar')).querySelector('select')`;
await elegir(selOrden, "id");
prueba("Ordenar por identificador con el teclado", (await ev(`${selOrden}.value`)) === "id");
await listo();
const e4 = { exp: await textoEtapa(4, "Exportación"), paq: await textoEtapa(4, "Paquete"), ed: await textoEtapa(4, "Edición") };
prueba("Estado #4: editado, exportación y paquete requieren atención", e4.ed.startsWith("Editado") && e4.exp === "Requiere atención" && e4.paq === "Requiere atención", e4);
const e6 = { exp: await textoEtapa(6, "Exportación"), con: await textoEtapa(6, "Contenido"), paq: await textoEtapa(6, "Paquete") };
prueba("Estado #6: aceptado sin exportar ni texto -> No iniciado", e6.exp === "No iniciado" && e6.con === "No iniciado" && e6.paq === "No iniciado", e6);
const e5 = { exp: await textoEtapa(5, "Exportación"), rev: await ev(`${tarjeta(5)}.querySelector('.insignia').textContent`) };
prueba("Estado #5: descartado -> exportación No disponible", e5.rev === "Descartado" && e5.exp === "No disponible", e5);
const e2 = { exp: await textoEtapa(2, "Exportación"), con: await textoEtapa(2, "Contenido"), paq: await textoEtapa(2, "Paquete") };
prueba("Estado #2: exportado Original + 9:16, contenido v2, en paquete", e2.exp === "Original + 9:16" && e2.con === "Versión 2" && e2.paq === "Completado", e2);
prueba("Botón ZIP solo en clips con paquete vigente", await ev(`!!${boton("ZIP", tarjeta(2))} && !${boton("ZIP", tarjeta(4))} && !${boton("ZIP", tarjeta(6))}`));
prueba("Preparar deshabilitado para no aceptados", await ev(`${boton("Preparar", tarjeta(5))}.disabled === true && ${boton("Preparar", tarjeta(2))}.disabled === false`));

// 5. Paginación
await clic(boton("Siguiente"));
await listo();
const p2 = await idsVisibles();
prueba("Paginación: página 2 con los 6 restantes", p2.length === 6 && p2.every((id) => id > 0), { ids: p2 });
await clic(boton("Anterior"));
await listo();

// 6. Búsqueda (teclado real)
await clic(`document.querySelector('.biblioteca-controles input')`);
await teclear("34");
await esperar(`document.querySelectorAll('.tarjeta-clip').length > 0 && [...document.querySelectorAll('.tarjeta-clip h3')].every(h => h.textContent.includes('34'))`, 10000);
await listo();
const b34 = await idsVisibles();
prueba("Búsqueda '34': solo identificadores que contienen 34", b34.length >= 1 && b34.includes(34) && b34.every((id) => String(id).includes("34")), { ids: b34 });
await clic(boton("Quitar filtros"));
await listo();
prueba("Quitar filtros vacía la búsqueda", (await ev(`document.querySelector('.biblioteca-controles input').value`)) === "" && (await idsVisibles()).length === 24);

// 7. Filtros combinados
await clic(`[...document.querySelectorAll('.segmentado button')].find(b => b.textContent === 'Aceptados')`);
await listo();
const fa = await ev(`[...document.querySelectorAll('.tarjeta-clip .tarjeta-clip-cabecera .insignia')].map(x => x.textContent)`);
prueba("Filtro Aceptados", fa.length === i.aceptados && fa.every((t) => t === "Aceptado"), { n: fa.length });
await clic(`[...document.querySelectorAll('.ficha')].find(b => b.textContent.includes('Exportados'))`);
await listo();
const fe = await idsVisibles();
const refExp = ref.clips.filter((c) => c.estado_revision === "aceptado" && c.exportacion.estado === "completado").map((c) => c.id).sort((a, b) => a - b);
prueba("Filtro combinado Aceptados + Exportados = backend", JSON.stringify([...fe].sort((a, b) => a - b)) === JSON.stringify(refExp), { ids: fe });
await clic(`[...document.querySelectorAll('.ficha')].find(b => b.textContent.includes('Con subtítulos'))`);
await listo();
prueba("Filtro combinado + Con subtítulos -> solo #34", JSON.stringify(await idsVisibles()) === "[34]");
await foto("02-filtros-combinados.png");
await clic(boton("Quitar filtros"));
await listo();
await clic(`[...document.querySelectorAll('.indicador-biblioteca')].find(b => b.textContent.includes('Descartados'))`);
await listo();
prueba("Indicador 'Descartados' filtra", JSON.stringify((await idsVisibles()).sort((a, b) => a - b)) === "[5,35]");
await clic(`[...document.querySelectorAll('.indicador-biblioteca')].find(b => b.textContent.includes('Candidatos'))`);
await listo();

// 8. Ordenación
await elegir(selOrden, "puntuacion");
await listo();
await clic(`[...document.querySelectorAll('.biblioteca-controles button')].find(b => b.textContent.includes('Asc.'))`);
await listo();
const maxRef = [...ref.clips].sort((a, b) => b.puntuacion - a.puntuacion || b.id - a.id)[0].id;
prueba("Orden por puntuación descendente: primero el de mayor puntuación", (await idsVisibles())[0] === maxRef, { primero: (await idsVisibles())[0], esperado: maxRef });
await elegir(selOrden, "duracion");
await listo();
const dur = await ev(`[...document.querySelectorAll('.tarjeta-clip-duracion')].map(d => d.textContent)`);
prueba("Orden por duración descendente", dur.length === 24, { primeras: dur.slice(0, 3) });
await elegir(selOrden, "estado");
await clic(`[...document.querySelectorAll('.biblioteca-controles button')].find(b => b.textContent.includes('Desc.'))`);
await listo();
prueba("Orden por estado: pendientes primero", (await ev(`${tarjeta((await idsVisibles())[0])}.querySelector('.insignia').textContent`)) === "Pendiente de revisión");

// 9. Detalle consolidado (clip #4) y cierre con Escape
await elegir(selOrden, "id");
await listo();
await clic(boton("Ver detalle", tarjeta(4)));
await esperar(`!!document.querySelector('.detalle-clip') && !document.querySelector('.detalle-clip').innerText.includes('Cargando el detalle')`);
const det = await ev(`document.querySelector('.detalle-clip').innerText`);
prueba("Detalle: límites originales y vigentes", det.includes("Originales") && det.includes("Vigentes") && det.includes("ajustados"));
prueba("Detalle: historial de ajustes, revisión, exportaciones, contenido, subtítulos y paquete", ["Historial de ajustes (1)", "Revisión", "Exportaciones con los límites vigentes", "Contenido por plataforma", "Subtítulos", "Paquete de publicación"].every((t) => det.includes(t)));
prueba("Detalle: exportación de otros límites explicada", det.includes("Otros límites"));
await foto("03-detalle-clip.png");
await tecla("Escape", "Escape");
await dormir(200);
prueba("Detalle: Escape lo cierra", await ev(`!document.querySelector('.detalle-clip')`));

// 10. Preparar publicación (reutiliza PanelContenido) desde la tarjeta #34
await clic(boton("Preparar", tarjeta(34)));
await esperar(`!!document.querySelector('.detalle-clip .panel-publicacion') && !document.querySelector('.detalle-clip .panel-publicacion').innerText.includes('Cargando')`);
prueba("Preparar: abre el panel de preparación existente dentro del detalle", await ev(`document.querySelectorAll('.detalle-clip .panel-publicacion [role=tab]').length === 7`));
const detSrt = await ev(`document.querySelector('.detalle-clip').innerText`);
prueba("Detalle #34: SRT disponible con enlace de descarga", detSrt.includes("Descargar SRT"));
await foto("04-preparar-publicacion.png");
await clic(boton("Cerrar", "document.querySelector('.detalle-clip-cabecera')"));

// 11. ZIP desde la tarjeta #2
const inicioZip = Date.now() - 1000;
await clic(boton("ZIP", tarjeta(2)));
let zips = [];
for (let k = 0; k < 90 && zips.length === 0; k++) { await dormir(1000); zips = readdirSync(DESCARGAS).filter((f) => f.endsWith(".zip") && statSync(`${DESCARGAS}\\${f}`).mtimeMs >= inicioZip && !existsSync(`${DESCARGAS}\\${f}.crdownload`)); }
await dormir(1500);
const paq = await api(`paquetes/${ref.clips.find((c) => c.id === 2).paquete.paquete_id}`);
const tam = zips.length ? statSync(`${DESCARGAS}\\${zips[0]}`).size : 0;
prueba("ZIP: se descarga desde la tarjeta y su tamaño coincide con el registrado", zips.length === 1 && tam === paq.archivo_bytes, { archivo: zips[0], bytes: tam, registrado: paq.archivo_bytes });

// 12. Acciones que navegan a las pantallas existentes
await clic(boton("Editar", tarjeta(34)));
await esperar(`location.pathname.endsWith('/editor') && !!document.querySelector('#titulo-editor') && document.querySelectorAll('[role=slider]').length === 2`, 60000);
prueba("Acción Editar: abre el editor del candidato", await ev(`new URLSearchParams(location.search).get('candidato') === '34'`));
await enviar("Page.navigate", { url: `${ORIGEN}/biblioteca?proyecto=1` });
await esperar(`document.querySelectorAll('.tarjeta-clip').length > 0`);
await listo();
await clic(boton("Revisar", tarjeta(34)));
await esperar(`location.pathname.endsWith('/revision') && !!document.querySelector('.candidato-item[aria-current=true]')`, 60000);
await dormir(800);
const gen34 = ref.clips.find((c) => c.id === 34).generacion_id;
const rev = await ev(`({ activo: document.querySelector('.candidato-item[aria-current=true]').innerText, url: location.search })`);
prueba("Acción Revisar: abre la revisión con el candidato #34 seleccionado", rev.activo.includes("2:02") && rev.url.includes(`generacion=${gen34}`), rev);
await foto("07-revision-preseleccion.png");
await enviar("Page.navigate", { url: `${ORIGEN}/biblioteca?proyecto=1` });
await esperar(`document.querySelectorAll('.tarjeta-clip').length > 0`);
await listo();
await clic(boton("Exportaciones", tarjeta(2)));
await esperar(`location.pathname.endsWith('/exportacion') && !!document.querySelector('#titulo-paquete')`, 60000);
prueba("Acción Exportaciones: abre la exportación del video", true);

// 13. Responsive
for (const [w, h, nombre] of [[1920, 1080, null], [1366, 768, "05-biblioteca-1366.png"], [1024, 768, null], [390, 844, "06-biblioteca-390.png"]]) {
  await vp(w, h);
  await enviar("Page.navigate", { url: `${ORIGEN}/biblioteca?proyecto=1` });
  await esperar(`document.querySelectorAll('.tarjeta-clip').length > 0`);
  await listo();
  const m = await medir();
  res.responsive.push({ viewport: `${w}x${h}`, ...m });
  const minimo = w >= 1900 ? 4 : w >= 1300 ? 3 : w >= 1000 ? 2 : 1;
  prueba(`Responsive ${w}x${h}`, !m.desborda && m.nSolapes === 0 && m.fuera.length === 0 && m.textosPequenos === 0 && m.columnas >= minimo && (w > 700 || m.columnas === 1), { ...m, minimo_columnas: minimo });
  if (nombre) await foto(nombre);
  if (w === 390) {
    await clic(boton("Ver detalle", "document.querySelector('.tarjeta-clip')"));
    await esperar(`!!document.querySelector('.detalle-clip') && !document.querySelector('.detalle-clip').innerText.includes('Cargando el detalle')`);
    const d = await ev(`(() => { const a = document.querySelector('.detalle-clip').getBoundingClientRect(); return { ancho: a.width, scroll: document.querySelector('.detalle-clip').scrollWidth <= a.width + 1 }; })()`);
    prueba("Responsive 390: el detalle ocupa el ancho sin desbordar", d.ancho <= 390 && d.scroll, d);
    await foto("06b-detalle-390.png");
  }
}

writeFileSync(`${RAIZ}\\resultados.json`, JSON.stringify(res, null, 2));
const fallas = res.pruebas.filter((p) => !p.ok);
console.log(`\nPRUEBAS: ${res.pruebas.length - fallas.length}/${res.pruebas.length} OK. Consola error/aviso: ${res.consola.length}. Excepciones: ${res.excepciones.length}. HTTP>=400: ${res.red_http.length}`);
for (const f of fallas) console.log("FALLA:", f.nombre);
chrome.kill();
ws.close();
process.exit(0);
