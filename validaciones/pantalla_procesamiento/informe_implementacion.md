# Pantalla de procesamiento de videos

Fecha: 2026-12-22. Sin commits ni dependencias nuevas. Detectores, scoring, SmartClipSelector y la lógica de procesamiento quedan sin cambios.

## 1. Inspección

- **Inicio del análisis:** `POST videos/{id}/produccion` (`procesarVideo`). Encola audio, video, candidatos, contexto visual y transcripción, sin repetir lo hecho. Ya lo usaban el resumen del proyecto, Revisión y Análisis.
- **Estado:** `GET proyectos/{id}/produccion?video_id=` calcula cada etapa con la base y la cola de trabajos. Da `estado`, `detalle`, `progreso`, `fecha`, `opcional` y la lista `en_curso`.
- **Progreso real:** viene de la tabla `trabajos` y de cada módulo. El análisis de audio y video, el contexto visual y la transcripción informan porcentaje. La búsqueda de candidatos no lo informa.
- **Cola:** se ejecuta un trabajo a la vez por orden de id. La recuperación vuelve a encolar un trabajo interrumpido hasta 3 intentos (`worker.max_intentos = 3`). El reintento manual consiste en volver a llamar a `procesarVideo`, que solo encola lo que falta o falló.
- **Hueco detectado:** el backend distinguía "en cola" de "en ejecución" solo en el texto del detalle ("En cola: …"). La interfaz no podía mostrarlo sin interpretar ese texto.

## 2. Decisiones

- **Cambio mínimo en el backend.** Agregué un campo `en_cola: bool` a cada etapa de producción. Es `true` cuando la etapa está `en_progreso` y su trabajo todavía espera en la cola. Se calcula con el estado ya existente del trabajo, sin lógica nueva. Es aditivo: los clientes anteriores lo ignoran y en el frontend es opcional. Se justifica porque el requisito pide distinguir trabajos en cola de trabajos en ejecución, y leerlo del texto del detalle sería frágil.
- **Una pantalla, no un sistema paralelo.** `/procesamiento?proyecto=&video=` usa los mismos endpoints. Las etapas se calculan con `etapasDeAnalisis`, que ya usaba Análisis, así que ambas pantallas muestran lo mismo.
- **Al iniciar desde Análisis**, o al pulsar "Procesar ahora" de un video en el proyecto, se abre esta pantalla. Si hay trabajo en curso, Análisis y el proyecto muestran un botón "Ver procesamiento". El menú lateral también la incluye.
- **Estados por etapa:**
  - Pendiente.
  - En cola.
  - En proceso.
  - Completada.
  - Completada en parte (transcripción parcial).
  - Error.
  - No solicitada: una etapa opcional que no se pidió. No se da por supuesto que todas las etapas se ejecutan.
- **Porcentaje:** solo aparece si la etapa se está ejecutando y el backend informa un valor mayor que 0. En los demás casos hay una barra indeterminada y el nombre de la etapa. En cola no hay barra.
- **Tiempo transcurrido:** se cuenta desde que se pidió el análisis en curso, con la fecha de creación del análisis o del contexto visual. Con todo terminado se muestra el tiempo de proceso, igual que en Análisis.
- **Una etapa opcional fallida no invalida el análisis.** Durante la prueba real, la transcripción falló porque el fragmento no tiene voz. Antes la pantalla habría marcado todo como "Con error". Ahora queda "Completado con avisos", con la etapa y el motivo. El mismo criterio se aplicó a Análisis ("Completo con avisos").
- **Consultas:** cada 2 s, solo mientras haya trabajo en curso. Se pausan con la pestaña oculta y se reanudan al volver. Ante fallos se espacian (2, 4, 8 y como máximo 10 s) con un aviso de que el trabajo sigue en el servidor. La miniatura y el contexto se vuelven a leer solo cuando cambia alguna etapa.
- **Recuperación:** no hay estado propio en el navegador. Al actualizar o volver, todo se lee del servidor. El menú lateral reabre el último video visto.
- **Errores:** se muestra la etapa y el mensaje del backend. Nada se reinicia solo. "Reintentar lo que falló" usa `procesarVideo`.
- **Visual:** cabecera con el fotograma del video y un barrido naranja mientras procesa. Una píldora de estado por color, segmentos de progreso por etapa y una línea de tiempo vertical con nodos. El nodo en proceso pulsa suavemente. Las animaciones se desactivan con `prefers-reduced-motion`.

## 3. Archivos

**Backend**

- `backend/app/modules/produccion/service.py`: campo `en_cola` en cada etapa.
- `backend/tests/test_produccion.py`: dos aserciones sobre `en_cola`.

**Frontend nuevos**

- `src/app/procesamiento/page.tsx`
- `src/components/procesamiento/PantallaProcesamiento.tsx`
- `src/components/procesamiento/FormularioProcesar.tsx`: perfil y opciones. Ahora lo comparten Análisis y la pantalla de procesamiento.
- `src/lib/procesamiento/pantalla.ts`

**Frontend modificados**

- `src/lib/api/produccion.ts`: tipo `en_cola?`.
- `src/lib/analisis/resumen.ts`: `enCola` por etapa; una opcional fallida ya no invalida el análisis.
- `src/components/analisis/PanelAnalisis.tsx`: usa `FormularioProcesar`, abre la pantalla al iniciar y enlaza "Ver el procesamiento en vivo".
- `src/components/produccion/ResumenProyecto.tsx`: "Ver procesamiento" en los videos con trabajo en curso y paso a la pantalla al procesar un video.
- `src/components/comun/VistaModulo.tsx`, `src/components/comun/SelectorVideo.tsx`: soportan el módulo `procesamiento`.
- `src/components/Cabecera.tsx`, `src/lib/navegacion/ruta.ts`: entrada de menú y migas.
- `src/app/globals.css`: bloque nuevo al final.

**Prueba**

- `validaciones/pantalla_procesamiento/validar_interfaz.mjs` y `resultados_interfaz.json`.

## 4. Pruebas

| Prueba | Tipo | Resultado |
|---|---|---|
| Backend: `test_produccion`, `test_exportacion`, `test_paquetes`, `test_biblioteca`, `test_analisis_api`, `test_analisis_trabajos` | sintéticas (pytest) | 88 pasan |
| `tsc --noEmit`, `eslint src`, `next build` | estáticas | sin errores; la ruta `/procesamiento` existe |
| Pantalla con Chrome headless por DevTools | ver detalle | 37 de 37 pasan |
| Trabajo real del usuario (video 13, 99 min) en la base principal, solo lectura | real | la pantalla coincide con la API (detalle abajo) |

**Pruebas REALES.** Se usó un fragmento de 8 min de Warzone3.mp4 en una carpeta aislada con su propia base. Se lanzó un análisis completo desde Análisis con el botón real:

- Al iniciar se abre la pantalla de procesamiento.
- Se observaron "En cola" y "En proceso" reales en cada etapa.
- En las 26 muestras, el estado y el porcentaje de cada etapa coinciden con las respuestas que recibió la propia página. No hubo ningún porcentaje que el backend no informara.
- Tras actualizar el navegador a mitad del proceso, el estado se recupera.
- Volver por el menú lateral desde la Biblioteca recupera el mismo video en curso.
- El tiempo transcurrido avanza con el reloj.
- La finalización muestra 2 candidatos detectados y 0 recomendados, igual que el backend, con enlaces a Análisis y Biblioteca.
- Error real de una etapa opcional: la transcripción dio "No se detectó voz en el intervalo". Se muestra con su motivo y el análisis queda "Completado con avisos".
- Estados vacíos: sin videos, y video sin procesar con opcionales "No solicitada" y sin barras.
- Responsive a 1920, 1366, 1024 y 390 px sin desbordamiento horizontal.
- Análisis, Exportación, Biblioteca, Proyecto y Revisión siguen cargando.
- Sin excepciones en la consola ni respuestas HTTP 400 o superiores.

Sobre el video 13 de usted: la pantalla mostró "Contexto visual · 70 %" con barra, "Transcripción: En cola" y el tiempo transcurrido avanzando, igual que la API.

**Pruebas SIMULADAS** (respuestas de la API alteradas en el navegador; no son fallos reales):

- Error en una etapa obligatoria: muestra la etapa y el motivo, no reintenta nada solo, y "Reintentar" hace una sola petición al endpoint existente.
- Etapa en proceso con progreso 0: barra indeterminada sin cifra.
- Corte de conexión: aviso de que el trabajo sigue en el servidor. Al volver la conexión, el aviso desaparece y el estado se recupera.

## 5. Incidencia durante la prueba

Para la prueba aislada detuve dos veces el backend de la base principal. En ese momento usted tenía un análisis real en curso (proyecto 7, video 13 "Campeando en Warzone"). El trabajo de contexto visual, el número 31, se interrumpió y la cola lo recuperó solo. Terminó bien en el tercer intento (`completado`, 100 %, 20:31 UTC). La transcripción, el trabajo 32, empezó justo después y se estaba ejecutando al cerrar este informe.

El límite es 3 intentos, así que fue al límite. No reinicié el backend después de detectarlo. El costo para usted fue el tiempo repetido del contexto visual.

## 6. Limitaciones (NO VERIFICADO)

- **Capturas:** no se tomaron, porque las hace Jose a mano.
- **Detección de candidatos:** no tiene porcentaje en el backend. Siempre muestra la barra indeterminada mientras se ejecuta.
- **Tiempo transcurrido:** se cuenta desde que se pidió el procesamiento e incluye la espera en la cola. No hay una hora de inicio real por etapa en la API.
- **Fallo de una etapa obligatoria:** solo se probó simulado. No hubo un fallo real de audio, video o candidatos.
- **Contenido del reintento:** no se probó con un trabajo realmente fallido. Usa el mismo endpoint que ya tenía sus pruebas.
- **Consultas con la pestaña oculta:** el aviso de visibilidad pausa las consultas, pero no se midió el número de peticiones en una sesión larga.
- **Escalado de la espera:** el escalado ante fallos se probó con un corte simulado. Con un backend caído de verdad, la API del proxy responde error y se aplica el mismo camino, pero no se probó.
