# Informe: generación de contenido local para los clips de ClipperAI

**Fecha de la última actualización:** 2026-11-30
**Estado:** MVP de texto por señales integrado en la aplicación y validado en navegador contra una base temporal. Build de producción, typecheck, lint y 615 pruebas de backend en verde. Transcripción y modelo de lenguaje local siguen pendientes.

## 1. Resumen

- Se genera título, descripción, copy para redes y etiquetas a partir de señales medidas. Cada generación y cada edición manual crea una versión nueva, y las anteriores se conservan.
- Un texto por señales no describe lo que ocurre en el video. La interfaz, el texto y las pruebas lo indican.
- Regenerar con el mismo generador y los mismos datos produce el mismo texto. Solo cambia cuando cambian los datos o el generador.
- No se instaló ninguna dependencia ni se descargó ningún modelo. La transcripción sigue sin autorización.

## 2. Estado del repositorio al revisar

El trabajo de generación de contenido ya estaba en el árbol de trabajo, sin commit, al empezar esta revisión. Se revisó archivo por archivo contra las condiciones aprobadas. Hubo dos cambios de código:

- El título por plantilla dejó de nombrar una señal. Antes decía `Fragmento 00:15–00:45: Subida de volumen`, que se lee como un suceso. Ahora dice `Fragmento 00:15–00:45, marcado por señales técnicas`. Las señales siguen en la descripción, con la frase "Señales detectadas".
- Se corrigió el comentario de la migración 0010. Decía que las filas no se borraban por separado. Lo que hace el trigger es impedir `UPDATE`. Las filas solo se borran en cascada al borrar su candidato.

Otros hallazgos de la revisión:

| Tema | Hallazgo |
|---|---|
| Arquitectura | Backend Python 3.12.10 del `.venv`, FastAPI y SQLite. Un módulo por dominio. `contenido` lee candidatos solo mediante `candidates.service.detalle_candidato`. |
| Dependencias | Ninguna nueva. `faster-whisper` no está instalado (`backend\.venv\Lib\site-packages\faster_whisper` no existe). |
| Hardware | i7-1165G7, 4 núcleos y 8 hilos. RAM total 15,56 GB. RAM libre 2,86 GB al consultar en esta sesión. En la auditoría anterior era 3,3 GB. GPU integrada, sin CUDA. |
| Git | `frontend/tsconfig.tsbuildinfo` estaba modificado por ejecuciones previas de `tsc`. Se restauró a la versión versionada. Ver sección 8. |

## 3. Comparación de modelos de transcripción (decisión 1)

Los tamaños se confirmaron en esta revisión contra la API de Hugging Face, que lista cada archivo con su tamaño exacto en bytes. Los parámetros y la VRAM requerida vienen de la tabla de la ficha oficial de OpenAI (`github.com/openai/whisper`, README). La nota de precisión de los pesos viene de la ficha de Systran (`Systran/faster-whisper-small`, README).

| Modelo | Parámetros (OpenAI) | Descarga `model.bin` + tokenizer + vocabulario | VRAM requerida (OpenAI, referencia GPU) | Velocidad relativa (OpenAI, A100, inglés) |
|---|---|---|---|---|
| tiny | 39 M | 75.538.270 B + 2.663.100 B, unos **78 MB** | ~1 GB | ~10x respecto de `large` |
| base | 74 M | 145.217.532 B + 2.663.100 B, unos **148 MB** | ~1 GB | ~7x |
| small | 244 M | 483.546.902 B + 2.663.100 B, unos **486 MB** | ~2 GB | ~4x |

Notas:

- Los pesos de Systran están guardados en FP16 según su ficha. El proyecto los cargaría con `compute_type` INT8 al cargar el modelo. Esa cuantización no está probada en este equipo.
- La memoria de pesos INT8 es una estimación de un byte por parámetro: unos 40 MB, 75 MB y 245 MB. No es una medición. El consumo real incluye el runtime y los buffers de audio.
- Las velocidades de OpenAI se midieron en GPU A100 con inglés. No aplican a la CPU de este equipo. No hay cifra de CPU verificada.
- **Tiempo para una hora de video en este equipo: no verificado.** Hace falta medirlo con un video real.
- **Calidad en español: no verificada.** La ficha de OpenAI indica que el rendimiento varía mucho por idioma. Sin medición, solo se puede ordenar por tamaño: `small` > `base` > `tiny`.
- Almacenamiento: 486 MB para `small`, más la caché de Hugging Face. El disco C tenía 246 GB libres en la auditoría.
- Viabilidad: `tiny` y `base` caben en la RAM libre actual, pero con poco margen. `small` tiene 486 MB de pesos y un pico de memoria durante la transcripción sin medir. Con 2,86 GB libres, es el modelo más arriesgado.

Fuentes:

- [Systran/faster-whisper-tiny, listado de archivos](https://huggingface.co/api/models/Systran/faster-whisper-tiny/tree/main)
- [Systran/faster-whisper-base, listado de archivos](https://huggingface.co/api/models/Systran/faster-whisper-base/tree/main)
- [Systran/faster-whisper-small, listado de archivos](https://huggingface.co/api/models/Systran/faster-whisper-small/tree/main)
- [Systran/faster-whisper-small, README (FP16 y conversión)](https://huggingface.co/Systran/faster-whisper-small/raw/main/README.md)
- [openai/whisper, README (parámetros, VRAM y velocidad)](https://raw.githubusercontent.com/openai/whisper/main/README.md)

Decisión 1 pendiente: no se autoriza instalar faster-whisper ni descargar `small`. Nada se descargó ni se instaló.

## 4. Generación de texto por señales (decisión 2)

| Condición | Cómo se cumple | Comprobación |
|---|---|---|
| 1. No inventar sucesos | Las plantillas solo nombran características medidas. | Prueba que busca palabras de suceso (eliminación, ronda, victoria, enfrentamiento, conversación, etc.) en título, descripción y copy. |
| 2. No presentar señales como sucesos | El título no nombra ninguna señal. La descripción dice "Señales detectadas" y "No indican qué ocurre en la escena". | Pruebas de título, descripción y avisos. |
| 3. Descripciones conservadoras | Sin señales suficientes, estado `contexto_insuficiente`, sin texto. | Pruebas de contexto insuficiente. |
| 4. Diferenciar señales de transcripción | Campo `fuente` (`senales`, `transcripcion`, `ninguna`) y etiqueta en la interfaz. Solo `senales` se produce hoy. | Pruebas de fuente y de origen. |
| 5. Edición manual | Endpoint de ediciones y formulario en la interfaz. | Prueba de edición y de conservación de la versión anterior. |
| 6. Regeneración | Endpoint de generaciones y botón en la interfaz. | Prueba de regeneración con historial de tres versiones. |
| 7. Sin títulos genéricos presentados como análisis | Cada texto lleva el aviso "Texto basado en señales técnicas" y la etiqueta "Generado con señales técnicas". | Prueba de avisos y de API. |

Limitaciones de la condición 7: el título sigue siendo genérico, porque sin transcripción no hay nada más que decir. El aviso y la etiqueta son lo que lo distingue de un análisis.

## 5. Arquitectura (decisiones 3 y 4)

Registradas en `docs/decisiones.md` como D-079 (generador detrás de una interfaz), D-080 (historial inmutable) y D-081 (solo señales medidas).

| Archivo | Responsabilidad |
|---|---|
| `backend/app/db/migraciones/0010_contenido.sql` | Tabla `contenidos_clip` y trigger que impide modificar una fila. |
| `backend/app/modules/contenido/generadores.py` | Protocolo `GeneradorTexto`, `ContextoClip`, `TextoGenerado` y el generador `PlantillasSenales` 1.0.0. |
| `backend/app/modules/contenido/repository.py` | Lectura e inserción de versiones. No hace commit. |
| `backend/app/modules/contenido/service.py` | Generar, editar, historial y validaciones. Usa `GENERADOR_ACTIVO`. |
| `backend/app/modules/contenido/router.py` | Tres endpoints bajo `/api/v1`. |
| `backend/app/modules/candidates/service.py` | Función `detalle_candidato`, de solo lectura (se agregó). |
| `backend/app/main.py` | Registro del router de contenido. |
| `frontend/src/lib/proxy/destinos.ts` | Tres rutas nuevas en la lista blanca del proxy. |
| `frontend/src/lib/api/contenido.ts` | Cliente de la API de contenido y tipos. |
| `frontend/src/components/contenido/PanelContenido.tsx` | Panel con texto vigente, origen, avisos, edición, regeneración e historial. |
| `frontend/src/components/exportacion/PanelExportacion.tsx` | Botón "Contenido" por candidato que abre el panel. |

Endpoints:

| Método | Ruta | Resultado |
|---|---|---|
| GET | `/candidatos/{id}/contenido` | Versión vigente, historial y si está desactualizada. |
| POST | `/candidatos/{id}/contenido/generaciones` | 201. Crea una versión con el generador activo. |
| POST | `/candidatos/{id}/contenido/ediciones` | 201. Crea una versión manual. Valida título (1 a 120), descripción, copy y etiquetas. |

Errores: candidato no aceptado, 409. Candidato inexistente, 404. Datos inválidos, 422. Sin token de sesión, 401.

No se modificaron scoring, detectores, exportación ni los archivos MP4.

## 6. Persistencia

Migración 0010. Cada versión guarda la fuente, el generador y su versión, el perfil y su versión, el idioma, el estado, el texto, los avisos, las señales usadas y la huella de los datos medidos. La prueba de reinicio cierra la conexión, abre otra y lee el historial desde SQLite.

Un trigger impide `UPDATE` sobre una fila. Las filas se borran solo en cascada al borrar su candidato. Al borrar un video se borran sus candidatos (migración 0007) y, con ellos, su contenido. El proyecto no se puede borrar mientras tenga videos (`ON DELETE RESTRICT`, migración 0002). Esta cadena está en el esquema. No hay prueba de borrado en cascada.

## 7. Dependencias

Ninguna nueva. El generador usa solo la biblioteca estándar de Python.

## 8. Estado

### Implementado

- Migración 0010, módulo `contenido` (generador, repositorio, servicio, router), función de solo lectura en `candidates`, registro del router y las tres rutas del proxy.
- Cliente de API, panel de contenido y botón en la tabla de exportación.
- Títulos, descripciones, copy y etiquetas conservadores, con avisos y etiquetas de origen.
- Edición manual, regeneración e historial inmutable.

### Comprobado

| Qué | Cómo | Resultado |
|---|---|---|
| Suite completa del backend | `pytest` en segundo plano, con FFmpeg en el PATH de la sesión | 615 pasan, 2 omitidas, 0 fallan (229,6 s). Las omitidas son de la rama POSIX y de enlaces simbólicos sin privilegios, no de contenido. |
| Generación de textos | `test_contenido.py` y `test_contenido_api.py` | Pasa. |
| Ausencia de palabras de suceso | Prueba con lista fija de palabras, en título, descripción y copy | Pasa. |
| Título sin señal nombrada | Prueba de título, tras el cambio de esta revisión | Pasa. |
| Persistencia tras reinicio de conexión | Prueba con dos conexiones | Pasa. |
| Edición manual sin alterar la versión generada | Prueba de historial | Pasa. |
| Regeneración con historial de tres versiones | Prueba de historial | Pasa. |
| Historial inmutable | Prueba de `UPDATE` rechazado por el trigger | Pasa. |
| Funcionamiento sin conexión | Prueba con `socket` bloqueado durante la generación | Pasa. |
| Sin archivos nuevos en el directorio de datos | Comparación de archivos antes y después | Pasa. |
| Lint de los archivos del frontend | `eslint` sobre `components/contenido`, `lib/api/contenido.ts`, `PanelExportacion.tsx` y `lib/proxy/destinos.ts` | Código de salida 0. |
| Typecheck del frontend | `tsc --noEmit --incremental false` en segundo plano | Sin errores. El archivo de salida está vacío. El código de salida no se capturó, porque el arranque en segundo plano no lo devuelve. |

### Comprobado en build y navegador (sesión de cierre)

| Qué | Cómo | Resultado |
|---|---|---|
| Typecheck completo | `tsc --noEmit --incremental false`, código de salida capturado | Código 0. |
| ESLint sobre todo `src` | `eslint src` | Código 0. |
| Build de producción | `next build` en primer plano, con 4,18 GB libres | Código 0. Incluye la comprobación de TypeScript de Next. Ruta `/proyectos/[id]/videos/[videoId]/exportacion` generada. |
| Panel carga con datos | Navegador Edge headless (CDP) sobre `next start` en `127.0.0.1:3000`, backend en `127.0.0.1:8000` con base temporal | Botón "Contenido" visible en el candidato aceptado. Panel abre con "Todavía no hay texto". |
| Generación | Botón "Generar con señales" | Versión 1 con origen "Generado con señales técnicas" y avisos. |
| Edición | Formulario con 4 campos y "Guardar como nueva versión" | Versión 2 con "Escrito a mano". El título escrito aparece en el panel. |
| Regeneración | Botón "Regenerar con señales" | Versión 3 generada. |
| Historial | Desplegable "Historial (3 versiones)" | Lista las versiones 3, 2 y 1 con su origen y título. La API confirma tres filas. |
| Sin errores de consola, excepciones ni respuestas HTTP de error | Eventos CDP durante todo el recorrido | Ninguno. |

Captura del panel con datos: `panel_visible.png`, en el directorio temporal de la validación (fuera del repositorio).

Datos de la validación: una base temporal con un análisis sintético, generado con el helper de pruebas. No es un video real. La base real del usuario no se tocó. Los servidores de prueba se detuvieron al terminar.

### Pendiente

- Tiempo de transcripción y pico de memoria, con un video real. Sin autorización para instalar faster-whisper, no se puede medir.
- Validación con un video real y con varios candidatos. La validación usó un candidato sintético aceptado.
- Revisión de los contenidos de un candidato descartado o pendiente en el navegador. La regla está cubierta por pruebas de backend, no en navegador.

### No verificado

- Tamaño exacto del modelo INT8 en memoria y rendimiento de la cuantización en CPU.
- Calidad de transcripción en español para cualquier modelo.
- Ausencia de afirmaciones no respaldadas formuladas con otras palabras. La prueba solo busca una lista fija.
- Borrado en cascada de contenido. El esquema lo define, pero no hay prueba que lo ejercite.

### Caché de TypeScript (`frontend/tsconfig.tsbuildinfo`)

- Es un archivo generado por TypeScript 5.9.3 en modo incremental. Está versionado en Git desde el commit inicial.
- Contiene la lista de archivos fuente, sus huellas y las opciones de compilación. No contiene código ni configuración funcional.
- La versión modificada solo añadía archivos fuente que ya estaban en el árbol y reordenaba cachés internos.
- Se restauró con `git restore`. Cada `tsc` incremental o `next build` lo vuelve a modificar. Para evitar cambios en cada build, hace falta decidir si dejar de versionarlo. Eso es una decisión aparte.

Este trabajo no tiene commit. Los commits los hace Jose.

## 9. Limitaciones

- Sin transcripción, los títulos no dicen lo que ocurre en el clip. Quien quiera títulos con contexto debe escribirlos a mano o esperar a la transcripción.
- La regeneración con los mismos datos y el mismo generador produce el mismo texto. Para ver un texto distinto hay que cambiar los datos o el generador.
- Con la RAM libre actual, `small` es el modelo más arriesgado.

## 10. Próximo paso recomendado

1. Jose decide si autoriza faster-whisper y el modelo `small`. Con esa autorización se miden tiempo y memoria con un video de una hora.
2. Decidir si `frontend/tsconfig.tsbuildinfo` deja de versionarse. Es una decisión de repositorio, no de este MVP.
3. Después de la transcripción: subtítulos SRT y textos con contexto, marcados como `transcripcion`.
4. Un modelo de lenguaje local solo después de medir la transcripción, y comparado con las plantillas sobre la misma validación.
