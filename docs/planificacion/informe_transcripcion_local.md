# Informe: transcripción local con faster-whisper

Decisiones de referencia: D-083 (modelo inicial base), D-084 (arquitectura) y D-085 (subtítulos), en `docs/decisiones.md`.
D-002 no cambia.

**Estado:** integración backend completa y primera medición real de 10 minutos. Pendiente: decidir el modelo tras medir
`small` y revisar la calidad con una transcripción de referencia. La integración con el generador de contenido y con el
ZIP espera esa decisión.

## Implementado

**Dependencias**

- `faster-whisper==1.2.1` en `backend/pyproject.toml`. El lock añade 17 paquetes (ctranslate2 4.9.1, av 19.0.2,
  onnxruntime 1.32.0, huggingface-hub 2.5.0, tokenizers 0.23.3, tqdm 4.70.1 y otros). Ninguna versión de un paquete
  ya presente cambió. NumPy (2.5.5) y OpenCV (5.1.0.95) siguen importando bien.
- `transformers[torch]` no se instala: solo aparece en el extra `conversion`.

**Modelo**

- Solo `base`, descargado en `data\models\whisper\base\` (`model.bin` de 145 217 532 bytes, igual que en Hugging Face).
  La caché de Hugging Face queda dentro de `data\models\whisper\.cache`. No se creó nada en `%USERPROFILE%`.
- `tiny` y `small` no se han descargado.

**Configuración** (variables con prefijo `CLIPPERAI_`)

- `CLIPPERAI_MODELO_WHISPER`: `base` por defecto.
- `CLIPPERAI_MODELOS_WHISPER_DIR`: por defecto `data\models\whisper`.
- `CLIPPERAI_HILOS_TRANSCRIPCION`: 4 hilos (el equipo tiene 4 núcleos).

**Módulo `backend/app/modules/transcripcion/`**

| Archivo | Responsabilidad |
|---|---|
| `adaptador.py` | Único archivo que importa `faster_whisper`. CPU, INT8, `local_files_only`, `word_timestamps` |
| `audio.py` | PCM mono 16 kHz desde FFmpeg por tubería, sin WAV. Reserva el arreglo con la duración conocida |
| `srt.py` | Agrupación por palabras, respaldo por segmentos, corrección de solapes, formato SRT |
| `modelos.py` | Disponibilidad y descarga de un modelo. `python -m app.modules.transcripcion.modelos base` |
| `service.py` | Solicitud (valida intervalo y modelo), consulta, segmentos por intervalo, SRT |
| `repository.py` | Tablas del módulo |
| `tarea.py` | Trabajo `transcribir_video` en la cola existente, con gancho `al_terminar` |
| `router.py` | API |

**Base de datos.** Migración `0012_transcripciones.sql`: `transcripciones`, `segmentos_transcripcion` y
`palabras_transcripcion`. Solo puede haber una transcripción activa por video. Los datos se escriben en la misma
transacción que marca la transcripción como completada.

**API** (todo bajo `/api/v1`, con token)

| Método y ruta | Descripción |
|---|---|
| `GET /transcripcion/modelo` | Modelo configurado y si está descargado. Sin rutas del equipo |
| `POST /videos/{id}/transcripciones` | Encola un intervalo (o el video completo). 202. 503 si el modelo falta, con la instrucción. 422 si el intervalo no es válido |
| `GET /videos/{id}/transcripciones` | Historial del video |
| `GET /transcripciones/{id}` | Estado, idioma, segmentos, resumen y error |
| `GET /transcripciones/{id}/segmentos?inicio_ms&fin_ms` | Segmentos completos o solo los que se solapan con un intervalo |
| `GET /transcripciones/{id}/srt` | Descarga del SRT (`application/x-subrip`) |

**Integración con el resto de la aplicación.** La tarea se registra en `composicion.py`. El router se registra en `main.py`.
Eliminar un video borra sus SRT y se rechaza si hay una transcripción en curso.

**Pruebas**

- `backend/tests/test_transcripcion_srt_audio.py` (11 pruebas) y `backend/tests/test_transcripcion.py` (9 pruebas).
  Usan un adaptador falso con la misma forma que el real. Cubren formato SRT, partición, solapes, UTF-8, comando FFmpeg,
  lectura de intervalo, video sin audio, cancelación, modelo ausente, intervalos inválidos, desfase de tiempos, recuperación por
  intervalo, transcripción sin voz, transcripción activa única y limpieza al eliminar.
- Migraciones: 16 aserciones de versión pasan de 11 a 12, en los mismos 7 archivos de `backend/tests/` que en la fase anterior.

## Comprobado

| Verificación | Resultado |
|---|---|
| Suite completa de backend | 649 pasan, 2 omitidas (629 anteriores + 20 nuevas) |
| Pruebas del módulo | 20 de 20 |
| Original de Warzone tras cada ejecución | Sin cambios en tamaño y fecha de modificación (3 de 3 ejecuciones) |
| Marcas temporales | Dentro del tramo pedido (video 23:26,0–33:26,0). Sin solapes. Sin bloques vacíos |
| Idioma detectado | `es` con probabilidad 0,975 en las tres ejecuciones |
| Advertencias y errores del motor | Ninguno en los logs de las variantes |

**Nota de entorno.** Con `PYTHONUTF8=1` en la suite completa aparecen 2 advertencias de hilo en
`tests/test_videos_enlaces.py`. Son de un test que ya existía y dependen de la codificación de la consola. Sin esa
variable no aparecen (4 de 4 pruebas del archivo pasan sin advertencias). No están relacionadas con la transcripción.

## Mediciones

Video: `C:\Users\inder\Downloads\Warzone.mp4`, 736,4 MB, duración 3412,0 s (56,9 min). Tramo: 1406,0 s a 2006,0 s (600 s,
los diez minutos centrales). El original solo se leyó. Equipo: i7-1165G7, 4 hilos, CPU, sin CUDA. Datos de prueba en
`data\mediciones\transcripcion\datos`, separados de `data\clipperai.db`.

| Medida | Línea base: segmentos | Variante A: palabras, condicionado (valor del motor) | Variante B: palabras, sin condicionar |
|---|---|---|---|
| Tiempo total | 21,15 s | 46,82 s | 39,90 s |
| Decodificación FFmpeg | 0,79 s | 0,66 s | 0,91 s |
| Carga del modelo | 1,75 s | 0,83 s | 1,40 s |
| Transcripción | 18,52 s | 45,22 s | 37,45 s |
| Velocidad frente a tiempo real | 28,4× | 12,8× | 15,0× |
| Segmentos del motor | 19 | 14 | 22 |
| Palabras con tiempo | — | 132 | 158 |
| Bloques SRT | 22 | 27 | 29 |
| Tamaño del SRT | 1553 bytes | 1559 bytes | 1745 bytes |
| Pico de memoria de Python (proceso) | No fiable (error de medición) | 510,5 MB | 504,2 MB |
| Pico de memoria de FFmpeg (muestreo) | No medido | 32,5 MB | 32,5 MB |
| RAM libre antes de ejecutar | 3208,5 MB | 3027,9 MB | 2905,0 MB |

Las cifras de memoria de Python vienen de dos fuentes: `K32GetProcessMemoryInfo` dentro del proceso, y el muestreo
externo cada segundo (máximos de 504,8 MB y 492,0 MB). Coinciden dentro de unos pocos megabytes.

La primera línea base tiene un error de medición en memoria. El muestreo de la primera ejecución tomó el lanzador de
`venv` y no el proceso real, y el pico de `GetProcessMemoryInfo` devolvió 0. Ambos se corrigieron antes de medir las
variantes. Los archivos de la línea base se conservan con el nombre `*_linea_base_*`.

**Variante elegida: A (condicionado).** Es la configuración del motor. B quita parte de los bucles de «dale o sea», pero
crea otros nuevos («a lo mejor» repetido cinco veces). Con una sola muestra, la diferencia no es concluyente y no hay
transcripción de referencia para medir WER. Por eso se mantiene el valor por defecto del motor.

## Calidad (cualitativa, sin referencia)

Revisión manual de los 27 bloques de la variante A.

- **Tiempos:** coherentes. Todos los bloques caen dentro del tramo, están en orden y no se solapan. El bloque de 4 minutos
  de la línea base desaparece al usar tiempos por palabra.
- **Texto:** frases parciales inteligibles («no tengo que hacerle ese fusil», «hay que subir locas») mezcladas con
  palabras erróneas e inventadas («Uy gono, rea la calado», «se come una sala»). Los nombres propios salen mal.
- **Bucles de repetición:** «dale, dale bro, si, dale, si, eso es» en A. En B aparece «a lo mejor» cinco veces.
- **Huecos:** del minuto 25:31 al 30:34 no hay texto. Puede ser música, silencio o habla que el VAD descartó. No se puede
  confirmar sin escuchar el audio.
- **Densidad:** 132 palabras en 10 minutos (unas 13 por minuto). Es poco para habla continua. Probablemente el audio tiene
  mucha música o efectos, pero no está confirmado.

Conclusión: el texto no sirve para publicar sin revisión humana. Los tiempos sí son útiles.

## Recomendación

**Mantener `base` como modelo del MVP. No pasar a `tiny`.**

- **Tiempo.** Con 12,8× tiempo real, la hora completa (3412 s) tardaría unos 4,4 min con la variante A. Es una
  estimación lineal, no medida. La decodificación y la memoria también crecen con la duración.
- **Memoria.** El pico de Python fue de unos 510 MB en 10 minutos. El audio decodificado ocupa unos 220 MB por hora en
  float32. Ambos caben con holgura en el equipo, con 2,9–3,0 GB libres antes de la prueba.
- **Calidad.** Es el cuello de botella, no el tiempo. `tiny` tiene menos capacidad que `base`, así que no es una alternativa de
  calidad. Su única ventaja sería la velocidad, que ya es suficiente. Esto es esperable, pero no se midió.
- **Siguiente paso.** Medir `small` (483,5 MB según Hugging Face) con la misma muestra. Requiere autorización para
  descargarlo. Si `small` mejora la calidad con un tiempo razonable, sería el modelo a configurar después.

## Pendiente

1. Autorizar la descarga y medición de `small` con el mismo tramo.
2. Una transcripción de referencia de 1 o 2 minutos del mismo tramo, para medir WER de forma objetiva.
3. Medir la hora completa, solo después de decidir el modelo.
4. Integrar la transcripción con el generador de contenido (contexto anterior y posterior, sin inventar acontecimientos) y
   con el paquete ZIP (`subtitulos/`), una vez decidida la calidad.
5. Frontend: no hay interfaz para pedir la transcripción ni para mostrar que el modelo falta. Solo está la API.
6. Cancelación: se revisa entre segmentos y durante la lectura del audio. La carga del modelo y el bloque de transcripción
   que está en curso no se pueden interrumpir.
7. Migración 0012: se editó después de crearla, pero aún no se ha aplicado a `data\clipperai.db`. La primera vez que
   arranque el backend real la aplicará.

## No verificado

- Precisión numérica (WER). No hay referencia.
- Tiempo y memoria de la hora completa. Solo hay estimación lineal.
- Calidad de `tiny` y `small`.
- Recuperación de una transcripción tras un corte de energía. Sigue el mecanismo de la cola, pero no se probó con un corte real.
- Lectura del SRT en un reproductor.
- Comportamiento con audio de otros juegos o con habla limpia.
- Modelos distintos de `base`.

## Comparación base frente a small (2026-12-12)

Esta sección añade la medición de `small` y repite `base` con el mismo script. Las secciones anteriores no se modifican.
La recomendación de este informe sustituye a la de «Recomendación» solo como propuesta. La decisión queda en D-086 de
`docs/decisiones.md`, pendiente de aprobación.

### Condiciones de la prueba

- Video: `C:\Users\inder\Downloads\Warzone.mp4` (736,4 MB). Es idéntico en tamaño al de `OneDrive\Desktop\warzone`.
- Tramo: 1406,0 s a 2006,0 s (10 minutos centrales), igual que la medición de `base` de 2026-11-30.
- Procedimiento: el camino real de la aplicación (FFmpeg por tubería, PCM mono 16 kHz, cola de trabajos). Se usó el
  script `data\mediciones\transcripcion\medir_transcripcion_modelo.py`, que solo cambia el nombre del modelo.
- Hilos: 4. CPU, INT8, `word_timestamps`, `local_files_only`.
- Variantes: condicionada (valor del motor) y sin condicionar. Las dos se repitieron para ambos modelos.
- Modelos: `base` (145 MB) y `small` (483,5 MB). `small` se descargó con la autorización del usuario y su integridad
  quedó comprobada con los tres archivos requeridos y el tamaño de `model.bin` (483 546 902 bytes). `tiny` no se descargó.
- Original: en las ocho mediciones, `original_sin_cambios` fue `true`.
- Equipo: RAM libre antes de cada ejecución entre 3,45 y 3,62 GB.

Nota: la medición de `base` del 2026-11-30 se hizo con un script anterior y dio 132 palabras en la variante
condicionada. La repetición con el script nuevo dio 151 palabras para la misma configuración. Esa diferencia muestra
variación entre ejecuciones. Los archivos anteriores se conservan sin cambios.

### Tabla comparativa

| Métrica | base condicionado | base sin condicionar | small condicionado | small sin condicionar |
|---|---|---|---|---|
| Tiempo total | 42,5 s | 29,7 s | 29,3 s | 19,9 s |
| Transcripción | 41,1 s | 28,4 s | 22,9 s | 17,6 s |
| Velocidad real (600 s / transcripción) | 14,6× | 21,1× | 26,3× | 34,1× |
| Pico de memoria del proceso Python | 509,3 MB | 503,2 MB | 755,8 MB | 756,1 MB |
| RAM libre antes / después | 3587 / 3608 MB | 3621 / 3580 MB | 3451 / 3514 MB | 3558 / 3657 MB |
| Idioma detectado | es (0,975) | es (0,975) | es (0,953) | es (0,953) |
| Segmentos del motor | 18 | 32 | 29 | 30 |
| Palabras | 151 | 173 | 153 | 143 |
| Bloques SRT | 29 | 30 | 28 | 25 |
| Advertencias o errores | Ninguno | Ninguno | Ninguno | Ninguno |
| Solapes, desorden o bloques vacíos | 0 | 0 | 0 | 0 |

Las cifras de memoria vienen de `PeakWorkingSetSize` dentro del proceso. El muestreo externo cada segundo queda por
debajo (small: 689 MB y 634 MB), porque no captura picos breves. Para `small` también se registró la carga del modelo
(1,58 s y 1,47 s) y la decodificación (4,71 s y 0,72 s). La primera decodificación fue más lenta, probablemente por caché
de disco en frío.

Las cifras de tiempo no son fiables todavía. Con la misma configuración, `base` tardó 46,8 s en la primera medición y
42,5 s en la repetición. Además, `small` tardó menos que `base` en esta muestra, lo contrario de lo que se esperaría por
tamaño del modelo. No hay suficientes repeticiones para afirmar cuál es más rápido.

### Evaluación cualitativa

No hay transcripción de referencia, así que no se calcula WER ni ninguna precisión porcentual. La revisión es manual.

**Mejoras de `small` frente a `base` (condicionada):**

- Puntuación y mayúsculas. Ejemplo, bloque 16: `anoche, buen día ¿Qué está haciendo?` frente a `noche, bueno, el día,
  que está haciendo,` en `base`.
- Frases más coherentes en varios bloques. Ejemplo, bloques 26 a 28: `small` escribe «¿el que le metió solo es uno? No,
  todos están lejos». `base` escribe «Susano, que ha revento solo sueno? Lo Tutu es San Devalio», donde aparecen términos
  sin sentido.
- `base` tiene más fragmentos sin sentido: «C -Cai, algunos tienen el mismo Cai, con un virus» (bloque 29) y «ahi
  waterproof» (bloque 24).

**Mejoras de `small` frente a `base` (sin condicionar):**

- `base` repite frases: «¿Caleces? ¿Caleces? ¿Caleces?» (bloque 23) y «¡Aquí no tienes el mes, ¿no? ¡Aquí no tienes el
  mes, ¿no?» (bloque 30). En la medición anterior de `base`, «a lo mejor» aparecía cinco veces.
- `small` repite también: «Va en todo, va en todo, va en todo» (bloque 10). Es un bucle menor, pero existe.

**Errores que se mantienen en `small`:**

- Palabras inventadas o nombres dudosos: «Oye Bruce» (bloque 1), «Valine» (bloque 1), «Oye Shisha» (bloque 20) y «Dale,
  jose» (bloque 21, en la variante sin condicionar). No se pueden verificar sin escuchar el audio.
- Frases rotas o mal reconocidas: «me he acabatido» (bloque 2), «Uy, goon, orrea» (bloque 8), «aronición» (bloque 13).
- Vocabulario de juego: «fusil» aparece bien en ambos modelos. «Munición» aparece en la variante sin condicionar de
  `small` y puede ser correcto o no; no se puede confirmar.

**Huecos comunes:** todas las versiones dejan sin texto el tramo de 25:31 a 30:34. Puede ser música, silencio o habla que
el filtro de voz descartó. No se puede separar el efecto del modelo sin revisar el audio.

**Tiempos:** en las cuatro variantes, las marcas son coherentes. Ningún bloque se solapa, no hay bloques vacíos y el
orden es correcto (comprobado con un script sobre los cuatro SRT).

### Impacto de rendimiento y memoria

- Memoria: `small` usó unos 250 MB más en el pico del proceso (756 MB frente a 503-509 MB, un 49 % más). Con 3,4 GB
  libres antes de cada ejecución, cabe en este equipo. La memoria de la hora completa no se midió.
- Tiempo: con los datos disponibles no se puede afirmar una diferencia. Una estimación lineal con el peor caso de cada
  modelo daría unos 2,8 min para `small` y 4,4 min para `base` en una hora. Es una estimación, no una medición.

### Recomendación técnica

`small` produce transcripciones más coherentes en esta muestra, con menos bucles y mejor puntuación, y el coste de
memoria (+250 MB) es asumible. Con una sola muestra de 10 minutos y sin referencia, la mejora no está cuantificada.
Recomiendo proponer `small` como modelo predeterminado, pero no cambiarlo todavía. Antes conviene:

1. Repetir la medición de tiempo al menos tres veces por modelo, para aislar la variación del equipo.
2. Crear una transcripción humana de 1 o 2 minutos del mismo tramo y calcular WER.
3. Probar un segundo tramo de otro video para no depender de una sola muestra.

El modelo predeterminado sigue en `base` (`CLIPPERAI_MODELO_WHISPER`), y el código no cambió.

### Implementado

- `data\models\whisper\small` descargado (483,5 MB). Se conserva `base`.
- `data\mediciones\transcripcion\medir_transcripcion_modelo.py`, script nuevo que parametriza el modelo.
- Resultados, SRT, segmentos y logs con prefijos `small_*` y `base_recheck_*` en `data\mediciones\transcripcion\`.
- Esta sección del informe y la entrada D-086 en `docs/decisiones.md`.

### Comprobado

- `small` cargado con `local_files_only` en las dos variantes. Estado `completado`, idioma `es`.
- Los cuatro SRT no tienen solapes, desorden ni bloques vacíos.
- El video original no cambió en ninguna ejecución.
- Los números de la tabla salen de los archivos `resultado_*.json` y de los muestreos CSV.

### Pendiente

- Repetir tiempos (mínimo tres ejecuciones por modelo).
- Transcripción de referencia de 1 o 2 minutos y WER.
- Segundo tramo de otro video.
- Decisión del usuario sobre el modelo predeterminado (D-086).
- Medir la hora completa solo después de decidir el modelo.

### No verificado

- Precisión numérica (WER). No hay referencia.
- Velocidad real en comparación entre modelos. La muestra es pequeña y la variación es alta.
- Memoria de la hora completa.
- Si las palabras «Bruce», «Valine», «Shisha» y «jose» son reales o inventadas.
- Calidad fuera de este tramo.

## Validación final de Whisper antes de elegir el predeterminado (2026-12-12, segunda ronda)

Esta ronda completa las mediciones de la sección anterior. Su alcance es limitado: el predeterminado no cambia, y el
usuario debe aprobar cualquier cambio (D-087).

### 1. Tres repeticiones por modelo (mismo tramo, variante condicionada)

Condiciones: mismo video (`Downloads\Warzone.mp4`), tramo 1406,0 s a 2006,0 s, 4 hilos, INT8, `vad_filter=True`
(valor fijo del adaptador), `word_timestamps`, mismo script (`medir_transcripcion_modelo.py`). Cada ejecución es un proceso
nuevo: el modelo no estaba cargado en memoria y se leyó del disco. Los archivos del modelo no cambiaron.

| Ejecución | Tiempo total | Carga del modelo | Transcripción | Pico del proceso | RAM libre antes / después | Palabras | Bloques SRT |
|---|---|---|---|---|---|---|---|
| base, 1 | 34,33 s | 0,64 s | 32,86 s | 509,8 MB | 3524 / 3556 MB | 122 | 26 |
| base, 2 | 49,81 s | 0,80 s | 48,04 s | 509,0 MB | 3261 / 3171 MB | 155 | 29 |
| base, 3 | 27,32 s | 0,55 s | 25,83 s | 506,4 MB | 2561 / 2524 MB | 178 | 27 |
| small, 1 | 28,65 s | 1,38 s | 26,45 s | 756,1 MB | 3592 / 3346 MB | 153 | 28 |
| small, 2 | 35,72 s | 1,41 s | 33,49 s | 756,0 MB | 3231 / 2486 MB | 153 | 28 |
| small, 3 | 37,08 s | 3,55 s | 31,52 s | 756,0 MB | 1292 / 2073 MB | 153 | 28 |

Estadísticas sobre el tiempo total (3 ejecuciones por modelo):

| Medida | base | small |
|---|---|---|
| Media | 37,15 s | 33,82 s |
| Mediana | 34,33 s | 35,72 s |
| Mín / máx | 27,32 / 49,81 s | 28,65 / 37,08 s |
| Desviación estándar | 11,51 s | 4,53 s |
| Coeficiente de variación | 31 % | 13,4 % |
| Velocidad real (600 s / transcripción media) | 16,9× | 19,7× |

Lectura:

- La velocidad no separa los modelos con claridad. Las medianas se invierten respecto de las medias, y la dispersión
  de `base` es mucho mayor.
- La RAM libre del sistema varió entre 1,3 y 3,6 GB entre ejecuciones. La ejecución 3 de `small` empezó con 1,3 GB libres
  y su carga del modelo fue de 3,55 s, frente a 1,4 s en las otras. La presión de memoria del host afecta a los tiempos.
- El pico del proceso Python es estable: 506 a 510 MB para `base` y 756 MB para `small`.
- La salida de `base` no es reproducible: la misma configuración produjo 122, 155 y 178 palabras, y en la medición
  anterior dio 132 y 151. `small` produjo 153 palabras y 28 bloques en las tres ejecuciones. Esto no prueba calidad, pero
  sí que la salida de `small` es más estable.

### 2. Segunda muestra audiovisual: BLOQUEADA

No hay otro video de duración comparable en el equipo. Se buscaron en `Videos`, `Downloads`, `Desktop`,
`OneDrive\Desktop` y `C:\Jose`. Solo existen dos grabaciones de pantalla de 7,6 s cada una, con el mismo tamaño y duración
(probablemente duplicados). Un fragmento de 7,6 s no es comparable con 10 minutos. No se usaron.

Para cerrar este punto hace falta un video de unos 10 minutos con características distintas a Warzone (por ejemplo, habla
sin juego), y que el usuario indique su ruta.

### 3. Referencia humana y WER: PENDIENTE

No se fabricó ninguna referencia y no se usó una transcripción automática como referencia.

Procedimiento preparado: `data\mediciones\transcripcion\calcular_wer.py`.

- Normalización: minúsculas, se eliminan signos de puntuación y se conservan tildes y ñ.
- Cálculo: alineación de Levenshtein sobre palabras. WER = (sustituciones + eliminaciones + inserciones) / palabras de la
  referencia.
- Desempate: cuando dos alineaciones cuestan igual, el reparto entre sustituciones y eliminaciones más inserciones puede
  variar. El WER total no cambia.
- Prueba del script con tres casos calculados a mano: «hola a todos» frente a «hola todos esto» da WER 0,667 (2 errores
  sobre 3 palabras); «el perro come» frente a «El perro, come.» da 0,000; «a b c d» frente a «a x c» da 0,500. El script no
  se ha usado sobre datos de ClipperAI.

Para completar esta parte, una persona debe transcribir 1 o 2 minutos del tramo 1406 s a 2006 s (o un sub-tramo) con sus
tiempos. La hipótesis se toma de `resultado_*.json` y los SRT existentes.

### 4. Intervalo sin transcripción (25:31 a 30:34)

Tiempos de video: 1531 s a 1834 s. En el fragmento: 125 s a 428 s.

Análisis objetivo (ffmpeg, sin escucha humana):

- Volumen medio del intervalo: −18,3 dB. El fragmento completo tiene −21,2 dB. El intervalo no es silencio.
- Silencio de más de 1 s (umbral −35 dB): tres bloques de 1,5 s, 22,3 s y 2,6 s. Suman 26,4 s de 183 s (14 %).
  El bloque de 22,3 s va de 68 s a 90 s del intervalo (video 1599 s a 1621 s).
- Quedan unos 157 s con sonido. Eso no indica si es voz, música, efectos del juego o ruido.

Archivo para escuchar: `data\mediciones\transcripcion\intervalo_25m31_30m34.wav` (mono, 16 kHz, 5,6 MB).
Es una copia extraída del original, que no se modificó.

**Resultado de la escucha humana: PENDIENTE.** Hace falta que alguien escuche el archivo y anote si hay voz inteligible.
Mientras tanto, no se afirma ni que sea música ni que el VAD haya descartado habla.

Una prueba posible, si se decide: transcribir este mismo intervalo con `vad_filter` desactivado, solo como diagnóstico y sin
tocar el adaptador global. No se hizo en esta ronda.

### 5. Recomendación en este momento

No hay base suficiente para elegir un predeterminado definitivo. Con los datos actuales:

- `small` es más estable en la salida (153 palabras en tres ejecuciones) y tiene mejor puntuación y menos repeticiones en
  la muestra anterior.
- El tiempo no separa claramente los modelos.
- `small` usa unos 250 MB más de pico.
- Faltan la segunda muestra y el WER, que son los criterios que definió el usuario.

Recomendación provisional: mantener `base` como predeterminado hasta completar los puntos 2, 3 y 4.

### Implementado

- Tres ejecuciones por modelo con la variante condicionada (6 ejecuciones en total). Resultados en
  `data\mediciones\transcripcion\resultado_rep*_*_condicionado.json`.
- Script de WER `calcular_wer.py`, con su prueba de tres casos.
- Archivo WAV del intervalo para escucha.
- Entrada D-087 en `docs/decisiones.md`.

### Comprobado

- Las seis ejecuciones terminaron con estado `completado`, sin errores, y con `original_sin_cambios: True`.
- Las cifras de tiempo, memoria y palabras de las tablas salen de los JSON de cada ejecución.
- Los tramos de silencio del intervalo salen de `silencedetect` sobre el WAV exportado.
- El script de WER reproduce los tres casos de prueba.

### Pendiente

- Segunda muestra: el usuario debe indicar un video de unos 10 minutos distinto de Warzone.
- Referencia humana de 1 o 2 minutos y WER de ambos modelos.
- Escucha humana del intervalo 25:31 a 30:34.
- Decisión sobre el predeterminado (D-087).

### No verificado

- Calidad de `small` frente a `base` fuera de esta muestra. Todavía no hay WER.
- Si el intervalo sin texto tiene voz inteligible.
- Si la diferencia de velocidad es real. La variación de RAM del host afecta a los tiempos.
- Memoria de la hora completa.

## Integración con Generación de contenido y paquete ZIP (2026-12-12)

Decisiones: D-088 (contenido con transcripción) y D-089 (SRT por clip). El modelo predeterminado sigue en `base`.

### Diagnóstico de la arquitectura existente

- Tiempos: segmentos y palabras de `transcripciones` están en milisegundos absolutos del video, igual que
  `inicio_ms` y `fin_ms` de los candidatos. No hace falta convertir zonas de tiempo.
- Contenido (`contenido/`): `ContextoClip` solo contenía señales. El generador por plantillas no leía la transcripción.
- Paquete (`paquetes/`): el índice tenía fija la frase «no hay subtítulos disponibles». La fuente `transcripcion` ya
  estaba prevista en `ETIQUETA_FUENTE`, pero nada la producía.
- Migraciones: no fueron necesarias. Ninguna tabla nueva.

### Implementado

- `transcripcion/srt.py`: `recortar_al_intervalo`. Asigna segmentos o palabras a un clip por punto medio y ajusta los
  tiempos al intervalo.
- `transcripcion/repository.py`: `completadas_de_video`, `palabras_en_intervalo`.
- `transcripcion/service.py`: `de_intervalo` (cobertura completa, parcial o ninguna), `textos_del_intervalo`,
  `subtitulos_del_intervalo` (solo con cobertura completa).
- `contenido/generadores.py`: `TranscripcionClip`, campo opcional `transcripcion` en `ContextoClip`, rama de texto con
  transcripción, versión 1.1.0. Sin transcripción, el resultado es el mismo de antes.
- `contenido/service.py`: el contexto lee la transcripción del intervalo. La huella excluye el campo cuando no hay
  transcripción.
- `candidates/service.py`: `detalle_candidato` incluye `video_id`. Solo se amplió la lectura.
- `paquetes/service.py`: `ClipIncluido.subtitulos`, cálculo al planificar, cifras en `resumen` y `entradas`.
- `paquetes/empaquetado.py`: `subtitulos/clip_NN.srt` dentro del ZIP solo si hay texto. El índice y el texto de cada clip
  indican si hay subtítulos.
- Pruebas: `tests/test_integracion_transcripcion.py` (18 pruebas nuevas: recorte, generador, persistencia, historial y
  SRT) y una prueba extremo a extremo en `tests/test_paquetes.py`. Helper `tests/ayudas_transcripcion.py`.

### Comprobado

- Pruebas de módulos afectados: 84 de 84 pasan (`test_integracion_transcripcion`, `test_contenido`,
  `test_contenido_api`, `test_paquetes`, `test_transcripcion`, `test_transcripcion_srt_audio`).
- Suite completa del backend: 668 pasan, 2 omitidas. Las dos advertencias de hilos en `test_videos_enlaces.py` ya
  estaban documentadas (codificación de la consola con `PYTHONUTF8=1`).
- Validación con video real: copia de la base de la medición de Warzone (transcripción completa del tramo 1406 s a
  2006 s, 28 bloques de base condicionada). Script `data\mediciones\transcripcion\validacion_integracion\validar_integracion_real.py`,
  resultado en `resultado_integracion_real.json`.
  - Candidato 1408 s a 1500 s (dentro del tramo): recibe texto de la transcripción, `fuente = transcripcion`, título
    «Fragmento 23:28–25:00 con audio transcrito» y SRT con tiempos relativos. El primer bloque empieza en `00:00:00,834`,
    que corresponde a `23:28,834` del video menos el inicio del clip (`23:28,000`).
  - Candidato 2100 s a 2180 s (fuera del tramo): sin transcripción, `fuente = senales`, sin SRT. Mismo comportamiento que
    antes.

### Riesgos y limitaciones

- El texto de la transcripción pasa a la descripción tal cual. La validación muestra errores del modelo base («maline»,
  «Uy gono», «rea la calado»). El aviso de reconocimiento automático es obligatorio, y la revisión manual antes de
  publicar sigue siendo necesaria.
- Pertenencia por punto medio: un elemento que cruza el límite de un clip se asigna a uno solo. Si el punto medio cae
  fuera del clip, la palabra o frase no aparece en ese clip.
- Solo se usa una transcripción por clip. Si un intervalo queda cubierto por dos transcripciones parciales, no se
  combinan y el clip recibe solo una de ellas.
- Los SRT se recalculan al descargar el paquete. Un paquete ya descargado no cambia.

### Pendiente

- Interfaz: la pantalla de revisión ya muestra el origen del texto y la vista previa del paquete muestra el número de
  subtítulos. Falta un indicador por candidato que diga si tiene transcripción y si tiene subtítulos disponibles. Requiere
  un campo nuevo en la API de contenido y verificación con `tsc` y ESLint.
- Validación con un ZIP real: el paquete con MP4 y SRT de un video real requiere exportar clips reales. Solo se probó con
  MP4 sintéticos generados por el escenario de pruebas.
- Transcripción de un candidato real: el candidato de prueba se insertó a mano. No se ejecutó el análisis de scoring sobre
  Warzone para generar candidatos reales con transcripción.
- Combinar transcripciones parciales para cubrir un intervalo.

### No verificado

- Calidad del texto citado en contenido frente a una transcripción humana. No hay referencia (ver WER pendiente).
- Comportamiento de la interfaz con transcripciones largas o con muchas palabras en el intervalo.
- Reproducción de los SRT en un reproductor de video.

### Estado del repositorio

- Scoring, detectores, selección de candidatos y `CLIPPERAI_MODELO_WHISPER` (predeterminado `base`) no se modificaron.
- No se descargaron modelos ni dependencias. No se crearon migraciones.
- Sin commits.

## Cierre de la integración: interfaz y validación con video real (2026-12-12)

Decisiones: D-088 y D-089 (sin cambios), y D-090 (estado de transcripción en la lista de candidatos). El modelo
predeterminado sigue en `base`. No se modificaron scoring, detectores ni selección.

### Implementado

- API: `GET /generaciones/{id}/candidatos` añade `transcripcion` (`disponible`, `cobertura`, `texto_suficiente`,
  `subtitulos`) y `contenido_fuente` a cada candidato. Carga por lote: sin consultas por candidato.
- Interfaz: dos etiquetas discretas en la tarjeta de cada candidato, con el estado de transcripción y el origen del
  texto (`contenido/service.py` → `candidates/router.py` → `lib/api/tipos.ts` → `revision.ts` → `PanelRevision.tsx`).
  Estilo `.chip-transcripcion` en `globals.css`. Si el backend no envía el campo, la etiqueta no aparece.
- Validación en carpeta aislada `data\validacion_publicacion` (no `data\clipperai.db`). Scripts en
  `data\mediciones\transcripcion\validacion_integracion\`.

### Flujo real ejecutado con Warzone.mp4

| Paso | Resultado |
|---|---|
| Importación y análisis (audio y video) | Ambos `completado` |
| Generación de candidatos (perfil gaming) | 25 candidatos: 10 propuestos y 15 rechazados por scoring. No se tocó el scoring |
| Revisión | Script: aceptados los 5 propuestos de mayor puntuación y descartado el de menor (id 10). Criterio del script, no de una persona |
| Transcripción del video completo (`base`) | `completado`. 226 segmentos, 1012 palabras, 170 bloques SRT, idioma `es` (0,983) |
| Exportación | 9 exportaciones `completado` (4 candidatos en original y vertical, 1 en original). El descartado devolvió 409 |
| Paquete ZIP | `completado`, 17 entradas, 123 424 636 bytes |

Estado de transcripción por candidato (endpoint nuevo):

| Candidato | Tiempo | Transcripción | Texto suficiente | Subtítulos | Fuente del contenido |
|---|---|---|---|---|---|
| 3 | 01:07–01:31 | completa | no | no | señales |
| 1 | 10:06–10:33 | completa | no | no | señales |
| 2 | 33:09–33:39 | completa | sí | sí | transcripción (luego editado a mano) |
| 4 | 34:39–34:59 | completa | sí | sí | transcripción |
| 5 | 42:39–43:08 | completa | no | no | señales |

Los candidatos 3 y 5 no tienen ninguna palabra en su intervalo, y el 1 tiene un solo segmento de 329 s que empieza antes
del intervalo y cuyo punto medio cae fuera (ver riesgos). Es decir, la falta de SRT es real.

### Comprobado

- Contenido del ZIP (`verificacion_zip.json`):
  - 17 entradas, sin duplicados, sin nombres inseguros y sin archivos vacíos.
  - Los 5 MP4 originales y los 5 verticales se leen con `ffprobe`. Original: 1280×720, 30 fps. Vertical: 1080×1920,
    30 fps. Duraciones: 24, 27, 30, 20 y 29 s, igual que el intervalo de cada candidato.
  - El SHA-256 de cada MP4 coincide con el registrado en la exportación.
- SRT:
  - `subtitulos/clip_03.srt`: 4 bloques, primer inicio 3460 ms. Coincide con la primera palabra de la base en ese
    intervalo (relativo al clip).
  - `subtitulos/clip_04.srt`: 2 bloques, primer inicio 14780 ms. Coincide igual.
  - Tiempos dentro de la duración del clip, sin solapes, UTF-8 con tildes.
- Contenido: `clip_04` cita el texto transcrito y lleva el aviso de reconocimiento automático. `clip_03` conserva la
  edición manual («Título escrito a mano», etiqueta `manual`). Los clips 1, 2 y 5 usan señales y avisan de que no hay texto.
- Índice: «Subtítulos: 2 de 5 clips.» Los clips sin SRT no tienen archivo.
- Descarga: el ZIP que sirve el proxy del frontend (`/api/backend/paquetes/1/archivo`, la misma ruta que usa la interfaz)
  es idéntico al generado (mismo SHA-256).
- Interfaz por proxy: `GET /api/backend/generaciones/1/candidatos?origen=propuesto` devuelve 10 propuestos, los 10 con
  `transcripcion` y 5 con `contenido_fuente`.
- Build: `tsc --noEmit`, `eslint` y `next build` pasan sin errores.
- Base principal (`data\clipperai.db`): sin cambios. Versión 4, 0 análisis, 6 videos.
- Suite de módulos afectados (candidatos, contenido, paquetes y transcripción): 150 de 150 pasan.

### Riesgos y limitaciones

- Whisper `base` escribe mal con frecuencia. El SRT de `clip_04` tiene «Saco, fraco» y «María», y el de `clip_03` tiene
  «¿Dóso uno?». Los números de clip del ZIP no coinciden con los ids de candidato de la tabla. La revisión humana antes de publicar sigue siendo necesaria.
- Segmentos anómalos: un segmento de 329 s («Ha hecho loco») cubre el candidato 1 y no tiene palabras. El punto medio lo
  asigna fuera del clip, así que no entra. Es correcto para este caso, pero un segmento así puede desplazar texto en otros
  intervalos. Revisar si conviene asignar por palabras en lugar de por segmento.
- Coste de la lista de candidatos: la carga de palabras es proporcional al video. No medido con videos de varias horas.
- Las decisiones de revisión fueron del script, no de una persona. El paquete contiene solo los cinco aceptados.

### Pendiente

- Verificación visual en el navegador. El navegador no arranca: Windows Control de aplicaciones bloqueó el archivo
  (`WinError 4551`). Pendiente: comprobar las etiquetas de la tarjeta, el estado de carga y error, y la descarga con clic.
- Revisión humana de las decisiones de candidatos antes de exportar en producción.
- Coste de la lista con videos de varias horas.
- Candidatos sin texto: decidir si se muestran como «sin transcripción suficiente» con más detalle.

### No verificado

- Reproducción de los MP4 en un reproductor de video. Solo se verificó con `ffprobe`.
- Lectura de los SRT en un reproductor.
- Calidad del texto frente a una referencia humana (WER pendiente, ver secciones anteriores).
- Candidatos generados con transcripción parcial: el video completo se transcribió, así que este caso no se probó con
  datos reales. Sí está cubierto por las pruebas sintéticas.

### Estado del repositorio

- Cambios sin commit. `HEAD` sigue en `78ff3c9`.
- Migraciones: ninguna en esta fase.
