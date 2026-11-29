# ClipperAI: exportación de candidatos aceptados a MP4

**Fecha:** 2026-11-29
**Decisión de diseño:** D-078 en `docs/decisiones.md`.
**Estado:** implementado en backend y frontend. Pruebas automáticas, FFmpeg real y prueba por la interfaz en el navegador pasan. Quedan pendientes el diseño visual del formato vertical y el ZIP (sección 7).
**Commits:** ninguno.

## 1. Diseño técnico

**Flujo.** Un candidato aceptado se exporta en un formato. La solicitud crea una fila en `exportaciones` y un trabajo en la cola en la misma transacción. El worker ejecuta la tarea `exportar_candidato` en su proceso hijo, igual que el resto de análisis. La tarea marca la fila como `procesando`, genera el MP4 con FFmpeg, lo verifica con FFprobe, lo renombra y confirma la fila como `completado` en la misma transacción del segmento. Si el trabajo falla o se cancela, el gancho `al_terminar` deja la fila como `fallido` o `cancelado` con el motivo.

**Reutilización.** Se usan la cola de trabajos (`jobs`), el worker, `core/herramientas.py` para localizar FFmpeg, `modules/videos/ffprobe.py` para verificar, `RaizDatos` para las rutas y `candidates` para validar el candidato (función nueva `candidato_para_exportacion`, para no leer las tablas de candidatos desde otro módulo).

**Por qué re-codificar.** Copiar flujos sin re-codificar solo cortaría en keyframes, y el inicio no sería exacto. El coste es un archivo más pesado y más tiempo de proceso, que se acepta para cumplir el requisito de tiempos exactos.

**Seguridad.** FFmpeg y FFprobe se lanzan con listas de argumentos, sin shell. El proceso se mata si se cancela el trabajo o supera el límite (un múltiplo de la duración del clip, con mínimo de 10 minutos). La ruta del archivo se construye con IDs enteros, no con texto del cliente.

## 2. Archivos

**Backend**
- `app/db/migraciones/0009_exportaciones.sql` (nuevo): tabla `exportaciones` e índice único parcial por candidato y formato.
- `app/modules/exportacion/ffmpeg.py` (nuevo): comandos de recorte y formato vertical; ejecución con cancelación y límite.
- `app/modules/exportacion/repository.py` (nuevo)
- `app/modules/exportacion/service.py` (nuevo): solicitud (individual y lote), consulta, archivo, eliminación.
- `app/modules/exportacion/tarea.py` (nuevo): generación, verificación y gancho de cierre.
- `app/modules/exportacion/router.py` (nuevo)
- `app/modules/candidates/service.py`: `candidato_para_exportacion`.
- `app/modules/videos/service.py`: al eliminar un video, se comprueba que no haya exportación en curso y se borran sus clips.
- `app/composicion.py`: registro de la tarea.
- `app/main.py`: router nuevo.
- `tests/test_exportacion.py` (nuevo, 14 pruebas).
- Pruebas de versión de migración actualizadas de 8 a 9 en 7 archivos.

**Frontend**
- `src/app/proyectos/[id]/videos/[videoId]/exportacion/page.tsx` (nuevo)
- `src/components/exportacion/PanelExportacion.tsx` (nuevo)
- `src/lib/exportacion/estado.ts` (nuevo): funciones puras de estado y formato.
- `src/lib/api/exportacion.ts` (nuevo) y `src/lib/api/tipos.ts`: cliente y tipos.
- `src/lib/proxy/destinos.ts`: cinco rutas nuevas en la lista blanca, la de descarga con tipo `video/mp4`.
- `src/components/videos/DetalleVideo.tsx`: enlace "Exportar clips".

## 3. Migración

`0009_exportaciones.sql` añade la tabla `exportaciones` (formato restringido a `original` o `vertical_9_16`, estados restringidos, restricción que exige archivo, hash y tamaño cuando está completada) y el índice único parcial `idx_exportaciones_activa`. No modifica ninguna tabla existente. La versión de la base pasa de 8 a 9. La migración 0007 no se tocó.

## 4. Funcionalidades

| Requisito | Estado |
|---|---|
| Mostrar candidatos aceptados disponibles | Sí: tabla con perfil, intervalo, puntuación y estado de exportación para el formato elegido |
| Exportar un candidato | Sí: botón "Exportar" por fila |
| Exportar varios | Sí: casillas y botón "Exportar seleccionados"; el lote se valida entero antes de crear nada |
| Tiempos exactos del candidato | Sí, con prueba de duración y de fotograma (sección 5) |
| No modificar el original | Sí, con prueba de hash antes y después |
| Carpeta persistente en el proyecto | Sí: `data/exportaciones/<proyecto>/<video>/<generación>/` |
| Estado y errores visibles | Sí: estados en cola, procesando, lista, fallida y cancelada, con motivo |
| Localizar y descargar | Sí: botón "Descargar" por fila y en el historial |
| Relación MP4 → candidato, generación, video, proyecto | Sí: la fila guarda todos los IDs; la API los devuelve |
| Evitar duplicados | Sí: índice único parcial; pedir lo mismo devuelve la existente |
| Formato original | Sí |
| Formato vertical 9:16 | Sí, con video centrado sobre fondo desenfocado |
| Actualización del estado en pantalla | Sí: consulta cada 2 s mientras haya algo en curso |

## 5. Pruebas

**Automáticas (backend).** Suite completa: **584 pasaron, 2 omitidas, 0 fallidas** (las dos omitidas de siempre). De ellas, 14 son nuevas en `test_exportacion.py`, que ejecutan FFmpeg y FFprobe reales sobre un video sintético de 120 s:
- Recorte original: duración dentro de 0,25 s del candidato, resolución y FPS de la fuente, audio AAC, hash del archivo igual al registrado, original sin cambios.
- Vertical: 1080x1920, duración correcta.
- Original y vertical del mismo candidato son exportaciones distintas.
- Pedir dos veces devuelve la existente y no crea trabajo.
- Lote con duplicados: uno solo; lote con un candidato no aceptado: 409 y ninguna fila creada.
- Candidato rechazado, formato no admitido, candidato inexistente, lote vacío: códigos correctos.
- Fallo al leer el original: la exportación queda `fallido` con motivo; se puede reintentar; no queda ningún `.tmp` ni `.mp4`.
- Persistencia: la exportación se lee tras cerrar y reabrir la conexión; la descarga devuelve `video/mp4`, el hash coincide y el contenedor es MP4.
- Eliminar el video borra sus clips y no toca el original; no se puede eliminar con una exportación en curso.

**Prueba con el video real de Warzone (copia de validación).** Se pidieron cuatro exportaciones originales y dos verticales en la cola real. Todas completaron.

| Candidato (inicio) | Formato | Duración candidato | Duración clip | Resolución | Peso |
|---|---|---|---|---|---|
| 6:27 | Original | 23 s | 23 s | 1280x720, 30 FPS | 7,8 MB |
| 8:54 | Vertical 9:16 | 30 s | 30 s | 1080x1920, 30 FPS | 20,0 MB |
| 1:09 | Vertical 9:16 | 20 s | 20 s | 1080x1920, 30 FPS | 14,6 MB |
| 25:34 | Original | 22 s | 22 s | 1280x720 | completado en la interfaz |
| 1:09 | Original | 20 s | 20 s | 1280x720 | completado en lote |
| 10:09 | Original | 21 s | 21 s | 1280x720 | completado en lote |

FFprobe confirma H.264 y AAC en todos los archivos. La descarga por el proxy responde `200 video/mp4` y el tamaño coincide con el archivo.

**Precisión del inicio.** Se comparó el primer fotograma del clip 6:27 (387,0 s) con fotogramas del original en tiempos cercanos, con PSNR:

| Tiempo del original | PSNR con el primer fotograma del clip |
|---|---|
| 386,500 s | 12,5 dB |
| 386,967 s y 387,000 s | 42,4 dB (mismo fotograma para FFmpeg) |
| 387,033 s | 18,5 dB |
| 387,500 s | 11,4 dB |

El fotograma de inicio coincide con 387,0 s. La precisión es de un fotograma (unos 33 ms a 30 FPS). Un PSNR de 42 dB es compatible con una re-codificación.

**Interfaz en el navegador.** Página `/proyectos/1/videos/1/exportacion`:
- Carga los 5 candidatos aceptados (todos de la generación automático, la única con aceptados) y los clips ya completados con su botón Descargar.
- "Exportar" de 25:34 pasa a deshabilitado mientras está en curso y se convierte en "Descargar" sin recargar la página (consulta cada 2 s).
- Selección de dos candidatos y "Exportar seleccionados (2)": se crean dos exportaciones originales nuevas, que completan.
- Validación del formato vertical y del original: las dimensiones coinciden con lo esperado (sección anterior).

**Build y tipos.** `npm run typecheck`, `npm run lint` y `npm run build` pasan. Las funciones de estado se probaron con Node.

## 6. Limitaciones

1. **El formato vertical no se ha revisado visualmente.** Las dimensiones son correctas, pero no he podido ver el resultado: la herramienta del navegador no reproduce video ni muestra la imagen de un clip, así que no sé si el encuadre o el desenfoque quedan bien.
2. **Un 720p se agranda a 1080 de ancho en vertical.** Es una consecuencia del formato, no un defecto, pero se pierde nitidez.
3. **No hay cancelación de una exportación desde la interfaz.** El backend sí la soporta para trabajos en curso; no hay botón.
4. **Un fallo a mitad de escritura puede dejar un `.tmp`.** Si el proceso muere mientras FFmpeg escribe, el temporal queda en disco. No hay barrido en el arranque para estos archivos, al contrario que con las miniaturas y las características.
5. **Un solo worker y tiempos sin medir.** Los clips se generan uno a uno. No medí el tiempo de cada clip ni un lote grande de un video de una hora.
6. **Sin ZIP.** Cada clip se descarga por separado.
7. **Sin textos de publicación ni metadatos.** Es la siguiente etapa.
8. **El peso de los clips no se ha limitado.** Un clip original de 23 s ocupa 7,8 MB; no hay límite configurado.
9. **Solo se probó con un video de Warzone y un sintético.** No se probaron videos verticales de origen, sin audio ni de otras resoluciones.

## 7. Pendientes

1. Revisión visual del formato vertical en navegador, en cuanto sea posible: encuadre y desenfoque.
2. Barrido de temporales de exportación en el arranque.
3. Botón de cancelación en la interfaz.
4. Textos de publicación (título y descripción) por clip, siguiente etapa del MVP.
5. Decidir si se necesita un ZIP con todos los clips aceptados.
6. Medir el tiempo de exportación con un lote grande de un video de una hora.
