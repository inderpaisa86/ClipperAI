# Inspección visual del editor de clips

Fecha: 2026-12-21. Candidato 4 de Warzone2 (proyecto 1, video 1), en `http://127.0.0.1:3000/proyectos/1/videos/1/editor?candidato=4`.

## Herramienta y entorno

- **Playwright no está disponible** en el proyecto ni en el entorno (no está en `frontend/node_modules`, ni en el entorno Python, ni en las instalaciones globales o en caché de npm). No se instaló nada.
- Se usó el Chrome ya instalado (`C:\Program Files\Google\Chrome\Application\chrome.exe`), en modo headless, controlado por el protocolo DevTools (CDP) desde `inspeccion_cdp.mjs` (Node con su WebSocket integrado). Es una herramienta equivalente, no Playwright. El script y los resultados crudos (`resultados_inspeccion.json`) están en esta carpeta.
- Aplicación real: backend en el puerto 8000 y `next start` (build de producción) en el 3000. Datos: copia aislada en `datos\clipperai.db` de esta carpeta. La base principal (`data\clipperai.db`) no se tocó. El video `Warzone2.mp4` se leyó sin modificarlo.
- **Estado del candidato 4.** En la copia anterior (`editor_w2`) el ajuste había quedado restaurado a los límites originales al terminar la demostración. Para reproducir el caso pedido se volvió a guardar en la copia de esta carpeta, mediante la API de la aplicación, el ajuste 34:17,0 a 34:30,0 (13,0 s; el original es 34:10,0 a 34:33,0, 23,0 s). Es el ajuste de versión 3 que muestra el editor.
- No se modificó ningún archivo de la aplicación. Los servidores de uso normal (base principal, `npm run dev`) se detuvieron para esta prueba y se volvieron a levantar al terminar.

## Capturas generadas (`capturas\`)

| Archivo | Resolución del viewport | Contenido |
|---|---|---|
| `01-editor-inicial.png` | 1920x1080, página completa (1905x2077) | Editor completo con reproductor, flujo de 8 pasos, línea de tiempo, controles, acciones, sugerencias y exportación. |
| `02-reproductor.png` | 1920x1080 | Reproductor con el video real reproduciéndose (icono de pausa, 34:22 / 1:29:10). |
| `03-recorte.png` | 1920x1080 | Asas movidas, tiempos 34:21,3 a 34:26,6 (5,3 s), "Cambios sin guardar" y aviso de zona protegida. |
| `04-vista-previa.png` | 1920x1080 | Vista previa en curso: cabezal dentro del intervalo y reproductor en 34:22. |
| `05-editor-resolucion-compacta.png` | 1366x768, página completa (1351x1929) | Editor completo en resolución compacta. |

Nota sobre las capturas de página completa: la barra lateral aparece cortada a la altura de la ventana (aprox. 1050 px en la 01 y 770 px en la 05). Es un efecto de la captura (la barra es fija a la ventana), no un defecto de la pantalla.

## Acciones realmente ejecutadas

1. Navegación a la ruta del editor y espera de la carga del título, el video y las dos asas.
2. `video.play()` (con la política de reproducción automática desactivada en Chrome). Pasados 4 s, la posición avanzó de 34:17,0 a 34:20,9 (+3,94 s), sin pausa y sin error de medios.
3. Arrastre real con el ratón del asa de inicio (+60 px): 34:17,0 a 34:21,2.
4. Arrastre real del asa de final (-50 px): 34:30,0 a 34:26,5.
5. Clic en el botón "+0,1 s" del inicio: 34:21,2 a 34:21,3.
6. Foco en el asa de final y tecla Flecha derecha: 34:26,5 a 34:26,6.
7. Clic en "Previsualizar fragmento" con el borrador 34:21,3 a 34:26,6; muestreo de la posición del video cada 0,4 s hasta que se detuvo.
8. Cambio a 1366x768, recarga y medición de desbordes y solapes entre botones, asas y video.

No se pulsó Guardar, Restaurar, Exportar ni "Preparar títulos y textos", para no modificar datos en una tarea de solo inspección.

## Elementos que funcionan

- La ruta carga sin pantalla de error. Título "Editor de clip: Warzone2.mp4". El flujo de 8 pasos se muestra con datos reales: 30 candidatos, 6 aceptados, 1 clip editado, 6 de 6 con texto y exportados, y un ZIP generado.
- Los tiempos iniciales son 34:17,0, 34:30,0 y 13,0 s, y coinciden con el ajuste guardado (versión 3). También se muestra el original (34:10,0 a 34:33,0, 23,0 s).
- El video real carga (metadatos, duración 1:29:10) y se reproduce. El editor lo posiciona en el inicio del ajuste (34:17).
- Las dos asas responden al arrastre con el ratón, al botón de precisión y al teclado. Los tiempos del panel y los valores de accesibilidad (`aria-valuenow` y `aria-valuetext`) se actualizan igual.
- Aparecen "Cambios sin guardar" y se habilita "Guardar ajuste" al modificar el borrador.
- Aviso al recortar dentro de la zona protegida: "El recorte deja fuera parte de los segundos clave del evento".
- La vista previa respeta los límites. Con el borrador 2.061.300 a 2.066.600 ms, el video empezó en 2.061.907 ms (la primera muestra se tomó unos 0,6 s después del clic) y se detuvo con el video en pausa exactamente en 2.066.600 ms. La posición mínima fue 2.061.907 ms y la máxima 2.066.600 ms. Nunca salió del intervalo.
- Exportación: las filas Original y Vertical 9:16 muestran "Lista" con botón Descargar (límites actuales).
- Resolución 1366x768: sin desborde horizontal (el ancho del documento, 1351 px, cabe en la ventana descontando la barra de desplazamiento), sin elementos fuera de la ventana y sin solapes entre botones, asas y video.

## Elementos que presentan problemas

Ninguno impide usar el editor. Observaciones menores de maquetación (vistas en las capturas, no medidas por el script):

- **Poco espacio vertical entre bloques.** En `03-recorte.png` el aviso rojo de zona protegida queda pegado a la fila de botones de acción. En `05-editor-resolucion-compacta.png` esa fila de botones está pegada a las tarjetas de Inicio, Final y Duración.
- **"Guardar ajuste" deshabilitado se ve verde.** Con el botón deshabilitado, el verde atenuado sigue siendo vistoso (`01` y `05`); la diferencia con el estado habilitado (`03`) es solo de intensidad.
- **Franja de zona protegida casi invisible cuando no hay cambios.** En `01` y `05` la franja azul no se aprecia porque queda debajo de la selección naranja. Solo se distingue en `03` y `04`, donde la selección es más corta.

Observación de contenido, no de interfaz: el fragmento del candidato 4 muestra pantallas de carga y de selección de clase (menús), no acción de juego. Es un candidato de menor calidad y está fuera del alcance de esta inspección.

## Errores de consola y de red

- **JavaScript:** 0 excepciones (`Runtime.exceptionThrown`) y 0 mensajes `console.error` de la aplicación.
- **Consola:** 2 entradas `Failed to load resource ... 404` de `http://127.0.0.1:3000/favicon.ico`. La aplicación no define favicon. No afecta al editor.
- **Red:** 2 respuestas HTTP 404 (las del favicon). 5 solicitudes `GET /api/backend/videos/1/stream` con `net::ERR_ABORTED` (cancelada por el navegador). Son las cancelaciones habituales del reproductor al saltar de posición y no impidieron la reproducción. Ninguna otra solicitud falló.

## Elementos que no pudieron comprobarse

- Playwright como herramienta (no existe en el entorno). Solo se usó Chrome por CDP.
- Guardar, restaurar y exportar desde la interfaz, y el panel de contenido: no se ejecutaron a propósito.
- Audio audible (el navegador headless no tiene salida de sonido). Solo se comprobó que el reproductor avanza sin error.
- Navegación solo con teclado (orden de tabulación, lectores de pantalla): solo se comprobó el foco y las flechas en el asa de final.
- Arrastre táctil, pantalla completa del reproductor y otros navegadores (Edge, Firefox, Safari).
- Resoluciones distintas de 1920x1080 y 1366x768.
- Las sugerencias de recorte con resultados (el candidato 4 no tiene ninguna para estos límites): solo se vio el mensaje "no sugieren ningún recorte".
