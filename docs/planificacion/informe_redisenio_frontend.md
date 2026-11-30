# ClipperAI: rediseño visual de Proyectos y Revisión

**Fecha:** 2026-11-29
**Alcance:** biblioteca de proyectos, videos dentro de un proyecto, pantalla de revisión e integración de la exportación. Sobre la base de la etapa anterior (barra lateral, layout e Inicio), que no se modificó.
**Estado:** implementado. Typecheck, lint y build pasan. Las acciones de revisión y exportación se comprobaron en el navegador. **El diseño visual no está validado**: no pude ver las pantallas, ni medir el layout, ni el aspecto de las miniaturas.
**Commits:** ninguno.

## 1. Biblioteca de proyectos

`/proyectos` pasa de una lista de texto a una rejilla de tarjetas (mínimo 260 px cada una).

Cada tarjeta muestra:
- Miniatura: un fotograma del análisis de video del primer video del proyecto que lo tenga, tomado hacia la mitad de su duración. Sin análisis, un marcador "Sin miniatura todavía".
- Estado del proyecto en la esquina de la miniatura: Analizado, Análisis pendiente, Sin videos o Sin datos.
- Nombre, número de videos, candidatos (suma de la última generación de cada perfil de cada video) y fecha de creación.
- Toda la tarjeta es el enlace al proyecto, con una etiqueta accesible.

La creación de proyectos sigue igual, en una barra compacta arriba. Tras crear, la biblioteca se recarga.

Estados:
- **Carga:** tres marcadores con brillo sutil, que respetan la preferencia de movimiento reducido.
- **Vacío:** un bloque con icono y el texto "Empiece con su primer proyecto", que apunta al formulario.
- **Error:** aviso con el mensaje y un botón "Reintentar".

No se han añadido métricas nuevas. Los datos vienen de `cargarResumenInicio`, el mismo que usa el Inicio.

## 2. Videos dentro de un proyecto

La lista de videos pasa de una tabla a tarjetas en rejilla. Cada tarjeta muestra:
- Miniatura: fotograma del análisis de video más cercano a la mitad del video. Sin ese análisis, un marcador.
- Duración sobre la miniatura, resolución, códec y nombre.
- Estado del análisis: Analizado (audio y video completados), Análisis pendiente, Sin análisis o Estado no disponible. Si el archivo original ya no está, un aviso aparte.
- Candidatos (última generación de cada perfil).
- Acciones: **Revisar** y **Exportar** cuando hay candidatos, y **Detalles**, que despliega la ficha del video con su botón de eliminar.

Importar video, ver detalles y eliminar siguen funcionando como antes. El proxy y la API no cambiaron.

## 3. Pantalla de revisión

Estructura, de izquierda a derecha:

1. **Lista de candidatos** (280 px). Cada elemento tiene un fotograma del análisis cercano a su inicio, el intervalo, la puntuación y un chip de estado (Pendiente, Aceptado, Descartado). El elemento activo tiene borde violeta. La lista hace scroll interno. En pantallas de 980 px o menos pasa a una franja horizontal.
2. **Reproductor protagonista.** Ocupa el ancho disponible, con proporción 16:9 y altura máxima de 62 % de la ventana. Se posiciona en el inicio del candidato al seleccionarlo, como antes.
3. **Resumen del candidato:** intervalo grande, duración, núcleo, y la puntuación con la etiqueta "Puntuación del evento · nivel relativo". El tooltip aclara que es un orden relativo dentro del video, no una probabilidad. El chip de estado va a la derecha.
4. **Acciones:** Aceptar (A), Descartar (D), Volver a pendiente (U) y Repetir intervalo (R). Los atajos siguen funcionando; el texto de cada botón muestra su tecla.
5. **Comentario** opcional, con límite de 500 caracteres.
6. **Exportar este clip:** solo para candidatos aceptados. Selector de formato (original o vertical 9:16), botón de exportar, y el estado de cada formato (Sin exportar, En cola, Procesando, Lista con descarga, Fallida con su motivo). Enlace a la pantalla de exportaciones del video.
7. **Detalles, señales e historial** plegados en un bloque `details`.

Filtros y orden del encabezado: Perfil, Generación, Mostrar (Todos, Pendientes, Aceptados, Descartados) y Orden (Mayor puntuación, Orden en el video). Un contador por estado resume la generación.

**Qué no cambió:** la lógica de decisión, los conflictos 409 (estado desactualizado o decisión repetida), el avance automático al siguiente pendiente, el historial inmutable, el filtrado y el orden. Tampoco cambió la generación de candidatos, el scoring ni el reproductor.

**Defecto del reproductor:** corregido después de esta etapa. Ver la sección 9.

## 4. Integración de exportación

La exportación se hace desde la revisión, sin cambiar de pantalla. Para un candidato aceptado:
- Puede pedir un clip original o vertical 9:16, individual.
- Si ya existe una exportación activa o completada, el botón se deshabilita y el estado muestra la existente. El backend devuelve la existente en lugar de crear otra.
- El estado se consulta cada 2 segundos mientras haya exportaciones en curso.
- Cuando está lista, aparece el botón Descargar, que apunta a la descarga del proxy (`/api/backend/exportaciones/{id}/archivo`).

La pantalla de exportaciones del video sigue existiendo, con el lote y el historial completos. El backend, las migraciones, FFmpeg y la lógica de exportación no cambiaron.

## 5. Componentes

**Modificados**
- `components/proyectos/PanelProyectos.tsx`: biblioteca de tarjetas, estados de carga, vacío y error.
- `components/videos/PanelVideos.tsx`: tarjetas de video con miniatura, estado y acciones.
- `components/revision/PanelRevision.tsx`: reescrito con la nueva estructura; la lógica de decisión se conserva.
- `app/globals.css`: estilos de biblioteca, videos, revisión y exportación, al final del archivo.

**Nuevos**
- `lib/api/analisis.ts`: listado de fotogramas del análisis de video y URL de miniatura.
- `lib/media/miniaturas.ts`: elección del fotograma más cercano a un instante.

**Sin cambios**
- Barra lateral, Inicio (`PanelInicio`), exportación (`PanelExportacion` y sus rutas), `DetalleVideo`, `ImportarVideo`.
- Backend, base de datos, migraciones, scoring, detectores, generaciones y revisiones históricas.

## 6. Pruebas

| Prueba | Resultado |
|---|---|
| `npm run typecheck` | Pasa |
| `npm run lint` | Pasa |
| `npm run build` | Pasa. Las rutas de proyectos, revisión y exportación se generan |
| Lógica de miniaturas (`fotogramaMasCercano`, `distanciaAlFotograma`) con Node | Pasa |
| Navegador: `/proyectos` | Carga la tarjeta del proyecto con su enlace, sin errores de consola |
| Navegador: `/proyectos/1` | Muestra el video con Revisar, Exportar y Detalles |
| Navegador: revisión, perfil gaming | Lista 10 candidatos pendientes, con sus datos |
| Navegador: **aceptar** un candidato con el botón | Pasa a Aceptado y la selección avanza al siguiente pendiente |
| Navegador: **descartar** un candidato con comentario | Pasa a Descartado. El comentario queda guardado (`Demasiado generico`) |
| Navegador: **exportar** un candidato aceptado (original) | Se crea la exportación; el estado pasa a Lista y aparece Descargar |
| Descarga de la exportación | `GET /api/backend/exportaciones/7/archivo` responde 200, `video/mp4`, 10,9 MB |
| Historial de revisión | Confirmado por la API: `pendiente → aceptado` y `pendiente → descartado` con comentario |

No se ejecutó la suite completa del backend, porque no se modificó el backend en esta etapa.

## 7. Limitaciones

1. **No hay validación visual.** No pude ver el resultado. No sé si las tarjetas, las miniaturas, el reproductor o la lista se ven bien, ni si el contraste es suficiente.
2. **Las miniaturas son aproximadas.** El análisis de video guarda fotogramas representativos, no uno por segundo. El fotograma más cercano a un candidato puede estar a varios segundos de su inicio. No se muestra esa distancia en la lista, solo en los detalles.
3. **Proyectos sin análisis no tienen miniatura.** No hay otra fuente de imagen en el backend.
4. **Defecto del reproductor** (sección 3): sigue abierto.
5. **La descarga no se probó con un clic en el navegador.** Se comprobó la respuesta HTTP de la ruta, no el diálogo de descarga.
6. **Modo responsive no verificado.** Las reglas existen, pero no se comprobaron en pantalla estrecha.
7. **La lista de candidatos carga todas las miniaturas** de la generación de una vez. Con cientos de candidatos habría que paginar o usar carga perezosa más agresiva.
8. **Audio sin visualizar.** La pantalla no muestra la forma de onda ni la energía del audio. El backend no lo expone en esta vista.

## 8. Pendientes

1. Revisión visual en el navegador del usuario: proyectos, videos, revisión y exportación. Ajustar espaciados, contraste y tamaños.
2. Comprobar en navegador la corrección del reproductor (sección 9.4).
3. Comprobar el diseño en pantalla estrecha.
4. Mostrar la distancia entre el candidato y su fotograma, si la visualización lo pide.
5. Paginación o carga diferida en listas largas de candidatos.
6. Forma de onda o energía del audio en la revisión, si el backend la expone.
## 9. Corrección del reproductor en la revisión

### 9.1 Causa

lAvanzarTiempo pausaba el video en cada actualización de tiempo en que currentTime >= fin del candidato. No miraba si la reproducción estaba activa ni cómo se había llegado a esa posición. Consecuencias:
- Un salto manual más allá del final provocaba la pausa en la siguiente actualización, aunque el usuario quisiera seguir viendo el video.
- Un play en una zona posterior al intervalo se pausaba al instante.
- La interfaz decía que se podía mover libremente por el video, y no era cierto.

### 9.2 Comportamiento acordado

- Al reproducir un candidato, el reproductor se detiene una sola vez al cruzar el final de su intervalo.
- Un salto manual que deja el intervalo desarma esa parada. A partir de ahí no hay pausas automáticas.
- Un salto manual de vuelta dentro del intervalo no vuelve a armarla.
- Cambiar de candidato la arma de nuevo.

### 9.3 Corrección

- Nuevo módulo rontend/src/lib/revision/reproduccion.ts, sin DOM: crearEstado, lBuscar (salto manual) y lCambiarTiempo (actualización de tiempo).
- components/revision/PanelRevision.tsx:
  - El estado de la parada vive en una referencia (controlReproduccion).
  - eproducirIntervalo arma la parada para el candidato.
  - lAvanzarTiempo aplica la regla y pausa solo una vez, y solo si se estaba reproduciendo.
  - Nuevo lBuscarVideo en el evento onSeeking.
- No cambian la lógica de decisión, el historial, los candidatos, la exportación ni el backend.

### 9.4 Pruebas

| Prueba | Resultado |
|---|---|
| Reglas del módulo con Node (9 grupos de casos): reproducción dentro del intervalo, llegada al límite (una sola pausa), reproducir después de la parada, salto hacia delante fuera del intervalo, salto hacia atrás dentro, salto hacia atrás antes del inicio, tolerancia en el borde, video en pausa, cambio de candidato | Todos pasan |
| 
pm run typecheck | Pasa |
| 
pm run lint | Pasa |
| 
pm run build | Pasa |
| Carga de la página de revisión en el navegador tras el cambio | **Pendiente**: el navegador quedó en manos del usuario y no se pudo ejecutar |
| Reproducción real: inicio en el intervalo, llegada al final, salto manual hacia delante y hacia atrás, play tras el final, cambio de candidato | **No verificado en navegador** |

### 9.5 Pendientes reales

1. Comprobar en el navegador las cinco situaciones de la sección 9.4, con el video de Warzone.
2. La pausa al final depende de que el navegador dispare 	imeupdate con frecuencia suficiente. Puede haber hasta unos 250 ms de reproducción por encima del final antes de la pausa. Es el comportamiento normal de 	imeupdate, no un defecto nuevo.
3. Si el usuario busca con el teclado dentro del reproductor nativo, el evento seeking se dispara igual, así que la regla se aplica del mismo modo. No se ha verificado.
