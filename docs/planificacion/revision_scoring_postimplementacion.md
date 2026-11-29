# ClipperAI: Revisión técnica posterior al scoring

**Fecha:** 2026-11-28
**Estado:** Diagnóstico. No se modificó código, base de datos, migraciones, generaciones, archivos del video ni dependencias. Las decisiones de la sección 9 esperan aprobación.
**Base de las mediciones:** fragmento `warzone_fragmento_5min.mp4` (5 minutos), con la generación 1 (`gaming`) y las generaciones 2 y 3 (`automatico`) del bloque de scoring. Los datos se leyeron en modo de solo lectura.
**Límite de las mediciones:** es un solo fragmento de un solo juego. Las conclusiones sobre el comportamiento con videos de una hora son estimaciones, y así se marcan.

---

## 1. Diagnóstico del umbral

### 1.1 Cómo se calcula hoy la puntuación

Para cada segundo `s`, la curva bruta es `S(s) = 100 · Σ w_k · f_k(s)`, con `w_k` los pesos efectivos y `f_k` las características normalizadas por percentiles del video (P50 y P99).

La puntuación de un candidato es la media de `S` sobre todo su intervalo de salida. Ese intervalo incluye el contexto (`antes_s` y `despues_s`) y se ajusta a la duración del perfil. El desglose suma exactamente esa media.

Los picos se buscan sobre la curva suavizada con media móvil de 5 segundos. El umbral de 40 se aplica en dos lugares con unidades distintas:

| Paso | Unidad a la que se compara 40 |
|---|---|
| Selección de picos | Media de 5 segundos, sobre la curva suavizada |
| Aceptación del candidato | Media de todo el intervalo de salida |

Así, un pico puede superar 40 en el primer paso y fallar en el segundo.

### 1.2 Techo de cada familia

Con los pesos efectivos de `gaming`, una sola característica no puede llevar un segundo por encima de 40:

| Característica | Contribución máxima en un segundo |
|---|---|
| `contraste_audio` | 37,3 |
| `movimiento_relativo` | 24,0 |
| `salto_audio` | 16,0 |
| `episodios_escena` | 9,3 |
| `cambio_brillo` y `contraste_tras_silencio` | 6,7 cada una |

Con `automatico` el techo de audio es 36,4. Con la regla de diversidad, un candidato necesita al menos dos familias, así que el máximo práctico combina audio con movimiento o escena. Aun así, el techo de audio ya se acerca al umbral.

### 1.3 Qué alcanza el fragmento

Medido sobre la curva bruta de `gaming`:

| Ventana | Máximo en el fragmento |
|---|---|
| 5 segundos | 43,6 |
| 10 segundos | 37,6 (en el segundo 287) |
| 20 segundos | 31,7 |
| Un segundo | 75,1 |

Ningún tramo de 10 o más segundos llega a 40 en este fragmento. Un candidato de 15 a 45 segundos necesitaría que casi todo su intervalo estuviera en la parte más alta de la distribución. Con esta normalización eso no ocurre aquí.

### 1.4 Intervalos rechazados

Las cifras salen de la generación guardada y de su curva. El núcleo es la parte del intervalo por encima de la mitad del pico suavizado.

| Generación | Intervalo (s) | Largo | Media actual | Media del núcleo | Máximo de un segundo | P90 | Media de los 5 mejores | Mejor ventana de 10 s |
|---|---|---|---|---|---|---|---|---|
| 1 gaming | 267–286 | 19 | 19,7 | 36,9 (6 s) | 68,2 | 36,7 | 42,9 | 28,3 |
| 1 gaming | 276–301 | 25 | 30,2 | 35,8 (14 s) | 75,1 | 57,2 | 60,4 | 37,6 |
| 2 automatico | 269–289 | 20 | 18,9 | 42,3 (6 s) | 66,1 | 45,1 | 47,4 | 27,0 |

Los núcleos son estimaciones dentro del intervalo, no la expansión completa del generador.

### 1.5 Respuestas

**¿Cuánto contribuyen los segundos de actividad alta?** Son la mayor parte del valor del intervalo. En el primer rechazo de `gaming`, el núcleo de 6 segundos promedia 36,9 y el resto del intervalo queda cerca de 11,8. Los segundos con `S ≥ 40` son solo 2 de 19 segundos y 7 de 25, respectivamente.

**¿Cuánto reduce el contexto?** Estimación a partir de las medias anteriores: el contexto promedia aproximadamente 11,8 en el primer intervalo de `gaming`, 23,1 en el segundo y 8,9 en el de `automatico`. El contexto no es el único problema, porque incluso el núcleo queda por debajo de 40 en dos de los tres casos.

**¿Puede un pico corto quedar oculto dentro de un intervalo largo?** Sí. Un pico de 5 segundos aparece en la curva suavizada, pero su media dentro de un intervalo de 25 segundos se diluye. Los cinco mejores segundos de cada intervalo promedian 42,9, 60,4 y 47,4. Es decir, el pico supera 40, pero la media del intervalo no.

**Comportamiento con la duración.** Como la puntuación es una media, un intervalo más largo baja la puntuación aunque contenga el mismo evento. Eso favorece los clips cortos sin que el criterio editorial lo pida.

### 1.6 Conclusión

El problema está en ambos sitios, pero con pesos distintos:

1. **El umbral está fuera de escala para esta curva.** Ninguna ventana de 10 segundos llega a 40 en el fragmento. Un umbral de 40 aplicado a la media de un intervalo exige que todo el intervalo sea excepcional. Este es el factor principal.
2. **La agregación temporal reduce la puntuación a la mitad o menos.** Mezcla el evento con su contexto y penaliza la duración. Es el factor secundario, pero determina qué cantidad se compara con el umbral.
3. **Las dos comparaciones usan unidades distintas.** La selección de picos usa media de 5 segundos y la aceptación usa media de intervalo. Ese desfase hace que el sistema pase el pico y luego rechace el candidato.

Cambiar solo el umbral no arregla el segundo punto, y cambiar solo la agregación puede cambiar qué clips se eligen sin que nadie lo haya decidido. Ambos deben definirse juntos, con etiquetas.

---

## 2. Análisis de dilución temporal

### 2.1 Fuentes de dilución

| Fuente | Efecto | Cuantificación |
|---|---|---|
| Contexto (`antes_s`, `despues_s`) | Añade segundos de baja actividad | Promedio del contexto: 8,9 a 23,1 (estimado) |
| Expansión por mitad de pico | Puede incluir segundos débiles dentro del intervalo | Depende de la forma del pico |
| Clamp de duración | Fuerza a 15 segundos mínimo | Un evento de 6 segundos se mezcla con 9 de relleno |
| Suavizado de 5 segundos | Reduce un pico corto a su media local | Pico de 75 se ve como 43 |
| Normalización por P99 | Un segundo muy alto contribuye poco si el P99 es bajo | Acotado a 1 por característica |

### 2.2 Efecto sobre la comparación con el umbral

La regla de diversidad y el umbral se comparan con la misma media. Un evento fuerte y corto pasa la diversidad, pero la media del intervalo lo rechaza. Así el filtro mide la longitud del intervalo más que la fuerza del evento.

---

## 3. Alternativas de agregación

Ninguna de estas alternativas está implementada. Se comparan con los tres intervalos medidos.

| Alternativa | Qué mide | Valores (gaming 1 / gaming 2 / automatico 2) | Ventajas | Desventajas |
|---|---|---|---|---|
| A. Media del intervalo completo (actual) | Promedio del evento con su contexto | 19,7 / 30,2 / 18,9 | Simple, reproducible | Penaliza el contexto y la duración |
| B. Media del núcleo | Solo los segundos del evento | 36,9 / 35,8 / 42,3 | Separa evento y contexto | Requiere definir el núcleo |
| C. Máximo de un segundo | El segundo más alto | 68,2 / 75,1 / 66,1 | Sensible a picos | Un solo segundo ruidoso decide; ignora la continuidad |
| D. Percentil alto (P90) | Actividad alta sostenida | 36,7 / 57,2 / 45,1 | Robusto frente a un solo segundo | Depende de la elección del percentil |
| E. Media de los k mejores segundos | Picos intensos del intervalo | 42,9 / 60,4 / 47,4 (k = 5) | Premia eventos cortos intensos | k es un parámetro nuevo |
| F. Mejor ventana deslizante | Actividad sostenida en un tramo | 28,3 / 37,6 / 27,0 (10 s) | Describe un evento como tramo | No resuelve el contexto por sí sola |
| G. Ponderación temporal | Media con más peso en el núcleo | Depende de los pesos | Conserva el contexto con menos peso | Más parámetros; difícil de explicar |

### 3.1 Recomendación de diseño (sin implementar)

Separar dos conceptos que hoy se mezclan:

1. **Evento.** Se mide con una agregación del núcleo, por ejemplo la mejor ventana de 10 segundos (F) o la media de los k mejores segundos (E). Es lo que se compara con el umbral.
2. **Intervalo de salida.** Se expande alrededor del evento para conservar el contexto. No entra en la puntuación. Sirve para revisión y exportación.

Con esta separación, el contexto deja de diluir el evento, y el umbral se aplica a una cantidad que representa un evento.

Esta recomendación cambia el significado del umbral. Por eso debe calibrarse después de elegir la agregación, con material etiquetado. No debe ajustarse para que el fragmento dé clips.

### 3.2 Lo que no conviene hacer

- Bajar el umbral hasta que aparezcan candidatos en el fragmento. Eso es forzar resultados.
- Usar solo el máximo (C). Un segundo ruidoso decidiría la selección.
- Calibrar con las etiquetas de la validación anterior de Warzone. El usuario indicó que no sirven como verdad.

---

## 4. Hash de integridad y hash lógico

### 4.1 Por qué difieren

Las generaciones 2 y 3 tienen los mismos candidatos y la misma configuración. Su archivo cambia porque incluye `generacion_id` y `creado`. El SHA-256 del archivo solo prueba que los bytes no se alteraron. No dice si dos generaciones son equivalentes.

### 4.2 Dos hashes con funciones distintas

| Hash | Qué cubre | Para qué sirve | Cambia cuando |
|---|---|---|---|
| `archivo_sha256` | Todos los bytes del archivo | Integridad: detectar alteración o corrupción | Cambia cualquier byte, incluidos id y fecha |
| `huella_logica` (nuevo) | Solo el contenido que define el resultado | Equivalencia: comparar generaciones | Cambia si cambia el perfil, la entrada, la normalización o un candidato |

### 4.3 Cálculo propuesto de la huella lógica

Se calcula sobre un objeto canónico, con claves ordenadas y todos los flotantes redondeados a 6 decimales antes de serializar. El redondeo evita que diferencias mínimas de coma flotante entre plataformas cambien el hash.

```
contenido_logico = {
  "algoritmo_version": "1.0.0",
  "perfil": { "id": "gaming", "config_hash": "<sha256 del perfil>" },
  "entradas_digest": "<digest de las señales>",
  "pesos_efectivos": { ...redondeados a 6 decimales... },
  "normalizacion": { ...p50, p99 y degenerada por característica... },
  "puntuacion_suavizada": [ ...redondeada a 6 decimales... ],
  "candidatos": [
    [origen, inicio_ms, fin_ms, puntuacion, nivel, motivo_rechazo, desglose],
    ...ordenados por (origen, inicio_ms, fin_ms)...
  ]
}
huella_logica = sha256(json_canonico(contenido_logico))
```

Se excluyen: `generacion_id`, `creado`, la ruta del archivo, los ids de las filas de análisis (se usa `entradas_digest`, que ya los reemplaza) y `video_id`. Excluir `video_id` permite comparar generaciones de videos distintos con la misma entrada. Si se quiere separar videos, basta con incluirlo.

### 4.4 Ejemplo calculado con los datos reales

Calculado sobre las generaciones del fragmento, con una versión simplificada que incluye los candidatos y excluye los campos volátiles. La versión final debe redondear todos los flotantes a 6 decimales, como indica la sección 4.3.

| Generación | `archivo_sha256` (primeros 16) | `huella_logica` (primeros 16) | Lectura |
|---|---|---|---|
| 1 gaming | b61c443140386a56 | e1eede2f60be85fc | Perfil distinto |
| 2 automatico | 09e61e682be5b1d9 | 4f1900b267c6c9b0 | Igual que la 3 en la huella |
| 3 automatico | a486988e7a60362b | 4f1900b267c6c9b0 | Igual que la 2 en la huella |

Las generaciones 2 y 3 difieren en el archivo y coinciden en la huella lógica. Eso es lo que se quería mostrar.

### 4.5 Consecuencias y cambio necesario

- Hoy no hay una columna para `huella_logica`. Hace falta añadirla.
- La migración `0007` todavía no está aplicada a la base viva, que sigue en versión 4. Añadir la columna antes de que la `0007` se aplique es más simple que una migración posterior. Esa decisión requiere aprobación, porque hay que modificar un archivo de migración que ya se entregó como parte del bloque.
- La huella lógica no reemplaza a `archivo_sha256`. Una verifica bytes y la otra verifica equivalencia.

---

## 5. Estimación de almacenamiento

### 5.1 Medido (fragmento de 5 minutos)

| Componente | Bytes | Porcentaje | Notas |
|---|---|---|---|
| `senales_originales` | 123 023 | 80,6 % | 1 645 filas de audio y 682 de video |
| — energía de audio (ventanas de 200 ms) | 81 298 | 53 % | 1 500 filas |
| — resto de audio (silencios, cambios de intensidad) | 7 874 | 5 % | |
| — video (movimiento, brillo, escenas) | 33 832 | 22 % | |
| `caracteristicas_crudas` | 11 950 | 7,8 % | |
| `caracteristicas_normalizadas` | 10 325 | 6,8 % | |
| Curvas de puntuación | 5 426 | 3,5 % | |
| Episodios y metadatos | ~2 100 | 1,4 % | |
| **Total del archivo** | **152 970** | 100 % | |
| **Total comprimido con gzip (nivel 6)** | **42 821** | 28 % del tamaño | Medido |

Medido: el archivo ocupa 152 970 bytes, unos 30,6 KB por minuto. La compresión gzip reduce el archivo a 28 % de su tamaño.

### 5.2 Estimado para videos más largos

Se escala linealmente desde el fragmento. Es una estimación: los componentes de energía y de video crecen con el tiempo, pero los silencios y las escenas dependen del contenido.

| Duración | JSON sin comprimir | JSON con gzip | Notas |
|---|---|---|---|
| 5 min (medido) | 0,15 MB | 0,043 MB | |
| 30 min | ~0,92 MB | ~0,26 MB | Estimado |
| 60 min | ~1,84 MB | ~0,52 MB | Estimado |
| 120 min | ~3,67 MB | ~1,03 MB | Estimado |

Cada generación ocupa su propio archivo. Con diez generaciones de un video de una hora, el total sería ~18 MB sin comprimir y ~5 MB con gzip. Ese número también es una estimación.

### 5.3 Qué ocupa más espacio y qué se puede optimizar

El mayor costo son las ventanas de 200 ms de energía de audio: 53 % del archivo. Las opciones se comparan en la tabla siguiente.

| Opción | Pérdida de información | Tamaño medido o estimado (5 min) | Comentario |
|---|---|---|---|
| Actual (JSON) | Ninguna | 152 970 bytes | Referencia |
| Codificación columnar (sin claves repetidas) | Ninguna | 118 718 bytes (medido); 41 281 con gzip | Ahorro de 22 %. Con gzip casi no aporta |
| gzip sobre el JSON actual | Ninguna | 42 821 bytes (medido) | Ahorro de 72 %. Reversible y sin cambios de contenido |
| Energía reducida a máximo dB por segundo | Pierde las ventanas de 200 ms | ~77 000 bytes (estimado) | El scoring solo usa el máximo por segundo, pero se pierde el dato original |
| Sin `senales_originales`, solo características derivadas | Pierde la señal cruda guardada | ~28 000 bytes (medido: características, curvas y episodios) | Reproducible solo mientras el scoring use las mismas derivadas |

### 5.4 Recomendación

1. **Comprimir el archivo con gzip.** No pierde información, reduce el tamaño a aproximadamente 28 % y no cambia el contenido lógico. Es la primera opción.
2. **Mantener las señales originales**, porque son la base para auditar una generación después de reanalizar. Si se quita, la generación depende de que las derivadas se conserven.
3. **No reducir la precisión** de la energía sin una decisión explícita. Guardar solo el máximo por segundo es una pérdida real, aunque el scoring no la necesite hoy.

---

## 6. Política de eliminación y conservación

### 6.1 Lo que hace el código hoy

Verificado en el código (solo lectura):

| Paso | Qué ocurre | Dónde |
|---|---|---|
| 1. Petición | `DELETE /api/v1/videos/{id}` con token de sesión. No pide confirmación en el backend | `modules/videos/router.py` |
| 2. Comprobaciones | Rechaza con 409 si hay un análisis o una generación con trabajo activo | `analisis.preparar_eliminacion` y `candidatos.preparar_eliminacion` |
| 3. Base de datos | Dentro de una transacción borra la fila de `videos` | `modules/videos/service.py`, `repository.eliminar` |
| 4. Cascadas | Las claves externas están activas (`PRAGMA foreign_keys = ON`). Se borran en cascada análisis, señales, fotogramas, historial de ejecuciones, generaciones y candidatos | `db/conexion.py`; migraciones 0004 y 0007 |
| 5. Trabajos | No se borran. Las filas de `trabajos` quedan con su `payload` que incluye el `video_id` | `jobs` no tiene clave externa al video |
| 6. Archivos de análisis | Se borran las miniaturas de `work/<id>/fotogramas` después del commit | `analisis.borrar_archivos_derivados` |
| 7. Archivos de generación | Se borra la carpeta `work/<id>/scoring` después del commit | `candidatos.borrar_archivos_derivados` |
| 8. Original | No se toca | D-046 |

### 6.2 Respuestas

**¿Qué registros se eliminan?** La fila del video y, en cascada, todo lo que depende de ella: análisis, señales, fotogramas, historial de ejecuciones, generaciones y candidatos. Los registros de `trabajos` no se eliminan.

**¿Qué archivos se eliminan?** Las miniaturas de análisis y la carpeta `work/<id>/scoring`. El original no se toca.

**¿Se eliminan las generaciones anteriores?** Sí, siempre que se borre el video. No hay forma de borrar una sola generación desde la API, y tampoco hay una forma de conservarlas al borrar el video. Reanalizar no las borra.

**¿Existe confirmación o protección?** En el backend, no. El token de sesión basta. La confirmación existe solo en la interfaz, con `window.confirm` en `DetalleVideo.tsx`. Cualquier cliente local que tenga el token puede borrar un video. La única protección del backend es el 409 por trabajos activos.

**¿Qué pasa si falla el borrado de archivos?** La base ya está confirmada cuando se borran los archivos. Si falla:
- Las miniaturas de análisis quedan como huérfanas y la limpieza de arranque (`limpiar_derivados_huerfanos`) las borra después. Ese mecanismo sí funciona.
- La carpeta `scoring` **no** la recoge la limpieza de arranque. `barrer_videos_eliminados` solo mira `fotogramas`. Así que la carpeta de características queda en disco sin límite. Es el hueco más importante de esta revisión.

**¿Puede quedar la base inconsistente con el almacenamiento?** Hay tres casos:

| Caso | Efecto | Detección hoy |
|---|---|---|
| Borrado de archivos falla después del commit | Archivos huérfanos sin fila. No corrompe datos | Solo las miniaturas se limpian al arrancar |
| Crash entre escribir el archivo de generación y el commit | Archivo sin fila de generación. Se borra si la excepción llega al proceso, pero no si el proceso muere | Ninguna |
| Un archivo de generación se borra o altera fuera del sistema | La fila apunta a un archivo que no está o no coincide | Sí: `integridad` = `ausente` o `alterado` |

No hay un caso en el que una fila de generación quede sin su archivo por el borrado normal del video, porque ambos se eliminan.

### 6.3 Política propuesta

Principio: la base es la fuente de verdad. Los archivos son derivados y se pueden regenerar, salvo las generaciones, que son históricas.

| Área | Propuesta | Cambio que requiere |
|---|---|---|
| Confirmación | La API exige un paso de confirmación: `POST /videos/{id}/eliminacion` devuelve un token válido por 5 minutos; el `DELETE` lo requiere. La interfaz muestra el nombre del video y pide escribirlo | Endpoint y token efímero |
| Eliminación lógica | El video se marca con `eliminado_en` y deja de aparecer. Sus generaciones y archivos se conservan durante un periodo configurable (por ejemplo 30 días). Después, un proceso de arranque los borra | Migración: columna `eliminado_en` |
| Generaciones | Son inmutables. Se borran solo con la eliminación definitiva del video, nunca por reanálisis. No hay borrado individual en el MVP | Ninguno (ya es así) |
| Archivos | Los borrados de archivos se registran en una tabla de pendientes (`archivos_pendientes_borrado`) dentro de la misma transacción que borra la fila. Un proceso de arranque y otro periódico los borran, con reintentos | Migración: nueva tabla |
| Huérfanos | La limpieza de arranque recorre `work/<id>/scoring` y borra archivos sin fila de generación, con un periodo de gracia de una hora para no competir con un trabajo en curso | Cambio en la limpieza |
| Escritura de generaciones | Escribir primero en `*.tmp` y registrar el nombre en la tabla de pendientes antes de escribir. Si el proceso muere, la limpieza lo encuentra | Cambio en `persistir` |
| Integridad | Un chequeo de integridad recorre las generaciones y reporta `ausente` o `alterado`. No borra nada | Nuevo endpoint de solo lectura |
| Original | Sin cambios. Nunca se modifica ni se borra | Ninguno |

---

## 7. Riesgos

| # | Riesgo | Probabilidad | Impacto | Mitigación propuesta |
|---|---|---|---|---|
| R1 | Con el umbral actual, el sistema no propone clips en videos similares al fragmento. Un usuario podría leerlo como "no hay momentos". | Alta | Alto | Comunicar el resultado con sus causas. No cambiar el umbral sin etiquetas |
| R2 | Calibrar el umbral con el fragmento forzaría resultados. | Media | Alto | Calibrar con material etiquetado y con la agregación ya elegida |
| R3 | La media de intervalo penaliza clips largos y favorece los cortos sin justificación editorial. | Alta | Medio | Separar evento e intervalo de salida (sección 3.1) |
| R4 | Dos unidades distintas para el umbral (media de 5 segundos y media de intervalo). | Alta | Medio | Usar una sola unidad en ambas comparaciones |
| R5 | Las huellas de coma flotante pueden variar entre plataformas, sobre todo en macOS. | Baja | Medio | Redondear a 6 decimales antes de hashear |
| R6 | La carpeta `scoring` queda huérfana si falla el borrado. | Media | Bajo a medio (disco) | Tabla de pendientes y limpieza de arranque |
| R7 | Borrar un video sin confirmación. | Media | Alto | Confirmación en la API y eliminación lógica |
| R8 | El archivo de características crece con cada generación. | Alta en uso real | Medio | gzip; medir con un video de una hora; límite de generaciones conservadas |
| R9 | El análisis de una hora no está medido. | Alta | Medio | Medir antes de fijar límites de almacenamiento |
| R10 | La migración 0007 no se ha aplicado a la base viva; cambiarla después de aplicarla requiere otra migración. | Baja | Bajo | Decidir el cambio de esquema antes de aplicar la 0007 |
| R11 | Las conclusiones se basan en un solo fragmento de un solo juego. | Alta | Alto | Medir con el video completo y con otro tipo de contenido |

---

## 8. Recomendaciones

1. **No cambiar el umbral de 40 todavía.** Primero elegir la agregación y después calibrar el umbral sobre la misma cantidad.
2. **Separar evento e intervalo de salida.** Puntuar el evento con una agregación del núcleo (mejor ventana de 10 segundos o media de los k mejores segundos) y conservar el contexto solo como intervalo de salida.
3. **Usar una sola unidad para el umbral**, tanto en la selección de picos como en la aceptación.
4. **Añadir `huella_logica`** a la tabla `generaciones`, y definirla como en la sección 4.3, antes de aplicar la 0007 a la base viva.
5. **Comprimir los archivos de características con gzip.** Es reversible y no cambia el contenido.
6. **Medir con el video completo de una hora** el tiempo de análisis, el tamaño de cada generación y el tiempo de scoring. Hasta entonces, los datos de tamaño son estimaciones.
7. **Corregir la limpieza de archivos**, para que `scoring` también se recoja al arrancar y para que los fallos de borrado no queden sin registro.
8. **Añadir confirmación al borrado de videos** y evaluar la eliminación lógica antes de habilitar la interfaz de revisión.
9. **Registrar en las generaciones la agregación y los parámetros de agregación**, para que un cambio de criterio no se confunda con un cambio de contenido.

---

## 9. Decisiones que requieren aprobación

| # | Decisión | Opciones | Recomendación |
|---|---|---|---|
| D-R1 | Agregación para la puntuación de un candidato | A (media del intervalo, actual), B (media del núcleo), E (media de los k mejores), F (mejor ventana de 10 s) | F o E, con el contexto como intervalo de salida |
| D-R2 | Unidad única para el umbral | Mantener dos unidades, o usar una sola | Una sola, la del evento |
| D-R3 | Recalibración del umbral | Mantener 40 hasta tener etiquetas, o fijar un valor provisional | Mantener 40 y no inferir resultados del fragmento |
| D-R4 | Huella lógica y cambio de la migración 0007 antes de aplicarla | Añadir `huella_logica` a 0007, o crear una migración 0008 | Añadirla a 0007 mientras la base viva está en versión 4 |
| D-R5 | Codificación del archivo de características | Sin cambios; gzip; gzip más eliminar señales originales; reducir energía a máximo por segundo | gzip, sin pérdida |
| D-R6 | Política de eliminación | Mantener borrado inmediato; añadir confirmación; añadir eliminación lógica y tabla de pendientes | Confirmación y tabla de pendientes ahora; eliminación lógica después |
| D-R7 | Limpieza de la carpeta `scoring` al arrancar | Sí, con periodo de gracia | Sí |
| D-R8 | Medición con el video de una hora | Autorizar el procesamiento completo para medir | Autorizar y usar el archivo `Warzone.mp4` completo cuando se indique su ruta |

---

## 10. Qué no se hizo

- No se modificó el umbral ni la agregación.
- No se modificaron el scoring, los detectores ni los analizadores.
- No se modificó la base de datos ni las migraciones.
- No se eliminó ni alteró ningún archivo. Las generaciones existentes se leyeron sin cambios.
- No se instalaron dependencias ni se descargaron modelos.
- No se inició la interfaz ni la exportación.

Los cálculos se hicieron con scripts de solo lectura en el directorio de scratch de la sesión.
