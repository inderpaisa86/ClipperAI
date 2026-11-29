# ClipperAI: Plan definitivo del MVP

**Fecha:** 2026-11-28
**Estado:** Propuesta. Pendiente de aprobación. No se ha modificado código, dependencias, modelos ni configuración.
**Base verificada:** repositorio `C:\Jose\ClipperAI`, rama `main`, último commit `0f43550 Modulo 2 Fase 4`.
**Documentos relacionados:** `docs/arquitectura.md` (v1.6), `docs/decisiones.md` (hasta D-062), `docs/senales.md`, `docs/validacion/matriz_validacion_detectores.md` (borrador sin versionar) y el informe de auditoría `C:\ClipperAI\auditoria\auditoria_mvp.md` (existe, está fuera del repositorio).

**Objetivo que guía el plan:** entregar un video de aproximadamente una hora y recibir entre 5 y 10 clips que valga la pena publicar, con subtítulos, título y descripción, listos para exportar.

## 0. Cómo leer este documento

| Estado | Significado |
|---|---|
| **Implementado** | Hay código en el repositorio. |
| **Probado** | Hay pruebas automáticas que lo cubren, o una fuente que cito. |
| **No probado** | Hay código, pero ninguna prueba lo cubre con material real. |
| **Pendiente** | No existe. |
| **No verificado** | No pude comprobarlo en esta revisión. |

Un dato marcado como **estimación** no está medido. Se mide en la etapa que lo indica.

---

## 1. Estado técnico actual

### 1.1 Qué verifiqué en esta revisión

| Comprobación | Resultado |
|---|---|
| Informe de auditoría | Existe en `C:\ClipperAI\auditoria\auditoria_mvp.md`. Su contenido coincide con lo que encontré en el código. |
| Git | `main`, último commit `0f43550`. Único cambio sin versionar: `docs/validacion/`. |
| Pruebas | `pytest --collect-only` recolecta **439** pruebas. **No las ejecuté.** La auditoría informa 84 pruebas puras pasando. La suite completa nunca se ha ejecutado. |
| FFmpeg | Existe en `C:\Users\inder\AppData\Local\Microsoft\WinGet\Packages\Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe\ffmpeg-9.1-full_build\bin\ffmpeg.exe`. **No está en el PATH de esta sesión** y no hay `CLIPPERAI_FFMPEG` definido. No ejecuté el binario. Que el backend lo resuelva en el equipo del usuario es **no verificado**. |
| Dependencias de IA | En `backend/.venv` solo hay `numpy` y `opencv-python-headless`. `faster-whisper`, `ctranslate2`, `onnxruntime` y `torch` **no están instalados**. |
| Equipo | 15,6 GB de RAM y 240 GB libres en `C:`. En esta sesión había unos 3,6 GB de RAM libres (relevante para R2). |
| Código leído | `plugins/contrato.py`, `composicion.py`, `main.py`, `jobs/tareas.py`, `modules/analisis/{service,router}.py`, `modules/vision/{parametros,service,analizador}.py`, `modules/audio/{analizador,tarea,senales}.py`, migraciones 0001, 0002 y 0004, `frontend/src/lib/proxy/destinos.ts` y `components/videos/DetalleVideo.tsx`. |

### 1.2 Funcionalidades

| Funcionalidad | Estado | Evidencia y límites |
|---|---|---|
| Importación de videos (referencia, validación, FFprobe, streaming con Range) | Implementado. Probado | `modules/videos/`, pruebas `test_videos_*`. `arquitectura.md` §17.3 cita una integración con un archivo de 911 MB. Un video de una hora con el flujo completo: **no probado**. |
| Cola de trabajos con proceso hijo, reclamo atómico, cancelación y recuperación | Implementado. Probado por pruebas | `jobs/`, `test_jobs_*`. Cola FIFO por `id` (`jobs/repository.py`). No ejecuté esas pruebas hoy. |
| Análisis de audio (`energia_audio`, `silencio`, `cambio_intensidad`) | Implementado. Probado con material sintético | `modules/audio/`. |
| Análisis visual (`brillo`, `movimiento`, `cambio_escena`) | Implementado. Probado con material sintético | `modules/vision/`. Rendimiento medido solo con un video sintético de 10 minutos (14,3 s). No se extrapola a una hora. |
| Análisis sobre un video real largo | No verificado | La matriz de validación cita 957 detecciones de escena en un video real de 56,9 minutos. No abrí esos datos ni sé cuánto tardó el análisis. |
| API para iniciar y consultar análisis | Implementado. Probado | `modules/analisis/router.py`. El proxy ya permite estas rutas. |
| Interfaz para iniciar un análisis | **Pendiente** | `DetalleVideo.tsx` solo reproduce y elimina. |
| Transcripción | Pendiente | No existe `modules/transcription/`. |
| Perfiles `automatico` y `gaming` | Pendiente | No existe `backend/app/perfiles/`. |
| Scoring, candidatos y selección | Pendiente | No existen `modules/scoring/` ni `modules/candidates/`. |
| Revisión de candidatos | Pendiente | El frontend tiene solo `/`, `/proyectos` y `/proyectos/[id]`. |
| Exportación de MP4, subtítulos, títulos y descripciones | Pendiente | No existe `modules/export/`. |

### 1.3 Problemas conocidos, comprobados en el código actual

| Problema | Estado hoy | Dónde lo comprobé |
|---|---|---|
| La `confianza` es una constante por método | **Sigue igual.** Audio y brillo 1,0; movimiento 0,6; escena 0,8. | `audio/senales.py`, `vision/parametros.py` |
| Los parámetros no se guardan | **Sigue igual.** `analisis` guarda solo `version_analizador`. El umbral de silencio se calcula en `consolidar()` y no se persiste. | `0004_analisis.sql`, `audio/senales.py` |
| `cambio_escena` sin histéresis | **Sigue igual.** La única condición es que pasen 2 s desde la detección anterior. No exige que el movimiento baje. | `vision/analizador.py`, líneas 145 a 150 |
| `cambio_intensidad` sin dirección | **Sigue igual.** Guarda `|Δ dB| / 24`. La dirección se puede recuperar de la serie `energia_audio`, que sí se guarda. | `audio/senales.py` |
| No hay detector de habla | **Sigue igual.** Lo cubrirá el VAD de la transcripción (Etapa 2). | Árbol de módulos |
| Pruebas sintéticas | **Sigue igual.** Hay integración con FFmpeg real (`test_audio_integracion.py`), pero no con grabaciones reales. | `backend/tests/` |
| Suite completa sin ejecutar | **Sigue igual.** | Auditoría y esta revisión |

### 1.4 Hallazgos nuevos

1. `proyectos` no tiene `perfil_id` ni `formato_salida`, aunque `arquitectura.md` §12 los menciona (migración 0001: solo `id`, `nombre`, `creado`). El perfil se guardará por generación de candidatos, no por proyecto.
2. La cola ejecuta un trabajo a la vez, en orden de creación. Basta crear los trabajos en orden. No hay motor de dependencias, así que cada trabajo comprueba sus requisitos al empezar (sección 2.3).
3. El proxy del frontend solo admite `GET`, `POST` y `DELETE`. Las rutas nuevas de revisión usarán `POST`.
4. `AGENTS.md` exige aprobación para librerías de edición de video o gráficos. El editor de límites será de campos numéricos y botones, sin línea de tiempo.
5. Hay discrepancias de documentación (README, conteo de pruebas, nombres de fase). No las corrijo aquí. Quedan como decisión pendiente (sección 11).

---

## 2. Arquitectura objetivo del MVP

### 2.1 Flujo de punta a punta

```
Usuario elige video + perfil
        │  POST /videos/{id}/procesamiento
        ▼
 Cola de trabajos (FIFO, uno a la vez, ya existente)
   1. analisis_audio        (existe)   → señales de audio
   2. analisis_video        (existe)   → señales visuales + fotogramas
   3. transcripcion         (nuevo)    → segmentos y palabras con tiempos
   4. generar_candidatos    (nuevo)    → scoring + candidatos + textos
        ▼
 Interfaz de revisión: ver, reproducir, ajustar, aceptar o descartar
        │  POST /videos/{id}/exportaciones
        ▼
   5. exportar_clips        (nuevo)    → MP4 + SRT + publicacion.txt
        ▼
 data/exports/<proyecto>/<video>/<generacion>/clip_NN_<id>/
```

El video original solo se lee. Todo lo derivado vive en `data/` y se puede regenerar, salvo las decisiones de revisión y los textos editados.

### 2.2 Módulos: qué se reutiliza y qué se crea

| Módulo | Estado | Función en el MVP |
|---|---|---|
| `core/`, `db/`, `jobs/` | Existen. Se reutilizan | Tres tipos de trabajo nuevos, registrados en `composicion.py`. Migraciones 0006 a 0009. |
| `plugins/contrato.py` | Existe | **Sin cambios de vocabulario.** El scoring calcula características derivadas, no señales nuevas. |
| `modules/videos/` | Existe. Se reutiliza | Streaming para la revisión. `datos_para_analisis` y `ruta_para_analisis` para el render. |
| `modules/audio/`, `modules/vision/` | Existen. Cambio mínimo | Persistir parámetros y umbral (Etapa 1). No se reescriben. |
| `modules/analisis/` | Existe. Cambio pequeño | Guardar parámetros y métricas. Lectura de series con `serie_senales`. |
| `perfiles/` | Nuevo | `automatico.json`, `gaming.json`, modelo y cargador. |
| `modules/transcription/` | Nuevo | faster-whisper detrás de una interfaz pequeña. |
| `modules/scoring/` | Nuevo | Funciones puras. Sin base de datos. |
| `modules/candidates/` | Nuevo | Generación, límites, textos, revisión y ajustes. **Fusiona** `clips/` y `editing/` de `arquitectura.md` §5. |
| `modules/export/` | Nuevo | Render con FFmpeg, subtítulos y archivos de publicación. |
| `modules/procesamiento/` | Nuevo, pequeño | Crea los trabajos en orden y resume su estado para la interfaz. |

La fusión de `clips/` y `editing/` en `candidates/` se aparta de `arquitectura.md` §5. Se justifica porque en el MVP el estado de revisión y los límites ajustados son columnas del candidato, no un dominio aparte. Se registrará como decisión nueva.

Los módulos no leen tablas ajenas. `candidates` obtiene señales con `analisis.service`, texto con `transcription.service` y datos del video con `videos.service`.

### 2.3 Orquestación sin motor de dependencias

`POST /videos/{id}/procesamiento` crea en orden los trabajos que falten. Los análisis ya completos con la versión vigente se omiten, como hace hoy `analisis.service.iniciar`. Como la cola es FIFO y de un trabajo a la vez, `generar_candidatos` corre siempre después de los otros.

- `generar_candidatos` exige `audio` y `video` en estado `completado` con la versión vigente. Si falta alguno, falla con un mensaje claro.
- La transcripción es **opcional** para generar candidatos. Sin ella, el candidato no usa características de habla, se marca `sin_transcripcion` y no habrá subtítulos. La interfaz lo dice.

`GET /videos/{id}/procesamiento` devuelve el estado de cada etapa y su progreso, para el sondeo cada 2 s de D-010.

### 2.4 Almacenamiento

```
data/
├─ clipperai.db
├─ work/<video_id>/                       # regenerable (fotogramas existentes)
├─ models/whisper/<modelo>/               # nuevo: modelo descargado una vez
└─ exports/<proyecto_id>/<video_id>/<generacion_id>/
   └─ clip_<nn>_<candidato_id>/
      ├─ clip.mp4
      ├─ clip.srt
      └─ publicacion.txt                  # título, descripción y hashtags
```

Nada se guarda en `%TEMP%` de forma definitiva. Las rutas se construyen con `core/rutas.py` y se guardan relativas a `data/`. Las carpetas usan identificadores numéricos y no nombres del usuario, para evitar caracteres problemáticos en Windows.

---

## 3. Etapas de construcción

Las cinco etapas siguen tu estructura. El **orden de implementación** (sección 12) difiere del orden lógico: primero construyo un flujo completo sin transcripción y después agrego la transcripción. Es el componente más incierto y el único que exige instalar paquetes y descargar un modelo.

### Etapa 1. Preparación técnica

**Objetivo:** que cada análisis se relacione con su configuración y versión, y que la confianza no se presente como probabilidad.

| # | Cambio | Archivos |
|---|---|---|
| 1.1 | Guardar los parámetros de cada análisis y su hash. | **Crear** `backend/app/db/migraciones/0006_trazabilidad_analisis.sql` (añade a `analisis` las columnas `parametros_json`, `parametros_hash` y `metricas_json`, nulas en filas antiguas). **Modificar** `modules/analisis/service.py` (`reservar_para_trabajo` recibe los parámetros) y `repository.py`. |
| 1.2 | Parámetros de visión: `dataclasses.asdict(PARAMETROS_POR_DEFECTO)`. | **Modificar** `modules/vision/service.py`. Sin cambio de lógica. |
| 1.3 | Parámetros de audio: hoy son constantes de módulo. Se publican con una función `parametros_actuales()` que devuelve un diccionario, sin convertirlas en clase. | **Modificar** `modules/audio/service.py`. |
| 1.4 | Persistir el umbral de silencio por video en `metricas_json`. | **Modificar** `modules/audio/senales.py`, `audio/tarea.py` y `analisis.completar_consolidacion`. |
| 1.5 | Subir `audio` y `video` a `1.1.0`. Los resultados no cambian, pero todo análisis nuevo trae sus parámetros y los antiguos se rehacen (D-015). | **Modificar** `audio/analizador.py`, `vision/analizador.py`. |
| 1.6 | Definir `confianza` como "fiabilidad nominal del método, constante; no es una probabilidad". **El scoring no la usa.** La columna y el contrato no cambian. | **Modificar** `docs/senales.md` y el docstring de `plugins/contrato.py`. |
| 1.7 | FFmpeg y FFprobe: confirmar que el backend los resuelve. Si no, definir `CLIPPERAI_FFMPEG` y `CLIPPERAI_FFPROBE` en el equipo. | Configuración del usuario, no del repositorio. Requiere tu autorización. |
| 1.8 | Línea base con el video real de una hora: tiempo y memoria del análisis de audio y video con el worker real. | Sin código. Se lee de las marcas de tiempo de `trabajos`. |

**No hago en esta etapa:** reescribir detectores, añadir histéresis a `cambio_escena`, calcular SHA-256 de videos, completar etiquetas de Warzone ni cerrar la matriz v1.1.

**Por qué la histéresis no está aquí:** el scoring agrupa las detecciones de escena en episodios (sección 5.3). Esa capa cubre la repetición sin tocar el detector ni reanalizar. Si los resultados reales muestran que hace falta, es un cambio posterior a la versión `1.2.0`.

**Criterio de salida:**
- `parametros_json` y `metricas_json` poblados en un análisis nuevo, con el umbral de silencio legible desde la base.
- Migración con respaldo previo en `data/backups/` (práctica ya usada) y prueba de migración.
- Pasan las pruebas de `audio`, `vision` y `analisis`.
- Línea base de tiempo y memoria registrada para el video real.

### Etapa 2. Análisis de contenido y transcripción

**Objetivo:** texto con tiempos por palabra, detección de voz y datos de habla relacionables con los eventos.

| # | Pieza | Archivos |
|---|---|---|
| 2.0 | **Prueba de concepto aislada** antes de tocar el repositorio: instalar faster-whisper en un entorno virtual fuera del repositorio y medir `small` y `base` sobre 10 minutos del video real. Define modelo y `beam_size`. | Ninguno. Requiere tu autorización y descarga del modelo. |
| 2.1 | Persistencia. | **Crear** `0007_transcripcion.sql`: `transcripciones` (video, modelo, compute_type, idioma, versión, `parametros_json`, estado, trabajo), `transcripcion_segmentos` (inicio_ms, fin_ms, texto) y `transcripcion_palabras` (inicio_ms, fin_ms, palabra, probabilidad). |
| 2.2 | Motor: interfaz `MotorTranscripcion` con una implementación faster-whisper. Las pruebas usan un motor falso. | **Crear** `modules/transcription/motor.py`, `parametros.py` |
| 2.3 | Audio de entrada: FFmpeg por tubería a PCM float32, 16 kHz, mono, en bloques de 5 minutos. Misma forma de lanzar FFmpeg que `audio/energia.py` (lista de argumentos, sin shell). | **Crear** `modules/transcription/audio.py` |
| 2.4 | Servicio, tarea y consulta. Un segmento de trabajo por bloque, con confirmación atómica y recuperación como el resto de la cola. | **Crear** `service.py`, `tarea.py`, `repository.py`, `schemas.py`, `router.py` |
| 2.5 | Registro del tipo de trabajo `transcripcion`. | **Modificar** `composicion.py`, `main.py` |
| 2.6 | Proxy: `GET videos/{id}/transcripcion?inicio_ms&fin_ms`. | **Modificar** `frontend/src/lib/proxy/destinos.ts` |

**Parámetros previstos:** `vad_filter=True` (Silero VAD integrado), `word_timestamps=True`, `condition_on_previous_text=False`, idioma automático o fijado por el usuario, `beam_size` según la medición 2.0.

**Qué entrega:** palabras por segundo, fracción de voz, palabras con tiempo (subtítulos y ajuste de límites a final de frase) y texto para los textos de publicación.

**Criterio de salida:**
- Transcripción completa del video real con tiempos crecientes y dentro de la duración.
- Cancelar a mitad y reanudar conserva los bloques ya confirmados.
- Tiempo y memoria medidos y registrados en `arquitectura.md` §16.

### Etapa 3. Perfiles y selección de candidatos

**Objetivo:** perfiles JSON versionados y un scoring explicable.

| # | Pieza | Archivos |
|---|---|---|
| 3.1 | Modelo Pydantic con `extra="forbid"`, cargador y validación al arrancar. | **Crear** `backend/app/perfiles/modelo.py`, `cargador.py`, `automatico.json`, `gaming.json` |
| 3.2 | Características por segundo y normalización (funciones puras). | **Crear** `modules/scoring/caracteristicas.py`, `normalizacion.py` |
| 3.3 | Puntuación, puertas, niveles y razón textual. | **Crear** `modules/scoring/puntuacion.py` |
| 3.4 | Listado de perfiles: `GET /perfiles`. | En `modules/procesamiento/router.py` |

**Criterio de salida:** pruebas unitarias con series sintéticas (determinismo, normalización, puertas) y un perfil inválido rechazado al arrancar con un mensaje claro.

### Etapa 4. Generación y gestión de candidatos

| # | Pieza | Archivos |
|---|---|---|
| 4.1 | Persistencia de generaciones y candidatos. | **Crear** `0008_candidatos.sql` |
| 4.2 | Picos, expansión, límites y supresión de redundancia (funciones puras). | **Crear** `modules/candidates/generador.py`, `limites.py` |
| 4.3 | Textos sugeridos con plantillas. | **Crear** `modules/candidates/textos.py` |
| 4.4 | Servicio, trabajo `generar_candidatos`, repositorio, esquemas y API. | **Crear** `service.py`, `tarea.py`, `repository.py`, `schemas.py`, `router.py` |
| 4.5 | Orquestación y estado agregado. | **Crear** `modules/procesamiento/service.py`, `router.py`, `schemas.py` |
| 4.6 | Registro y rutas. | **Modificar** `composicion.py`, `main.py`, `frontend/src/lib/proxy/destinos.ts` |

**Criterio de salida:** el flujo sobre el video real produce candidatos con los campos de la sección 8, reproducibles (dos ejecuciones con la misma configuración dan el mismo resultado).

### Etapa 5. Revisión y exportación

| # | Pieza | Archivos |
|---|---|---|
| 5.1 | Interfaz de revisión (sección 9.1). | **Crear** `frontend/src/app/videos/[id]/revision/page.tsx`, `components/revision/*`, `lib/api/candidatos.ts`, `lib/api/procesamiento.ts` |
| 5.2 | Botón de procesamiento y progreso. | **Modificar** `components/videos/DetalleVideo.tsx`. **Crear** `components/procesamiento/PanelProcesamiento.tsx` |
| 5.3 | Subtítulos SRT a partir de palabras. | **Crear** `modules/export/subtitulos.py` |
| 5.4 | Constructor de comandos FFmpeg (función pura que devuelve una lista de argumentos). | **Crear** `modules/export/render.py` |
| 5.5 | Servicio, trabajo `exportar_clips` (un segmento por clip), repositorio y descarga. | **Crear** `modules/export/service.py`, `tarea.py`, `repository.py`, `schemas.py`, `router.py` |
| 5.6 | Persistencia de exportaciones. | **Crear** `0009_exportaciones.sql` |

**Criterio de salida:** exportar los clips aceptados del video real. Los MP4 se reproducen, duran lo esperado y el original queda idéntico.

---

## 4. Dependencias y modelos propuestos

### 4.1 Dependencias nuevas

| Paquete | Para qué | Etapa | Estado |
|---|---|---|---|
| `faster-whisper` (backend) | Transcripción local (D-002) | 2 | **Requiere tu autorización.** |
| Frontend | Ninguna | | La revisión usa el elemento `<video>` del navegador y campos numéricos. |

faster-whisper arrastra sus propias dependencias (según su [página de PyPI](https://pypi.org/project/faster-whisper/): el motor CTranslate2 y la descarga de modelos desde Hugging Face Hub). La lista exacta y su compatibilidad con Python 3.12 en Windows y macOS se confirman con una instalación de prueba en el entorno aislado de la etapa 2.0, **antes** de tocar `pyproject.toml` y `uv.lock`. Silero VAD viene integrado en faster-whisper.

**No propongo:** `torch`, embeddings, `sentence-transformers`, modelos de lenguaje ni librerías de interfaz o edición de video.

### 4.2 Modelos

| Modelo | Uso | Decisión |
|---|---|---|
| faster-whisper `small`, INT8, CPU | Transcripción por defecto | Aprobado en D-002. Se confirma con la medición 2.0. |
| faster-whisper `base`, INT8, CPU | Alternativa si `small` es lento | Configurable sin cambiar código (D-002). |
| Silero VAD (incluido) | Detección de voz | Se usa con `vad_filter=True`. |
| `medium`, `large-v3`, `turbo` | — | **No propuestos.** En una CPU de 4 núcleos sin GPU el tiempo probablemente sería inviable. **Estimación, sin medir.** |
| Modelo de lenguaje local (Ollama, llama.cpp) | Títulos y puntuación semántica | **Fuera del MVP.** Se deja una interfaz para añadirlo (secciones 7.6 y 11). |

**Descarga del modelo:** faster-whisper descarga el modelo desde Hugging Face la primera vez. Es una descarga única que requiere internet. Propongo guardarlo en `data/models/whisper/` y cargarlo desde disco, sin red, en las ejecuciones normales. El video, el audio y la transcripción nunca salen del equipo.

---

## 5. Estrategia de análisis audiovisual

### 5.1 Principio

Cada señal es una pista, no un veredicto. La constante de confianza no se usa para decidir. El scoring combina varias pistas y mide cada una **frente al propio video**, porque el volumen y el movimiento "normales" cambian entre un gameplay, un podcast y una entrevista.

### 5.2 Rejilla de un segundo

Todas las señales se pasan a una rejilla de 1 s, que coincide con el muestreo visual (D-058). Un video de una hora son 3 600 posiciones por característica.

### 5.3 Características

| Característica | Fuente | Cálculo | Qué intenta capturar |
|---|---|---|---|
| `contraste_audio` | `energia_audio` | Nivel máximo por segundo menos la mediana local de ±45 s, en dB. | Un momento más fuerte que su entorno, no solo fuerte. |
| `salto_audio` | `energia_audio` | Subida de nivel respecto a 2 s antes. Solo subidas. | Ataque repentino. Recupera la dirección que `cambio_intensidad` no guarda. |
| `movimiento_relativo` | `movimiento` | Movimiento dividido por la mediana local de ±60 s. | Actividad inusual. En Warzone el 61 % de los segundos supera 0,35 según la matriz, así que un umbral absoluto no discrimina. |
| `episodios_escena` | `cambio_escena` | Detecciones con separación ≤ 4 s forman un episodio. Cuenta episodios. | Elimina la repetición cada 2 s por movimiento sostenido, sin tocar el detector. |
| `cambio_brillo` | `brillo` | Variación absoluta entre muestras. | Destellos y cambios de ambiente. Peso bajo. |
| `contraste_tras_silencio` | `silencio` + `energia_audio` | Silencio de al menos 1,5 s seguido de un aumento de energía en 3 s. | Pausa dramática o remate. |
| `densidad_habla` | Transcripción | Palabras por segundo, suavizado de 5 s. | Contenido hablado. |
| `palabras_clave` | Transcripción + perfil | Coincidencias con la lista del perfil, sin distinguir mayúsculas ni tildes. | Contexto semántico barato y editable. |

Las dos últimas valen 0 sin transcripción. Los pesos se renormalizan sobre las características disponibles y la generación registra cuáles fueron (`caracteristicas_disponibles`).

### 5.4 Normalización

Cada característica se lleva a 0 a 1 con los percentiles P50 a P99 del propio video, recortados. Así un video sin picos fuertes no queda por debajo de uno con muchos. El costo es que cualquier video tiene "sus mejores momentos". Para no forzar clips existen las **puertas absolutas** (sección 7.2).

### 5.5 Lo que esta estrategia no puede hacer

- No reconoce eventos del juego (por ejemplo, eliminaciones). Detecta "momentos con intensidad inusual", no "victorias".
- Sin modelo semántico, en podcasts y entrevistas distingue mal una frase brillante de un tramo animado. Se mitiga con densidad de habla y palabras clave, y se declara como límite (R6).

---

## 6. Diseño de perfiles JSON

### 6.1 Reglas

- Un archivo por perfil en `backend/app/perfiles/`, validado con Pydantic al arrancar. Los campos desconocidos se rechazan.
- **Sin lógica de juego en el motor** (AGENTS.md). Lo específico va en pesos, puertas y listas de palabras.
- `config_hash`: SHA-256 del JSON canónico (claves ordenadas, sin espacios). Cada generación guarda el perfil completo, su `version` y su `config_hash`. Cambiar un perfil no altera resultados anteriores y todo resultado es reproducible.
- `version` sube cuando cambia cualquier valor.
- Perfiles del usuario en `data/perfiles/`: fase posterior (arquitectura §10).

### 6.2 Esquema (`schema_version: 1`)

| Campo | Tipo | Regla |
|---|---|---|
| `schema_version` | entero | Debe ser `1`. |
| `id` | texto | `^[a-z][a-z0-9_]{0,31}$`, igual al nombre del archivo. |
| `version` | texto | Semver. |
| `nombre`, `descripcion` | texto | Se muestran al usuario. |
| `duracion_clip` | objeto | `minima_s`, `objetivo_s`, `maxima_s`, con `minima ≤ objetivo ≤ maxima`. |
| `contexto` | objeto | `antes_s` y `despues_s` que se intenta incluir. |
| `maximo_candidatos` | entero | De 1 a 20. |
| `separacion_minima_s` | número | Separación mínima entre clips. |
| `pesos` | objeto | Un número ≥ 0 por característica de 5.3. Suma > 0. Se renormaliza. |
| `puertas` | objeto | Condiciones absolutas mínimas (7.2). |
| `niveles` | objeto | `alta` y `media`: puntuación mínima de cada nivel. |
| `umbral_minimo` | número | Por debajo no se guarda candidato. |
| `palabras_clave` | lista de texto | Para la característica `palabras_clave`. |
| `plantillas_texto` | objeto | Plantillas de título y descripción, y `hashtags_base`. |

### 6.3 Ejemplos iniciales

Los valores son **hipótesis sin calibrar**. Se ajustan con material real y con las decisiones de revisión.

`backend/app/perfiles/gaming.json`:

```json
{
  "schema_version": 1,
  "id": "gaming",
  "version": "0.1.0",
  "nombre": "Gaming",
  "descripcion": "Gameplays y streams. Prioriza picos de audio y actividad visual inusual.",
  "duracion_clip": { "minima_s": 15, "objetivo_s": 30, "maxima_s": 45 },
  "contexto": { "antes_s": 8, "despues_s": 5 },
  "maximo_candidatos": 10,
  "separacion_minima_s": 30,
  "pesos": {
    "contraste_audio": 0.28, "salto_audio": 0.12, "movimiento_relativo": 0.18,
    "episodios_escena": 0.07, "cambio_brillo": 0.05, "contraste_tras_silencio": 0.05,
    "densidad_habla": 0.12, "palabras_clave": 0.13
  },
  "puertas": {
    "contraste_audio_minimo_db": 6,
    "movimiento_relativo_minimo": 1.5,
    "nivel_audio_minimo_dbfs": -45,
    "fraccion_silencio_maxima": 0.5
  },
  "niveles": { "alta": 70, "media": 50 },
  "umbral_minimo": 40,
  "palabras_clave": ["increíble", "no puede ser", "vamos", "clutch", "eliminado", "qué locura"],
  "plantillas_texto": {
    "titulo": "{frase}",
    "titulo_sin_texto": "Momento destacado {n}",
    "descripcion": "{frase}",
    "hashtags_base": ["#gaming", "#gameplay", "#shorts"]
  }
}
```

`automatico.json` difiere en estos valores (el archivo real contiene todos los campos):

```json
{
  "id": "automatico",
  "duracion_clip": { "minima_s": 20, "objetivo_s": 45, "maxima_s": 75 },
  "contexto": { "antes_s": 6, "despues_s": 4 },
  "pesos": {
    "contraste_audio": 0.20, "salto_audio": 0.05, "movimiento_relativo": 0.05,
    "episodios_escena": 0.10, "cambio_brillo": 0.05, "contraste_tras_silencio": 0.10,
    "densidad_habla": 0.30, "palabras_clave": 0.15
  },
  "puertas": {
    "contraste_audio_minimo_db": 4,
    "movimiento_relativo_minimo": 0,
    "nivel_audio_minimo_dbfs": -50,
    "fraccion_silencio_maxima": 0.4
  }
}
```

---

## 7. Estrategia inicial de selección y scoring

### 7.1 Curva de interés

Para cada segundo `t`:

```
S(t) = 100 × Σ peso_k × f_k(t)      con f_k entre 0 y 1 y Σ peso_k = 1
```

`S(t)` se suaviza con una ventana de 5 s. Es una suma ponderada de reglas explícitas, sin aprendizaje automático. Cada candidato guarda cuánto aportó cada característica (`desglose`).

### 7.2 Puertas absolutas

Un pico solo se vuelve candidato si cumple al menos una condición de actividad absoluta (el audio supera `contraste_audio_minimo_db` sobre su entorno, **o** el movimiento supera `movimiento_relativo_minimo` veces la mediana local) y además pasa estas dos:

- El nivel de audio no es inferior a `nivel_audio_minimo_dbfs`. Descarta silencios, menús y pistas en cero.
- La fracción de silencio dentro del clip no supera `fraccion_silencio_maxima`.

Esto evita forzar diez clips cuando el contenido no los tiene. Si hay menos momentos, se devuelven menos y se informa.

### 7.3 Niveles

`alta` ≥ 70, `media` ≥ 50, `baja` ≥ `umbral_minimo` (valores del perfil). La interfaz muestra por defecto `alta` y `media`. Los de nivel `baja` quedan plegados. No hay mínimo de cantidad.

### 7.4 Razón de selección

Se genera a partir de las contribuciones principales. Ejemplo: "Audio 11 dB sobre su entorno; movimiento 2,3 veces la mediana local; habla continua con 2 palabras clave". Es texto de plantilla, no la explicación de un modelo.

### 7.5 Textos de publicación

Interfaz `GeneradorTextos` con una implementación por plantillas:

- **Título:** la frase de la transcripción dentro del clip con más palabras clave y energía, recortada a 60 caracteres en límite de palabra. Sin transcripción, la plantilla `titulo_sin_texto`.
- **Descripción:** la misma frase más una segunda frase si existe, y los `hashtags_base` del perfil.
- **Calidad esperada:** correcta para revisar y editar, no redacción pulida. La interfaz permite editar ambos campos.

### 7.6 Límites reconocidos

- Los pesos son hipótesis. No hay evidencia de que den clips publicables en un video distinto de Warzone.
- Cada decisión de aceptar o descartar se guarda con el desglose del candidato. Sirve para calibrar los pesos más adelante, sin entrenar un modelo.
- Mejoras posteriores, fuera del MVP: un puntuador semántico y un generador de textos con un modelo local, detrás de las interfaces `PuntuadorSemantico` y `GeneradorTextos`.

---

## 8. Generación de candidatos

### 8.1 Algoritmo (funciones puras y deterministas)

1. **Picos.** Máximos locales de `S(t)` separados al menos 10 s y con valor ≥ `umbral_minimo`.
2. **Puertas.** Se descartan los picos que no cumplen 7.2.
3. **Expansión.** El clip crece desde el pico mientras `S(t)` siga sobre el 50 % de la altura del pico (continuidad del evento). Se añade el contexto `antes_s` y `despues_s`.
4. **Duración.** Se ajusta al rango `minima_s` a `maxima_s`. Si el evento es más largo, se recorta alrededor del pico. Si es más corto, se amplía con contexto.
5. **Límites naturales.** El inicio retrocede hasta 3 s hacia el silencio o la pausa de habla más cercana, y con transcripción al comienzo de frase. El final se ajusta a fin de frase o pausa sin cortar una palabra. Sin transcripción solo se usa el silencio de audio. La longitud final nunca sale del rango del perfil.
6. **Redundancia.** Se ordenan por puntuación. Se descarta el candidato que se solape más del 30 % con otro de mayor puntuación o quede a menos de `separacion_minima_s` de otro ya elegido.
7. **Selección.** Hasta `maximo_candidatos`, por puntuación. Desempate por menor `inicio_ms`.
8. **Controles de publicabilidad.** Se registran: duración en rango, inicio y fin en pausa, silencio excesivo, existencia de audio y de transcripción. Un control fallido es una advertencia visible, no un descarte.

Un video sin pista de audio usa solo características visuales y lo indica.

### 8.2 Datos persistidos (migración `0008_candidatos.sql`)

`generaciones`, una por ejecución de `generar_candidatos`:

| Campo | Contenido |
|---|---|
| `id`, `video_id`, `creado`, `estado` | Identificación y estado. |
| `perfil_id`, `perfil_version`, `config_hash`, `config_json` | Perfil usado y su copia completa. |
| `versiones_json` | Versión y `id` de cada análisis usado (audio, video, transcripción) y `caracteristicas_disponibles`. |

`candidatos`:

| Campo | Contenido |
|---|---|
| `id`, `generacion_id`, `video_id` | Identificadores. |
| `inicio_ms`, `fin_ms` | Límites propuestos. Duración: `fin_ms - inicio_ms`. |
| `inicio_ajustado_ms`, `fin_ajustado_ms` | Límites ajustados por el usuario (nulos si no se tocó). |
| `puntuacion`, `nivel` | De 0 a 100, y `alta`, `media` o `baja`. |
| `razon`, `desglose_json` | Razón de selección y aporte de cada característica. |
| `eventos_json` | Eventos asociados: tipo, tiempo y valor de las señales dentro del clip (máximo 20). |
| `controles_json` | Controles de publicabilidad. |
| `tiene_transcripcion`, `texto_resumen` | Información de transcripción disponible. El texto completo se consulta por rango. |
| `titulo_sugerido`, `descripcion_sugerida`, `titulo`, `descripcion` | Sugeridos y editados. |
| `estado_revision`, `revisado` | `pendiente`, `aceptado` o `descartado`, y su fecha. |

Perfil y versión de configuración salen de la generación y se devuelven en cada candidato. Una regeneración crea una generación nueva y **no sobrescribe** las decisiones de la anterior.

### 8.3 API (todas bajo `/api/v1`)

| Método y ruta | Función |
|---|---|
| `GET /perfiles` | Perfiles disponibles. |
| `POST /videos/{id}/procesamiento` | Crea los trabajos en orden. Cuerpo: `{ "perfil_id": "gaming", "idioma": "auto" }`. |
| `GET /videos/{id}/procesamiento` | Estado y progreso por etapa. |
| `GET /videos/{id}/candidatos?generacion_id&nivel` | Lista (por defecto, la última generación). |
| `POST /candidatos/{id}/revision` | Cuerpo: `estado`, `inicio_ajustado_ms`, `fin_ajustado_ms`, `titulo`, `descripcion`. Se valida que el intervalo esté dentro del video y que `fin > inicio`. |
| `GET /videos/{id}/transcripcion?inicio_ms&fin_ms` | Segmentos y palabras del rango. |

---

## 9. Revisión y exportación

### 9.1 Interfaz de revisión

Ruta nueva `/videos/[id]/revision`. Elementos:

1. **Procesar:** selector de perfil, botón y barra de progreso por etapa (sondeo cada 2 s).
2. **Lista de candidatos** ordenada por puntuación, con nivel, razón, duración y advertencias.
3. **Reproducción:** el elemento `<video>` apunta a `/videos/{id}/stream` y salta al inicio del candidato, con un margen de contexto antes y después. Reutiliza el streaming con Range existente.
4. **Ajuste de límites:** campos de inicio y fin, botones de ±1 s y ±0,1 s, y "Reproducir desde aquí". Sin línea de tiempo (AGENTS.md).
5. **Subtítulos:** texto del rango, sincronizado con la reproducción.
6. **Aceptar o descartar**, y edición de título y descripción.
7. **Exportar:** selector de formato y de subtítulos, y botón que exporta los aceptados.

Si el navegador no puede reproducir el códec del original (ya contemplado en `DetalleVideo.tsx`), la vista usa un clip de previsualización generado con la misma función de render (R5).

### 9.2 Exportación

Trabajo `exportar_clips` con un segmento por clip, escritura en `*.tmp` y `os.replace`, como el resto de la cola.

| Aspecto | Propuesta |
|---|---|
| Corte | `-ss` antes de `-i` y `-t`, con recodificación (corte preciso). El original solo se abre para lectura, con la ruta validada por `videos.ruta_para_analisis`. |
| Video | `libx264`, `-preset veryfast`, `-crf 20`, `yuv420p`, `+faststart`. Sin aceleración por hardware en el MVP. |
| Audio | AAC 160 kb/s. |
| Formatos | `vertical_9x16` (1080×1920, por defecto) y `original`. El vertical pone el video completo al centro sobre un fondo desenfocado del mismo video, sin recorte ni seguimiento de caras. |
| Subtítulos | Archivo `.srt` siempre que haya transcripción. Opcionalmente quemados en el video con el filtro `subtitles`. Por defecto: archivo y quemados en vertical. |
| Argumentos | Lista de argumentos, nunca cadena de shell. La ruta del `.srt` se pasa relativa, con el directorio de trabajo del proceso en la carpeta del clip, para evitar el escape de `C:\` en el filtro. |
| Salida | `clip.mp4`, `clip.srt` y `publicacion.txt` (título, descripción y hashtags) en la carpeta de la sección 2.4. |

**Subtítulos:** se construyen con las palabras del rango, reajustadas al inicio del clip. Máximo 2 líneas y 42 caracteres por línea, duración mínima de 1 s y máxima de 6 s por bloque. El texto se escapa antes de escribirlo (AGENTS.md, regla del SRT).

### 9.3 Persistencia (`0009_exportaciones.sql`)

`exportaciones`: `id`, `candidato_id`, `formato`, `modo_subtitulos`, `inicio_ms` y `fin_ms` usados, `estado`, `ruta_mp4`, `ruta_srt`, `ruta_textos`, `tamano_bytes`, `argumentos_json` (reproducibilidad), `error`, `creado`. Las rutas son relativas a `data/`.

### 9.4 Garantías

- El original no se modifica, copia ni borra.
- Una exportación incompleta no deja un `clip.mp4` válido: el archivo definitivo aparece solo con `os.replace` después de que FFmpeg termine bien.
- Reexportar el mismo candidato crea una exportación nueva y no sobrescribe archivos de otra.

### 9.5 Rutas del proxy a agregar en `destinos.ts`

`GET perfiles`, `POST` y `GET videos/{id}/procesamiento`, `GET videos/{id}/candidatos` (parámetros `generacion_id`, `nivel`), `POST candidatos/{id}/revision`, `GET videos/{id}/transcripcion` (`inicio_ms`, `fin_ms`), `POST videos/{id}/exportaciones`, `GET exportaciones/{id}` y `GET exportaciones/{id}/archivo/{tipo}`. Cada una exige su entrada en la lista blanca y una decisión registrada (D-021).

---

## 10. Pruebas de aceptación

### 10.1 Pruebas automáticas por capa

| Capa | Qué se prueba | Material |
|---|---|---|
| Funciones puras (`scoring`, `generador`, `limites`, `subtitulos`, `render`) | Determinismo, normalización, puertas, picos, redundancia, límites, escape de SRT, reajuste de tiempos y lista de argumentos de FFmpeg (sin shell). | Series sintéticas |
| Perfiles | Validación de los dos perfiles, rechazo de campos desconocidos, pesos negativos y duraciones inconsistentes. Mismo JSON, mismo `config_hash`. | JSON de prueba |
| Migraciones 0006 a 0009 | Aplicar sobre una base con datos existentes y con respaldo previo, como `test_migracion_cancelado.py`. | Base temporal |
| Servicios y trabajos | Orquestación en orden, requisitos faltantes, cancelación, recuperación a mitad de transcripción o de exportación. | Motor de transcripción falso, FFmpeg real sobre un video corto sintético |
| API | Token, `Origin`, `Host`, validación de intervalos en `POST /candidatos/{id}/revision`, 404 y 409. | Cliente HTTP de prueba |
| Proxy | Cada ruta nueva permitida y las no listadas rechazadas. Vocabulario sin cambios. | Pruebas existentes del proxy |
| Frontend | `npm run typecheck`, `npm run lint` y `npm run build`. El repositorio no tiene un marco de pruebas de interfaz y no propongo añadirlo: la interfaz se verifica con un recorrido manual guiado (10.3). | Navegador |

Las pruebas con material real llevan una marca (`real`) y se omiten si no está definida la variable `CLIPPERAI_VIDEO_PRUEBA`. La suite completa se ejecuta por módulos mientras la memoria del equipo siga ajustada (R2).

### 10.2 Criterios de aceptación sobre el video real de una hora

| # | Criterio | Cómo se comprueba |
|---|---|---|
| A1 | Importación correcta del video largo. | Metadatos de FFprobe en la base. |
| A2 | Análisis completo sin alterar el original. | Tamaño, fecha de modificación y SHA-256 del original antes y después (una sola vez, por su costo). |
| A3 | Procesamiento estable. | Tres ejecuciones seguidas sin fallos. Interrumpir el backend a mitad y reanudar termina sin repetir bloques confirmados. |
| A4 | Resultados reproducibles. | Dos generaciones con el mismo perfil dan los mismos candidatos (mismos tiempos, puntuaciones y orden). |
| A5 | Tiempos válidos. | `0 ≤ inicio < fin ≤ duración` y duración dentro del rango del perfil, en el 100 % de los candidatos. |
| A6 | No depende solo de movimiento o volumen. | Prueba sintética: un tramo con volumen alto constante o movimiento sostenido **no** produce candidato. Otra: un tramo con mucho habla y volumen moderado alcanza el nivel `media`. En el video real se informa, sin exigirlo, el aporte de cada característica por candidato. |
| A7 | Redundancia reducida. | Ningún par de candidatos se solapa más del 30 % ni está a menos de `separacion_minima_s`. |
| A8 | Entre 5 y 10 clips cuando el contenido lo permita. | Se informa el conteo por nivel. Si hay menos de 5 de nivel `alta` o `media`, se informa y se muestra el resto como `baja`, sin forzarlos. |
| A9 | **Utilidad real.** | Tú revisas los candidatos y aceptas al menos 5 en un video de una hora (o más de la mitad si hay menos de 10). Es un criterio humano. Define si el MVP cumple su objetivo. |
| A10 | Exportación correcta. | `ffprobe` abre cada MP4. Duración dentro de ±0,5 s de lo esperado, un flujo de video y uno de audio, 1080×1920 en vertical. El `.srt` se lee y sus tiempos caen dentro del clip. |
| A11 | Persistencia. | Reiniciar el backend conserva candidatos, decisiones, ajustes, textos y exportaciones. |
| A12 | Errores manejados. | Para cada caso, un mensaje claro sin rutas del sistema ni trazas y un trabajo en estado coherente: FFmpeg ausente, original movido o borrado, video corrupto, cancelación en cada etapa, video sin audio, transcripción no disponible, perfil inválido y disco lleno. |
| A13 | Tiempos del flujo. | Se registran por etapa en el equipo de desarrollo. **No fijo un objetivo** hasta tener las mediciones 1.8 y 2.0. |

### 10.3 Recorrido manual de la interfaz

Con el video real: abrir, elegir perfil, procesar, ver el progreso, revisar un candidato, ajustar su inicio y fin, aceptar uno y descartar otro, editar el título, exportar y abrir los archivos resultantes. Se anota cada paso que requiera conocimientos técnicos. El flujo principal no debe exigirlos.

### 10.4 Evaluación opcional con material ya etiquetado

Si las etiquetas de los 45 clips de Warzone ya cerradas se pueden reutilizar, se puede medir cuántos clips que consideraste buenos aparecen entre los candidatos. **No es una condición de aprobación ni una nueva ronda de validación.** Si ese material no está disponible en un formato utilizable, se omite. No verifiqué su existencia.

---

## 11. Riesgos y decisiones pendientes

### 11.1 Riesgos

| # | Riesgo | Impacto | Mitigación |
|---|---|---|---|
| R1 | La transcripción es lenta en CPU. `small` INT8 en 4 núcleos podría tardar una fracción importante de la duración del video. **Estimación, sin medir.** | Tiempo total de procesamiento inaceptable. | Medición 2.0 antes de implementar. Alternativas: `base`, `vad_filter` para saltar silencios, o transcribir en segundo plano mientras el usuario revisa candidatos sin subtítulos. |
| R2 | Memoria ajustada (unos 3,6 GB libres en esta sesión). Whisper, FFmpeg y el navegador a la vez. | Fallos o lentitud. | Un trabajo a la vez (ya existe). Bloques de 5 minutos. Medir el pico en 2.0. Cerrar otras aplicaciones durante el procesamiento. |
| R3 | Pesos sin calibrar: los clips pueden no ser publicables. | Incumple el objetivo. | Puertas absolutas, razón visible, revisión humana, registro de decisiones para ajustar. Criterio A9. |
| R4 | FFmpeg no está en el PATH. | El backend no arranca el análisis. | Paso 1.7. |
| R5 | El navegador no reproduce el códec del original (por ejemplo, HEVC o MKV). **No sé qué formato tiene tu video.** | La revisión no se puede hacer. | Clip de previsualización generado con FFmpeg. |
| R6 | Podcasts y entrevistas: el scoring por reglas es débil sin modelo semántico. | Selección mediocre fuera de gaming. | Se declara como límite. Puntuador semántico local como mejora posterior. |
| R7 | El filtro `subtitles` de FFmpeg falla con rutas de Windows. | Subtítulos quemados rotos. | Ruta relativa con directorio de trabajo en la carpeta del clip. Prueba específica con rutas con espacios y tildes. |
| R8 | Instalación de faster-whisper: compatibilidad con Python 3.12 y descarga del modelo. | Etapa 2 bloqueada. | Prueba de instalación aislada antes de tocar el repositorio. El resto del flujo funciona sin transcripción. |
| R9 | Cortar el audio en bloques de 5 minutos puede truncar una palabra en la frontera. | Un error de texto cada 5 minutos. | Se acepta en el MVP y se mide. Solapamiento de bloques como mejora si el efecto es visible. |
| R10 | Subir las versiones de los analizadores obliga a reanalizar los videos de desarrollo. | Pérdida de resultados previos en `data/clipperai.db`. | Respaldo previo en `data/backups/` y reanálisis solo cuando tú lo inicies. La base de desarrollo no se borra ni se recrea. |
| R11 | La suite completa nunca se ha ejecutado. | Fallos ocultos. | Ejecutarla por módulos en el paso 1 y registrar el resultado. |
| R12 | El render vertical con fondo desenfocado puede ser lento en CPU. | Exportar diez clips tarde más de lo cómodo. **Estimación, sin medir.** | Medir con un clip; ofrecer `original` como alternativa rápida; evaluar Quick Sync después. |

### 11.2 Decisiones pendientes

| # | Decisión | Propuesta |
|---|---|---|
| D1 | Aprobar este plan y el orden de la sección 12. | Aprobar. |
| D2 | Autorizar instalar `faster-whisper` en un entorno aislado y descargar el modelo `small` desde Hugging Face. | Autorizar para la etapa 2.0. |
| D3 | Indicar el video de una hora para medir y aceptar. | Un gameplay y, si es posible, un podcast o entrevista. |
| D4 | Autorizar definir `CLIPPERAI_FFMPEG` y `CLIPPERAI_FFPROBE` en el equipo. | Autorizar, apuntando a la ruta de WinGet ya instalada. |
| D5 | Formato de salida por defecto: `vertical_9x16` con fondo desenfocado. | Aprobar. Mantener `original` como opción. |
| D6 | Subtítulos por defecto: archivo `.srt` siempre y quemados en el vertical. | Aprobar. |
| D7 | Fusionar `clips/` y `editing/` en `candidates/` (desvío de `arquitectura.md` §5). | Aprobar y registrarlo como decisión. |
| D8 | Títulos y descripciones por plantillas en el MVP y modelo de lenguaje local después. | Aprobar. |
| D9 | Corregir ahora README, conteo de pruebas y nombres de fase (solo documentación). | Hacerlo junto con la etapa 1. |
| D10 | Qué hacer con `docs/validacion/` (sin versionar) y la matriz v1.1. | Conservarla como referencia, sin cerrarla como requisito del MVP. |
| D11 | Aceptar que la calidad inicial de los perfiles es una hipótesis que se calibra con uso real. | Aceptar. |

Los commits los haces tú (AGENTS.md). Cada hito termina en un estado que se puede confirmar.

---

## 12. Orden de implementación

El orden minimiza el tiempo hasta un flujo completo y deja la transcripción, que es el mayor riesgo, para cuando el resto ya funciona. Los tamaños son relativos (S, M, L); no estimo días porque ninguna velocidad está medida.

| Paso | Contenido | Tamaño | Hito al terminar |
|---|---|---|---|
| 0 | Tu aprobación del plan (D1) y las autorizaciones que apliquen (D4). | | |
| 1 | **Etapa 1:** trazabilidad (migración 0006), semántica de `confianza`, FFmpeg, ejecución de la suite por módulos y línea base del video real. | M | Análisis reproducible y con parámetros guardados. |
| 2 | **Etapas 3 y 4 sin transcripción:** perfiles, scoring, generador, migración 0008, trabajo `generar_candidatos`, orquestación y API. | L | **Hito A:** candidatos del video real consultables por API, con perfil, razón y desglose. |
| 3 | **Etapa 5:** interfaz de revisión, exportación a MP4, `publicacion.txt` con textos por plantilla. Sin subtítulos aún. | L | **Hito B:** flujo completo de importación a exportación. |
| 4 | **Etapa 2:** prueba aislada (2.0), instalación autorizada, módulo de transcripción, y su integración en scoring, límites, subtítulos y textos. | L | **Hito C:** MVP completo con subtítulos. |
| 5 | Pruebas de aceptación de la sección 10 sobre el video real, informe y primera calibración de pesos con tus decisiones. | M | **Hito D:** informe de aceptación con estados Implementado, Probado, No probado y Pendiente. |

Puntos de control: me detengo y espero tu confirmación al terminar cada hito (A, B, C y D) y antes de instalar cualquier paquete. Si la medición 2.0 muestra que la transcripción es inviable en tu equipo, el producto sigue siendo útil sin subtítulos (hito B) y se reevalúa el modelo o el enfoque con datos.

Qué queda explícitamente fuera del MVP: entrenamiento de modelos, modelo de lenguaje, lectura del kill feed u otros analizadores específicos de un juego, línea de tiempo de edición, recorte inteligente con seguimiento de caras, perfiles del usuario, registro de preferencias y macOS.
