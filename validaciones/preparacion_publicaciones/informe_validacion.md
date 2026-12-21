# Validación final del panel de preparación de publicaciones (D-101)

**Fecha:** 2026-12-21. **Sin commits.** Sin dependencias nuevas (Chrome headless por DevTools desde Node; Playwright no instalado).

## Entorno de prueba

- **Datos:** copia de `data\warzone2_aislado\datos` en el scratch de la sesión (`w2_copia`). No se tocaron ni la base principal ni el entorno aislado original ni los videos.
- **Transcripción sintética:** en esa copia se añadió una transcripción de 120–150 s, con confianza alta, para el candidato 34. Warzone2 no tiene voz reconocida en los intervalos de los candidatos, y sin ella no había forma de probar la descarga de SRT ni el título desde el audio. Está marcada como sintética en `validar_panel.mjs`.
- **Servidores de prueba:**
  - Backend: `uvicorn` del `.venv` en el puerto 8000, con `CLIPPERAI_DATA_DIR` apuntando a la copia.
  - Frontend: `next start` (build de producción) en el puerto 3000.
- **Candidatos usados (Warzone2):**
  - 33, perfil gaming_exp1: original y vertical exportados, sin habla.
  - 34: original exportado, con la transcripción sintética.
- **Scripts:**
  - `validar_panel.mjs`: interfaz con ratón y teclado reales por CDP, mediciones responsive y descargas.
  - `verificar_zip.py`: solo lee el ZIP, la base de la copia y las exportaciones en disco.
- **Logs:** `logs\suite_stdout.txt`, `logs\validacion_visual.txt`, `logs\verificacion_zip.txt` y `logs\next_build.txt`. Los resultados detallados están en `resultados_visuales.json`.

## 1. Suite completa de backend

- Ejecutada después de todos los cambios de backend: **762 pasan, 2 omitidas, 0 fallan** (265 s).
- Incluye:
  - Los 21 tests nuevos de `test_preparacion_publicacion.py`.
  - Los tests modificados por el filtro de repeticiones (`test_titulos.py` y `test_integracion_transcripcion.py`).
  - Los tests modificados por la nueva estructura del ZIP (`test_paquetes.py`).
- Después de la suite solo cambiaron archivos de frontend y scripts de validación. Ningún archivo del backend cambió.
- Las 2 advertencias son anteriores a esta tarea: un `UnicodeDecodeError` en un hilo que lee la salida de un subproceso en cp1252. No se ocultó ni se desactivó ninguna prueba.

**Frontend (código final):** `tsc --noEmit` 0 errores, `eslint src` 0 errores y `next build` (Turbopack, carpeta real) correcto.

## 2. Backend en ejecución

- **Proceso anterior:** PID 15356, `uvicorn app.main:app --port 8000` del proyecto ClipperAI. El PID 7344 (`next dev` del frontend del proyecto) también se detuvo. No se detuvo ningún servicio ajeno.
- **Estado final:**
  - Backend principal en el puerto 8000, con la configuración por defecto (`data\clipperai.db`) y el código nuevo.
  - Tu `npm run dev` en el puerto 3000.
- **Base principal:**
  - Esquema 14, ya existente. No se crearon ni se ejecutaron migraciones nuevas.
  - Tiene 0 candidatos.
  - Solo se consultó en modo lectura.
- **Los cuatro endpoints nuevos, a través del proxy:**

| Endpoint | Copia Warzone2 | Base principal (0 candidatos) |
|---|---|---|
| `GET candidatos/{id}/preparacion` | 200 JSON | 404 «El candidato no existe.» |
| `GET candidatos/{id}/subtitulos` | 200 (33: no disponible; 34: disponible) | 404 de dominio |
| `GET candidatos/{id}/subtitulos/archivo` | 34: 200 `application/x-subrip` y `attachment`; 33: 404 «Este clip no tiene subtítulos utilizables.» | 404 de dominio |
| `POST candidatos/{id}/contenido/versiones/{n}/restaurar` | 201 al restaurar; 404 si la versión no existe | 404 de dominio |

En la base principal, el 404 viene de la lógica del servicio, no de una ruta inexistente: eso confirma que el proceso carga el código nuevo.

## 3. Pruebas funcionales en el navegador (52/52)

Todas las acciones se hicieron con clics y pulsaciones de teclado reales. Cada guardado se comprobó leyendo el backend después de la acción, no solo mirando la pantalla.

**General**
- Título y descripción coinciden con la versión vigente guardada.
- Contadores `n / 120`, `n / 2000` y `n / 500`. Al escribir " - editado", el contador sube a la longitud exacta.
- Al abrir aparece "Todo guardado" y Guardar está deshabilitado. Al editar aparece "Cambios sin guardar".
- "Descartar cambios" devuelve el valor guardado.
- "Guardar como nueva versión" crea una versión `manual` con el título escrito, comprobado en la API.

**TikTok**
- Muestra el texto y los hashtags propios, con contador de etiquetas (`2 / 5`).
- La edición se guarda en el backend sin perder el título general.

**YouTube Shorts**
- Muestra título, descripción y hashtags.
- La edición se guarda y no borra la edición de TikTok.

**Instagram Reels**
- Muestra un texto distinto al de TikTok. Se editó y se guardó.

**Persistencia**
- Tras recargar la página, los tres textos editados siguen ahí.

**Subtítulos**
- Candidato 33: muestra "No disponibles" con el motivo "La transcripción no tiene palabras en el intervalo del clip." y no ofrece enlace de descarga.
- Candidato 34: muestra "Disponibles", con la cobertura y el número de bloques.
- "Descargar SRT" guarda `clip-candidato34.srt` desde Chrome. El primer bloque empieza en `00:00:01,000`: el clip arranca en 122,0 s y la primera palabra está en 123,0 s.

**Resumen**
- Muestra intervalo, duración y título. Los 9 recursos coinciden con `preparacion` del backend.
- El estado "Listo para el paquete" es correcto.
- Las exportaciones original y vertical aparecen como "Exportado".

**Versiones**
- Lista el historial completo. Todas las versiones ofrecen restaurar menos la vigente.
- Al restaurar la versión 1:
  - Se crea una versión nueva con `restaurada_de = 1`.
  - Todas las versiones anteriores siguen con el mismo título y la misma fecha.
  - La interfaz muestra la versión nueva como vigente.

**Regenerar con transcripción fiable (candidato 34)**
- El título sale del audio: «¿Dónde está el resto del equipo ahora mismo?», con fuente `transcripcion`.
- Reels cita la frase con otra redacción («Se oye: …»).

**Paquete desde la interfaz**
- "Crear paquete ZIP" en la pantalla de exportación genera el paquete, y "Descargar último ZIP" lo descarga con Chrome.

**Consola y red**
- 0 excepciones.
- El único error es un 404 de `/favicon.ico`, ajeno a este módulo.

## 4. Responsive (1920x1080 y 1366x768, las 7 pestañas)

Se midió en el DOM real en cada pestaña:
- Sin desbordamiento horizontal: `scrollWidth` 1905 de 1920 y 1351 de 1366.
- 0 solapes entre botones, campos y pestañas, y ningún control fuera de la pantalla.
- Las pestañas caben en una sola fila.
- No hay texto de menos de 12 px, y ningún campo tiene fuente menor de 14 px ni fondo claro.
- El botón "Guardar como nueva versión" es visible y cabe en la pantalla.

**Resultado:** 14 de 14 combinaciones OK. Revisé las capturas a mano, y así encontré el defecto de los campos que se describe abajo.

## 5. Prueba del ZIP real de Warzone2 (54/54)

ZIP descargado desde la interfaz: `descargas\ClipperAI_Warzone2_aislado_2026-12-21_1332.zip`, 117,6 MB, 41 entradas.

- `testzip` sin errores. No hay nombres duplicados ni rutas absolutas o con `..`.
- Están los 6 clips, cada uno con:
  - Tres archivos `publicacion/clip_NN_<red>.txt`, enlazados en su JSON.
  - `metadatos/clip_NN.json`, con los límites iguales a los límites vigentes de la base.
- Hay `README.txt`, que describe las carpetas, e `indice_general.txt`.
- Hay 8 MP4. En cada uno, el SHA-256 coincide en cuatro sitios: dentro del ZIP, en el JSON, en la base y en el archivo exportado en disco.
- `ffprobe` lee los 8 MP4:
  - Original 1280x720 y vertical 1080x1920.
  - Duración igual a la del clip, con menos de 1,5 s de diferencia.
- SRT:
  - `subtitulos/clip_02.srt` está presente para el candidato 34 y es válido.
  - Los otros 5 clips no tienen SRT, porque no hay transcripción utilizable.
  - El índice dice «Subtítulos: 1 de 6 clips.»
- No se modificó ningún archivo original. Los MP4 se extrajeron de uno en uno a un temporal del scratch y se borraron.

## 6. Capturas (`capturas\`, Chrome real)

**Obligatorias:**
- `01-panel-general.png`
- `02-tiktok.png`
- `03-youtube-shorts.png`
- `04-instagram-reels.png`
- `05-subtitulos.png`
- `06-resumen.png`
- `07-versiones.png`
- `08-panel-1366x768.png`

**Adicionales:**
- `01b-general-con-cambios.png`: indicador de cambios sin guardar.
- `04b-reels-con-transcripcion.png`
- `05b-subtitulos-disponibles.png`
- `07b-versiones-tras-restaurar.png`
- `09-exportacion-paquete.png`

## 7. Problemas encontrados

1. **Defecto visual en los campos (corregido).** Los `input` de título y hashtags salían con fondo blanco y la fuente pequeña del navegador. Los `textarea` sí seguían el tema oscuro. La causa: el estilo global del proyecto solo se aplica a `input[type="text"]`, y los campos del panel no declaraban `type`. Mi primera medición automática no lo detectó porque solo revisaba nodos de texto, no el valor de los campos. Lo vi al revisar las capturas.
2. **Márgenes verticales excesivos (corregido).** Había mucho espacio entre los avisos y debajo del título del panel, porque los márgenes de los párrafos se sumaban al `gap` de la rejilla.
3. **Texto del paquete desactualizado (corregido).** La vista previa decía «(incluye indice_general.txt)» y la descripción no mencionaba los textos por plataforma, los metadatos ni el README.
4. **Gramática (corregido).** Aparecía «1 bloques de subtítulo».
5. **`next dev` en bucle durante la prueba.** Recompilaba sin parar ("Compiled in Xms") y el editor no pasaba de "Cargando el editor". La validación se hizo con el build de producción, donde el editor carga en 1 s. No investigué la causa, porque queda fuera del alcance de este módulo.
6. **Errores de mis propios scripts, no del producto.**
   - Esperaba que el SRT empezara en `00:00:00`, cuando lo correcto es `00:00:01`.
   - Detectaba las descargas por nombre de archivo, y Chrome reemplaza el archivo si el nombre se repite. Cambié la detección a fecha de modificación.
   - Tenía regex con escapes mal puestos.
7. **Historial inflado en la copia.** Ejecuté el script varias veces, y cada pasada crea versiones nuevas, así que el candidato 33 de la copia tiene 47 versiones. Por eso `07-versiones.png` es larga. Solo afecta a la copia del scratch.

## 8. Correcciones realizadas (solo frontend)

- `PanelContenido.tsx`:
  - `type="text"` en los 4 campos `input`.
  - Singular o plural de "bloque".
- `globals.css`: márgenes a 0 para `p`, `h3` y `h4` dentro de `.panel-publicacion`.
- `PaquetePublicacion.tsx`: textos de la descripción y del total de archivos.

No cambiaron el scoring, los detectores, los perfiles, la lógica de exportación ni el esquema.

## 9. Pendientes

- La edición manual de subtítulos sigue fuera de esta etapa.
- **Sin verificar con audio real:** el SRT y el título desde el audio. En Warzone2 no hay voz reconocida en los intervalos de los candidatos, así que se probaron con una transcripción sintética en la copia. Hace falta un video con habla para comprobarlos con datos reales.
- Revisar por qué `next dev` recompila en bucle en el editor. Afecta al modo de desarrollo, no al build de producción.
- `favicon.ico` da 404. Es menor y ajeno a este módulo.

## Criterio de finalización

En la copia de Warzone2 se comprobó desde la interfaz, con ratón y teclado, este recorrido:

1. Abrir un candidato real y su panel de preparación.
2. Editar y guardar los textos de TikTok, Shorts y Reels, y comprobar que siguen ahí al recargar.
3. Guardar y restaurar versiones sin perder el historial.
4. Consultar el estado de los subtítulos y descargar el SRT.
5. Generar y descargar un paquete ZIP completo, verificado archivo por archivo.
