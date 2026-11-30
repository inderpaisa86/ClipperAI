# ClipperAI: flujo de revisión de candidatos

**Fecha:** 2026-11-29
**Estado:** backend completo y probado. Frontend compilado, con typecheck y lint limpios, y probado por HTTP. **No se probó en un navegador.** Las pruebas visuales y de reproducción de audio/video quedan pendientes.
**Commits:** ninguno.

## 1. Qué se implementó

Una persona puede abrir los candidatos propuestos de un video, ver su puntuación y señales, reproducir el intervalo del video original, y marcarlo como aceptado o descartado con un comentario opcional. Cada decisión queda en un historial que no se puede modificar.

- Listado de candidatos propuestos por generación, con filtro por perfil (gaming o automático), por estado y orden por puntuación o por tiempo.
- Detalle de cada candidato: puntuación del evento, nivel, intervalo, núcleo del evento, señales activas, contribuciones principales y número de cambios de escena.
- Reproductor que salta al inicio del intervalo y se detiene al final. Atajos de teclado: A aceptar, D descartar, U volver a pendiente, J/K o flechas para moverse, R repetir el intervalo.
- Tras aceptar o descartar, la selección avanza al siguiente pendiente.
- Historial por candidato, con estado anterior, nuevo estado, comentario y fecha.
- Resumen por generación: pendientes, aceptados y descartados, con el total de rechazos estadísticos que no se revisan.

## 2. Diseño

**Trazabilidad.** Cada decisión apunta a un candidato, que pertenece a una generación. La generación no cambia al revisar: su huella lógica y su hash de archivo se verificaron antes y después.

**Sin duplicados ni inconsistencias.** Cada petición envía el estado que la persona vio (`estado_esperado`). Si otra pestaña cambió el candidato, o si se pulsa dos veces, el backend responde 409 y no registra nada. Un candidato ya en ese estado también responde 409.

**Solo propuestos.** Los rechazos no se revisan. Intentarlo responde 409.

**Historial inmutable.** Un trigger en SQLite impide modificar o borrar filas de `revisiones` con UPDATE. Al eliminar un video, sus revisiones se borran con sus candidatos, como el resto de datos derivados.

## 3. Migración

**`0008_revisiones.sql`** (nueva):
- Tabla `revisiones`: id, candidato, decisión, estado anterior, comentario (1 a 500 caracteres), fecha. Las restricciones impiden una decisión igual al estado anterior.
- Índice por candidato y orden.
- Trigger `revisiones_inmutables`.

No se modificó la 0007. El estado vigente sigue en `candidatos.estado_revision`, columna que ya existía, así que no se duplica información.

Las pruebas de migración se actualizaron de versión 7 a 8. La prueba `test_la_migracion_0008_conserva_las_generaciones_existentes` aplica 0008 sobre una base con 0007 y comprueba que las generaciones siguen iguales.

## 4. Archivos

**Backend**
- `app/db/migraciones/0008_revisiones.sql` (nuevo)
- `app/modules/candidates/revision.py` (nuevo): lógica de decisión e historial.
- `app/modules/candidates/repository.py`: consultas de estado y revisiones.
- `app/modules/candidates/service.py`: serialización compartida de candidatos y resumen de revisión por generación.
- `app/modules/candidates/router.py`: `POST /candidatos/{id}/revisiones` y `GET /candidatos/{id}/revisiones`.
- Pruebas: `tests/test_candidates_revision.py` (nuevo, 15 pruebas) y versiones de migración actualizadas en 7 archivos.

**Frontend**
- `src/app/proyectos/[id]/videos/[videoId]/revision/page.tsx` (nueva ruta).
- `src/components/revision/PanelRevision.tsx` (nuevo): interfaz.
- `src/components/revision/revision.ts` (nuevo): funciones puras de orden, formato y selección.
- `src/lib/api/revision.ts` (nuevo) y `src/lib/api/tipos.ts`: cliente y tipos.
- `src/lib/api/videos.ts`: `obtenerVideo`.
- `src/lib/proxy/destinos.ts`: rutas nuevas en la lista blanca del proxy: generaciones, candidatos propuestos o rechazados, y revisiones.
- `src/components/videos/DetalleVideo.tsx`: enlace "Revisar candidatos" y mensaje de borrado que menciona revisiones.
- `src/app/globals.css`: estilos de la pantalla.

**Documentación**: `docs/decisiones.md` (D-077 pendiente de registrar; ver pendientes).

## 5. Pruebas ejecutadas

| Prueba | Resultado |
|---|---|
| Suite backend completa | **570 pasaron, 2 omitidas, 0 fallaron** (las mismas 2 de antes: rama POSIX y enlaces simbólicos sin privilegios) |
| `npm run typecheck` (frontend) | Pasa |
| `npm run lint` (frontend) | Pasa, sin advertencias |
| `npm run build` (frontend) | Compila. Genera la ruta `/proyectos/[id]/videos/[videoId]/revision` |
| Pruebas de revisión con la API (`test_candidates_revision.py`) | 15 pasan: listado, aceptar y descartar, comentario opcional, historial en orden, doble envío y estado desactualizado (409), candidato inexistente (404), rechazos no revisables (409), datos inválidos (422), persistencia tras reiniciar la aplicación, generación sin cambios, historial inmutable, borrado en cascada |
| Prueba por HTTP sobre la base de la medición de Warzone (copia en `data/mediciones/warzone_completo/revision_prueba/`) | Ver sección 6 |
| Funciones puras del frontend (orden, siguiente pendiente, formato de tiempo, contribuciones) | Verificadas con Node sobre `revision.ts`: orden por puntuación y por tiempo, salto al siguiente pendiente con vuelta, formato `mm:ss` y `h:mm:ss`, dos contribuciones principales |

## 6. Prueba por HTTP con el video real

Se arrancó el backend sobre una copia de la base de la medición y el frontend de producción en el puerto 3100. Las llamadas pasaron por el proxy de Next.js, con los encabezados del navegador.

| Caso | Resultado |
|---|---|
| Listado de generaciones del video | 200, dos generaciones (`gaming`, `automatico`) |
| Candidatos propuestos de la generación 1 | 200, 10 candidatos, todos `pendiente` al inicio |
| Aceptar el candidato 1 con comentario | 201 |
| Repetir la misma petición con estado `pendiente` | 409: "El candidato cambió desde que lo vio: ahora está 'aceptado'" |
| Aceptar de nuevo con estado `aceptado` | 409: "El candidato ya está 'aceptado'" |
| Candidato 999999 | 404 |
| Descartar el candidato 2 y luego deshacerlo | 201 y 201; historial con dos entradas en orden |
| Historial del candidato 1 | Una entrada: `pendiente → aceptado` con su comentario |
| Resumen de la generación 1 tras las pruebas | `pendiente: 9, aceptado: 1, descartado: 0` |
| POST sin cabecera `Origin` | 403 |
| Revisar un rechazo | 409 |
| Página `/proyectos/1/videos/1/revision` | 200 |
| Página con id de video no numérico | 404 |
| Rango de reproducción del video (206 con `Range`) | 206, `video/mp4` |

Estas pruebas se hicieron con llamadas directas al servidor, no con un navegador.

## 7. Limitaciones

1. **No se verificó la interfaz en un navegador.** El reproductor, el salto al inicio del intervalo, el atajo de teclado y el diseño visual no se han visto en pantalla. Hay que probarlos antes de dar la etapa por cerrada.
2. **La reproducción se detiene al final del intervalo.** Si la persona avanza el video con el cursor, la reproducción sigue sin pararse en el final. Es la única forma de salir del intervalo que hay; la alternativa sería reiniciar el reproductor.
3. **Un candidato cambiado desde otra pestaña** no se actualiza solo en la pantalla. La pantalla lo muestra como estaba hasta la siguiente acción, y entonces recibe el 409 y recarga el estado.
4. **Los rechazos solo se ven como resumen y en una muestra de 5 por motivo.** No se pueden revisar individualmente (D-076).
5. **La revisión no usa la confirmación del backend** para el borrado de video (D-075). Un cliente local con el token puede borrar un video con sus revisiones.
6. **Solo se probó con una generación de un video.** No se probaron videos sin candidatos ni generaciones con todos los candidatos revisados.
7. **Sin paginación.** Con cientos de candidatos la lista se desplaza dentro de su contenedor, pero no está probado con esa cantidad.

## 8. Instrucciones para probar

1. Arrancar el backend: `scripts\arrancar_windows.ps1` desde la raíz del proyecto (o `uv run` dentro de `backend`).
2. Abrir `http://127.0.0.1:3000`, ir a un proyecto y seleccionar un video que tenga generaciones (en la medición, el video `Warzone.mp4` del proyecto de prueba).
3. Pulsar **Revisar candidatos**.
4. Elegir perfil y generación. Comprobar que la lista muestra puntuación y estado.
5. Pulsar un candidato: el reproductor debe ir a su inicio y detenerse al final. Probar R para repetir.
6. Pulsar A para aceptar, D para descartar, U para deshacer. Comprobar que avanza al siguiente pendiente.
7. Escribir un comentario, aceptar, y revisar el historial.
8. Recargar la página: las decisiones deben seguir.

## 9. Pendientes

1. **Prueba en navegador** de los puntos 4 a 8 de la sección anterior.
2. **Registrar D-077** en `docs/decisiones.md` con los cambios de esta etapa (la decisión existe en el código, pero el registro no está escrito todavía).
3. **Limpiar datos de prueba** de `data/mediciones/warzone_completo/revision_prueba/` (copia de la base, fuera de Git) cuando ya no se necesite.
4. **Commit** lo hace la persona. Los archivos nuevos y modificados están listados en la sección 4.
5. **Exportación MP4 y textos de publicación**, siguiente etapa del MVP.

## 10. Validación en navegador: estado (2026-11-29)

**Resultado: la validación en navegador no se ha ejecutado.** Todas las comprobaciones visuales (puntos 1 a 12 de la petición) siguen pendientes. Lo que sigue es lo que se ha podido preparar y lo que bloquea la prueba.

### 10.1 Preparación

- Copia limpia de la base de medición de Warzone en `data/mediciones/warzone_completo/validacion_navegador/datos` (la de `corrida1` sin revisiones previas). La base de desarrollo `data/clipperai.db` no se ha tocado.
- Backend en `127.0.0.1:8000` apuntando a esa copia (`CLIPPERAI_DATA_DIR`).
- Frontend de desarrollo en `127.0.0.1:3000` con la misma variable, para que el proxy lea el token de esa copia. Responde 200 en la página de revisión y `/api/backend/salud` devuelve `estado: ok`.
- Este frontend sustituyó al que ya estaba en el puerto 3000 antes de esta etapa. Hay que volver a arrancarlo con la configuración normal cuando termine la prueba.

### 10.2 Bloqueo

La herramienta de navegador del agente solo abre orígenes de loopback que el usuario haya añadido en **Ajustes → Navegador → Orígenes de vista previa local**. `http://127.0.0.1:3000` no está en esa lista, así que la navegación se rechaza. No se usó Playwright ni un Edge lanzado por script para saltarse esa restricción: Playwright no está instalado y no se instaló sin autorización.

Para desbloquearlo, el usuario puede hacer una de estas dos cosas:
- Abrir el panel Vista previa de la conversación y pulsar **Allow** en el origen `http://127.0.0.1:3000`. Ese mismo clic autoriza el origen también para la herramienta de navegador.
- Añadir `127.0.0.1:3000` manualmente en Ajustes → Navegador → Orígenes de vista previa local.

### 10.3 Defecto conocido: reproductor al avanzar manualmente

Se analizó por lectura de código (`PanelRevision.tsx`, función `alAvanzarTiempo`). **No se ha reproducido en navegador.**

Comportamiento actual: en cada evento `timeupdate` del `<video>`, si `currentTime >= fin_ms / 1000`, se llama a `pause()`. Consecuencias esperadas:
1. Si el usuario busca un punto posterior al final del intervalo y pulsa play, el siguiente `timeupdate` pausa la reproducción. Puede que ni llegue a verse el fotograma inicial de esa zona.
2. Si el usuario quiere ver el video después del intervalo, no puede reproducirlo de forma continua: se pausa cada vez, aunque el texto de la interfaz diga que puede moverse libremente.
3. Entre dos eventos `timeupdate` puede pasar hasta un cuarto de segundo de reproducción por encima del final.

Esto contradice el texto de la interfaz ("Puede moverse libremente por el video") y la limitación 2 del informe.

**Solución propuesta (sin aplicar):** pausar solo cuando la reproducción cruza el final del intervalo *durante una reproducción iniciada en el intervalo*. Para eso, al empezar a reproducir un candidato se marca un flag `enIntervalo = true`. En `timeupdate`, si `enIntervalo` y `currentTime >= fin`, se pausa y se pone `enIntervalo = false`. Un salto manual fuera del intervalo borra el flag, de modo que la reproducción libre no se pausa. Hay que confirmarlo en navegador antes de aplicarlo.

### 10.4 Pendientes para cerrar la etapa

1. Desbloquear el origen (ver 10.2) y avisar al agente.
2. Ejecutar los puntos 1 a 12 de la petición, con capturas de la lista, el detalle y el reproductor.
3. Confirmar o descartar el defecto de 10.3 y, si se confirma, aplicar la solución propuesta y volver a probarla.
4. Restaurar el frontend en el puerto 3000 con la configuración habitual.
5. Borrar `data/mediciones/warzone_completo/validacion_navegador/` cuando ya no se necesite.

## 11. Resultados de la validación en navegador (2026-11-29, sesión 2)

Navegador: Chromium de Kiro, instalado desde Ajustes. Página: `http://127.0.0.1:3000/proyectos/1/videos/1/revision`, con la copia de validación de la medición de Warzone.

### 11.1 Comprobado en navegador

| Punto | Resultado |
|---|---|
| Carga de la página con datos reales | Correcta. Encabezado "Revisión de candidatos: Warzone.mp4", selector de perfil, selector de generación, estado y orden. |
| Lista de candidatos | 7 candidatos de la generación 2 (automatico), con intervalo, puntuación y estado. Visto en captura. |
| Texto de resumen de la generación | "7 pendientes, 0 aceptados, 0 descartados. 228 rechazos estadísticos no se revisan." Visto en captura. |
| Aceptar con comentario | Correcto. El candidato 6:27–6:50 pasó a "Aceptado" en la lista sin recargar. |
| Descartar con comentario | Correcto. El candidato 31:10–31:32 pasó a "Descartado". |
| Persistencia tras recargar | Correcta. Tras recargar, las dos decisiones siguen en la lista. |
| Datos guardados | Verificado por la API: candidato 26 aceptado con su comentario, candidato 27 descartado con su comentario, ambos con historial de una entrada. |

### 11.2 No comprobado o no concluyente

| Punto | Estado |
|---|---|
| Inicio del reproductor en 6:27 para cada intervalo | **No verificado.** La interfaz no muestra el tiempo del video en el texto del DOM y no pude leer el reproductor. Los controles nativos quedaban fuera de la captura. |
| Historial de revisiones en pantalla | **No verificado en pantalla.** El snapshot termina en el encabezado. Los datos del historial sí existen en la API. |
| Atajo de teclado J | **No concluyente.** Tras pulsar J, el snapshot no permitió confirmar qué candidato quedó seleccionado. Los estados de los botones no coinciden con lo esperado. Hay que repetirlo, quizá con una captura de la zona del detalle. |
| Defecto del reproductor al avanzar manualmente | **No reproducido.** Requiere controlar el tiempo del video y no lo hice. |
| Revisión consecutiva de varios candidatos | No probado. |
| Diseño en escritorio | Visto solo la parte superior en captura. Falta revisar el reproductor y el detalle. |
| Resto de la lista (perfil gaming, orden por tiempo, filtros de estado) | No probado. |

### 11.3 Defectos encontrados

Ninguno reproducido. Quedan dos observaciones no resueltas:
- El historial en pantalla no se ha visto (ver 11.2).
- El atajo J no se pudo confirmar (ver 11.2).

### 11.4 Incidencias de la herramienta

- La sesión del navegador se cerró una vez (`WebSocket connection closed`) y volvió a `about:blank`. Se recuperó con una nueva navegación.
- Una captura de región de 1×1 píxel fue un error mío; no afectó a la prueba.

### 11.5 Estado de la etapa

**Parcialmente validada.** Persistencia, aceptar, descartar, comentarios e historial en la API están verificados. Faltan el reproductor, el historial visual, el atajo de teclado, la revisión consecutiva y el diseño completo. No se ha aplicado ningún cambio de código en esta sesión.

### 11.6 Decisiones humanas registradas en la copia de validación (corrección)

La sección 11.2 y el informe del Inicio mencionaban decisiones "no reconocidas". Confirmado por el usuario: las siete decisiones siguientes son revisiones humanas del propio usuario. El historial es inmutable y no se modificó ningún registro.

| Candidato | Generación | Inicio | Decisión | Comentario |
|---|---|---|---|---|
| 26 | 2 (automatico) | 6:27 | Aceptado | Sí: "Momento claro, se entiende la acción" |
| 27 | 2 (automatico) | 31:10 | Descartado | Sí: "Solo hay una accion, poco aprovechable" |
| 28 | 2 (automatico) | 8:54 | Aceptado | No |
| 29 | 2 (automatico) | 1:09 | Aceptado | No |
| 30 | 2 (automatico) | 10:09 | Aceptado | No |
| 31 | 2 (automatico) | 26:56 | Descartado | No |
| 32 | 2 (automatico) | 25:34 | Aceptado | No |

Las siete son revisiones humanas confirmadas. Pueden usarse como etiquetas para evaluar el scoring. No se investigó su autoría.

Cómo se registraron: las decisiones 26 y 27 se hicieron desde el navegador de esta sesión. Las cinco siguientes (28 a 32) las registró el usuario; el medio exacto no se ha investigado.

Consecuencias para esta sección: 11.2 sigue siendo válido en lo que dice, pero "Estado de la etapa" debe leerse con estas siete decisiones incluidas.

### 11.7 Corrección posterior del reproductor

El defecto de la sección 10.3 fue corregido. Causa, regla y pruebas en informe_redisenio_frontend.md, sección 9. La comprobación en navegador sigue pendiente.
