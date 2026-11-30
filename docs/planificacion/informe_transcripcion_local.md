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
