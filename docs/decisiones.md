# Registro de decisiones

Cada decisión tiene fecha, contexto, decisión y consecuencias. Una decisión nueva se agrega al final y no se borra. Si cambia, la entrada nueva indica cuál reemplaza.

---

## D-001. Stack principal
**Fecha:** sesión inicial
**Estado:** Aprobada

**Contexto.** ClipperAI es una aplicación local para Windows con procesamiento de video y transcripción.

**Decisión.** Next.js para el frontend. Python 3.12 con FastAPI para el backend. FFmpeg y FFprobe para multimedia. OpenCV para visión. faster-whisper para transcripción. SQLite para datos. PyTorch se incorpora en una fase posterior.

**Consecuencias.** La comunicación es REST sobre localhost. Los modelos se sustituyen mediante interfaces.

---

## D-002. Transcripción con faster-whisper
**Fecha:** sesión de decisiones técnicas
**Estado:** Aprobada

**Decisión.** Usar faster-whisper en lugar de la implementación original de Whisper. Modelo inicial `small`, CPU, cuantización INT8. El modelo se configura y puede cambiarse a `base` sin modificar código.

**Consecuencias.** Se mide el rendimiento con videos reales antes de confirmar el modelo.

---

## D-003. Visión sin Deep Learning en el MVP
**Fecha:** sesión de decisiones técnicas
**Estado:** Aprobada

**Decisión.** El MVP usa OpenCV con heurísticas: cambios de escena, movimiento, brillo y fotogramas representativos. Los analizadores se conectan mediante una interfaz común para incorporar modelos de Deep Learning después.

---

## D-004. Motor de selección multiseñal
**Fecha:** sesión de decisiones técnicas
**Estado:** Aprobada

**Decisión.** El motor combina señales audiovisuales. No depende de una sola técnica. Los analizadores se agregan sin modificar el núcleo.

---

## D-005. Producto universal con perfiles configurables
**Fecha:** sesión de decisiones técnicas
**Estado:** Aprobada, con ajuste en D-011

**Decisión.** ClipperAI no se limita a videojuegos. Los perfiles son configuración sobre un motor común.

---

## D-006. Hardware sin CUDA
**Fecha:** sesión de decisiones técnicas
**Estado:** Aprobada

**Decisión.** Optimizar para Intel Core i7-1165G7, 15,6 GB de RAM e Intel Iris Xe. No asumir CUDA ni GPU NVIDIA. Un trabajo pesado a la vez.

---

## D-007. Importación por referencia con copia opcional
**Fecha:** revisión de arquitectura
**Estado:** Aprobada

**Decisión.** Por defecto, la base de datos guarda la ruta original y el video no se duplica. El usuario puede elegir copiar el video a `data/media/`, en cuyo caso ClipperAI gestiona la copia.

**Consecuencias.** Hay que validar que el archivo original exista antes de procesarlo. Si se mueve o elimina, el video queda marcado como no disponible.

---

## D-008. Cola de trabajos en SQLite
**Fecha:** revisión de arquitectura
**Estado:** Aprobada

**Decisión.** La cola vive en SQLite con un worker propio. No se usan Celery ni Redis. Una tarea pesada a la vez, con progreso, cancelación y recuperación.

**Consecuencias.** Se evita un servicio adicional en Windows. El worker debe cuidar la recuperación explícitamente (ver `arquitectura.md`, sección 8).

---

## D-009. Gestor de dependencias Python con uv
**Fecha:** revisión de arquitectura
**Estado:** Aprobada. Instalación de uv y entorno del backend autorizados para la Fase 1.

**Decisión.** Usar uv con entorno virtual y archivo de bloqueo `uv.lock`.

---

## D-010. Progreso por polling
**Fecha:** revisión de arquitectura
**Estado:** Aprobada

**Decisión.** El frontend consulta el estado de los trabajos cada 2 segundos. SSE se evalúa después si hace falta más fluidez.

---

## D-011. Perfiles como datos, no como lista cerrada
**Fecha:** revisión de arquitectura
**Estado:** Aprobada. Reemplaza la lista de siete perfiles de la versión 1.0 del documento de arquitectura.

**Decisión.** Un perfil es un archivo JSON validado en `backend/app/perfiles/`. No existe una lista cerrada de perfiles. Para el MVP se incluyen `automatico` y `gaming`. `gaming` es el primer escenario de pruebas, con Warzone.

**Consecuencias.** Agregar un perfil no requiere cambios de código. Las detecciones específicas de un juego van en `plugins/` y no en el perfil.

---

## D-012. Organización del backend por dominio
**Fecha:** revisión de arquitectura
**Estado:** Aprobada

**Decisión.** Los módulos se organizan en `backend/app/modules/`. Un módulo no accede a las tablas de otro módulo y usa su servicio.

---

## D-013. Selección de archivos sin multipart
**Fecha:** revisión de arquitectura
**Estado:** Aprobada

**Decisión.** No se suben videos por `multipart`. La importación recibe una ruta, escrita por el usuario o elegida con un diálogo nativo abierto por el backend, y la valida.

---

## D-014. Seguridad de la API local
**Fecha:** revisión de arquitectura
**Estado:** Aprobada. Entrega del token confirmada mediante proxy de Next.js. La generación del token la hace el backend (ver D-018).

**Decisión.** La API valida `Origin` y `Host`, y exige un token de sesión por cabecera en todos los endpoints `/api/v1`. El token se genera en cada arranque y se entrega al servidor de Next.js, que lo usa en un proxy. El navegador no recibe el token.

**Confirmado.** El proxy de Next.js se prefiere frente a una cookie `httpOnly`, porque el token nunca llega al código que corre en el navegador.

---

## D-015. Recuperación por segmentos
**Fecha:** revisión de arquitectura
**Estado:** Aprobada

**Decisión.** El análisis se divide en segmentos con estado persistido. Las salidas se escriben de forma atómica. Al arrancar, solo se omiten los segmentos completados cuya salida existe, tiene el tamaño esperado y su versión de analizador sigue vigente.

---

## D-016. Módulos y archivos creados bajo demanda
**Fecha:** revisión de arquitectura
**Estado:** Aprobada

**Decisión.** No se crean archivos vacíos. Cada módulo incluye `router.py`, `service.py`, `repository.py` y `schemas.py` solo cuando la lógica los requiere.

---

## D-017. Compatibilidad multiplataforma
**Fecha:** revisión de Fase 1
**Estado:** Aprobada. El desarrollo inicial sigue en Windows. macOS no se instala ni se prueba todavía.

**Contexto.** ClipperAI debe poder ejecutarse en el futuro en Windows 10/11, macOS Intel y macOS Apple Silicon sin cambiar la arquitectura principal.

**Decisión.**

1. Plataformas objetivo: Windows 10/11 x64, macOS Intel (x86_64) y macOS Apple Silicon (arm64).
2. Todo acceso a archivos usa `pathlib`. No hay rutas absolutas ni letras de unidad en el código.
3. La configuración de rutas procede de variables de entorno (`CLIPPERAI_DATA_DIR`, `CLIPPERAI_FFMPEG`, `CLIPPERAI_FFPROBE`) o de valores por defecto relativos al repositorio.
4. `core/plataforma.py` detecta sistema operativo y arquitectura. Las decisiones que dependen de la plataforma se toman a partir de esa detección.
5. FFmpeg y FFprobe se resuelven en este orden: ruta configurada, luego `shutil.which`, y si ninguna funciona, un error con la instrucción de instalación de esa plataforma.
6. La aceleración por hardware se detecta en tiempo de ejecución consultando las capacidades de FFmpeg. No se fija por sistema operativo. Ejemplos: `h264_qsv` en Intel, `h264_videotoolbox` en macOS. Si no hay aceleración, se usa `libx264`.
7. Hay un script de arranque por plataforma: `scripts/arrancar_windows.ps1` y `scripts/arrancar_macos.sh`. Ambos solo inician el backend y el frontend, sin lógica de negocio.
8. No se usan dependencias exclusivas de Windows ni de NVIDIA. `uv.lock` resuelve para todas las plataformas.
9. Next.js, FastAPI y SQLite no tienen dependencias de sistema operativo.
10. Los scripts `.sh` usan finales de línea LF y los `.ps1` usan CRLF, según `.gitattributes`.
11. El archivo de token se crea con permisos restringidos en POSIX (`chmod 600`). En Windows se confía en los permisos del perfil de usuario, y se documenta esa limitación.
12. Las pruebas no dependen de rutas fijas. Usan directorios temporales.

**Apple Silicon (para fases futuras).** PyTorch puede usar el backend MPS en lugar de CPU. faster-whisper se basa en CTranslate2, que no usa Metal. La decisión sobre su aceleración se toma al probar en macOS.

**Consecuencias.** Cualquier cambio que introduzca una ruta de Windows, una llamada específica de Windows o una dependencia de CUDA debe rechazarse en revisión.

---

## D-018. El backend genera el token de sesión
**Fecha:** revisión de Fase 1
**Estado:** Aprobada. Modifica el punto 3 de la sección 7 de `arquitectura.md`.

**Decisión.** El backend genera el token al arrancar y lo escribe en `data/runtime/sesion.token`. Los scripts de arranque no generan el token.

**Motivo.** Un único generador de token funciona igual en cualquier plataforma. Evita duplicar la lógica en PowerShell y en shell.

---

## D-019. Autorización de la Fase 1
**Fecha:** revisión de Fase 1
**Estado:** Aprobada por el usuario. Superada en su parte de frontend por D-020.

**Decisión.** Se autoriza instalar uv con winget, crear el entorno virtual del backend y instalar sus dependencias de Fase 1: FastAPI, Uvicorn, Pydantic Settings, Pytest y HTTPX. No se instalan OpenCV, faster-whisper ni PyTorch hasta sus fases.

---

## D-020. Frontend Next.js y dependencias npm
**Fecha:** revisión de Fase 1
**Estado:** Aprobada por el usuario.

**Decisión.**

- Se autoriza instalar las dependencias npm del frontend.
- Versiones: Next.js 16.4.6 con App Router, React 19.3.1, TypeScript 5.9.3, ESLint con `eslint-config-next`.
- TypeScript se fija en la rama 5. La rama 7 existe, pero Next.js documenta soporte para la 5.
- No se incorpora ninguna librería de interfaz, gráficos ni edición de video. La interfaz usa CSS propio.
- El frontend usa el puerto 3000 y se enlaza a `127.0.0.1`.
- El estado del backend se consulta cada 2 segundos, según D-010.

**Consecuencias.** Cualquier librería de interfaz, gráficos o edición debe justificarse y pedirse por separado.

---

## D-021. Proxy del frontend con lista blanca y validaciones propias
**Fecha:** revisión de Fase 1
**Estado:** Aprobada por el usuario.

**Decisión.**

- El navegador solo llama a `/api/backend/*`. El Route Handler de Next.js reenvía al backend y añade el token.
- El token se lee del archivo de sesión en cada petición. No se cachea, porque cambia con cada arranque del backend.
- El proxy valida `Host`, `Origin` y `Sec-Fetch-Site` antes de reenviar. El backend también valida `Host` y `Origin`.
- Los destinos se listan explícitamente en `lib/proxy/destinos.ts`. Solo `GET salud` está permitido.
- Las variables de entorno del servidor no usan el prefijo `NEXT_PUBLIC_`.

**Motivo.** Sin validación en el proxy, cualquier equipo que alcance el servidor de Next.js podría usar el token indirectamente. El proxy es la única frontera del token, por eso se valida en ambos lados.

**Consecuencias.** Un endpoint nuevo requiere una entrada en la lista blanca y una decisión registrada. Las pruebas de integración de este registro se ejecutaron con `curl` y Microsoft Edge en modo headless.

---

## D-022. Selector nativo de archivos con respaldo de ruta escrita
**Fecha:** Módulo 1 (videos)
**Estado:** Aprobada por el usuario.

**Decisión.**

- El backend abre el selector del sistema desde `POST /api/v1/videos/seleccion`. En Windows usa `powershell.exe` con `System.Windows.Forms.OpenFileDialog`. En macOS usa `osascript` con `choose file`.
- Los comandos se construyen con listas de argumentos. En Windows el script se pasa en base64 con `-EncodedCommand`. Ningún dato del cliente entra en el comando.
- Solo puede haber un selector abierto a la vez. Un segundo intento responde 409. El tiempo máximo de espera es de 10 minutos.
- Si el usuario cancela, la respuesta es `{"ruta": null}`.
- El lugar de las ramas por sistema operativo es `core/dialogo_archivos.py`, además de `core/plataforma.py` y `core/herramientas.py`.
- En sistemas sin soporte, el endpoint responde 501. La interfaz ofrece siempre el campo para escribir la ruta.

**Limitación.** El diálogo no se puede probar sin interacción humana. Las pruebas automáticas simulan el proceso del sistema.

---

## D-023. Esquema SQLite inicial con migraciones versionadas
**Fecha:** Módulo 1 (videos)
**Estado:** Aprobada por el usuario.

**Decisión.**

- Las migraciones son archivos `NNNN_nombre.sql` en `backend/app/db/migraciones/`. La versión se guarda en `PRAGMA user_version`. Cada migración corre en una transacción junto con la actualización de su versión.
- `0001_proyectos.sql` crea `proyectos`. `0002_videos.sql` crea `videos`.
- En `videos`, `proyecto_id` es obligatorio y usa `ON DELETE RESTRICT`. La restricción `UNIQUE (proyecto_id, ruta_original)` impide registrar dos veces el mismo archivo en un proyecto, pero permite registrarlo en proyectos distintos.
- La columna `modo` y la columna `ruta_gestionada` de la versión 1.4 de la arquitectura no se crean todavía. Llegarán con la copia gestionada, que es una fase posterior.
- Cada módulo accede solo a sus tablas. `videos` valida el proyecto a través de `projects.service`.

**Consecuencias.** Cambiar el esquema requiere una migración nueva. No se editan migraciones ya aplicadas.

---

## D-024. Importación por referencia y validación del archivo
**Fecha:** Módulo 1 (videos)
**Estado:** Aprobada por el usuario. Modifica la frase sobre "directorios permitidos" de la sección 6 de `arquitectura.md`.

**Decisión.** Una referencia puede apuntar a cualquier ubicación que el usuario elija. El control se hace sobre el archivo, no sobre el directorio. Cada importación valida:

1. Ruta absoluta, sin byte nulo, de longitud máxima de 4096 caracteres.
2. Extensión admitida: `.mp4`, `.m4v`, `.mov`, `.mkv`, `.webm`, `.avi`.
3. El archivo existe, no es un enlace simbólico, no es un directorio y no está vacío.
4. Se puede abrir para lectura.
5. FFprobe lo lee y contiene una pista de video. Una carátula adjunta no cuenta como pista de video.

El archivo original nunca se copia, modifica ni elimina. Eliminar un video borra solo su fila en SQLite.

Si el original se mueve o se borra después de importarlo, el video aparece como no disponible. El registro se conserva.

**Revisión (tras validación manual del Módulo 1).** La comprobación original solo miraba el último componente de la ruta, y la disponibilidad y la transmisión seguían enlaces con `is_file()`. Esto permitía que un directorio intermedio convertido en enlace o junction (Windows) redirigiera la lectura a otro archivo. Se corrigió así:

- Se rechaza cualquier ruta con `..`.
- Se rechaza la ruta si ella misma o cualquier directorio padre es un enlace simbólico o un junction (`_contiene_enlaces`).
- La disponibilidad y la transmisión revalidan la ruta en cada uso (`_archivo_accesible`). Un enlace creado después de importar deja el video como no disponible y la transmisión responde 404.

**Consecuencias.** Las rutas que pasan por un enlace legítimo del sistema operativo también se rechazan. En macOS, por ejemplo, `/var` y `/tmp` son enlaces hacia `/private`. El selector nativo devuelve rutas reales, así que el caso normal no se ve afectado. Las pruebas cubren junctions (Windows) y enlaces a directorios (POSIX). Los enlaces a archivos siguen omitiéndose en Windows sin privilegios.

---

## D-025. Transmisión de video con HTTP Range propio
**Fecha:** Módulo 1 (videos)
**Estado:** Aprobada por el usuario.

**Decisión.**

- `GET /api/v1/videos/{id}/stream` responde 200 sin cabecera `Range`, 206 con un rango válido y 416 con un rango fuera del archivo o mal formado.
- Se admiten rangos `bytes=i-f`, `bytes=i-` y `bytes=-n`. Con varios rangos se sirve el archivo completo con 200.
- El archivo se lee en bloques de 1 MiB. Ningún paso carga el video completo en memoria.
- La respuesta lleva `Accept-Ranges: bytes`, `Content-Range` y `Cache-Control: no-store`.
- El tipo MIME sale de la extensión.

**Motivo.** `FileResponse` de Starlette no garantiza el manejo completo de rangos en todas sus versiones. Con un parser propio el comportamiento queda cubierto por pruebas.

---

## D-026. Ampliación del proxy: escritura, parámetros y límites
**Fecha:** Módulo 1 (videos)
**Estado:** Aprobada por el usuario. Amplía D-021.

**Decisión.**

- Métodos permitidos por destino: `GET`, `POST` y `DELETE`. Cada entrada de la lista blanca declara su método.
- Las peticiones que no son `GET` deben llegar con cabecera `Origin` permitida. Así se bloquea CSRF desde otras páginas.
- Los parámetros de consulta se validan por destino. Hoy solo `proyecto_id` en `GET /videos`, con enteros positivos. Cualquier otro parámetro responde 400.
- Los cuerpos `POST` deben ser `application/json` y pesan como máximo 64 KB. Más de eso responde 413. Un tipo distinto responde 415.
- Los archivos de video nunca pasan por el proxy como cuerpo de una petición. Solo la transmisión de salida viaja por el proxy, como flujo.

**Consecuencias.** Un endpoint nuevo con escritura o parámetros requiere su entrada en `lib/proxy/destinos.ts`.

---

## D-027. Conteo de videos por proyecto mediante servicio público de videos
**Fecha:** Mejora de proyectos y navegación
**Estado:** Aprobada por el usuario (opción A).

**Contexto.** La lista de proyectos necesita mostrar cuántos videos tiene cada uno. El dato vive en la tabla `videos`, que pertenece al módulo `videos`. D-012 prohíbe que `projects` lea esa tabla.

**Decisión.**

- `GET /api/v1/proyectos` y `POST /api/v1/proyectos` devuelven el campo `cantidad_videos` (entero, cero si el proyecto no tiene videos).
- `projects.service` obtiene el conteo llamando a dos funciones públicas de `videos.service`: `contar_por_proyecto` (un proyecto) y `contar_por_proyectos` (un diccionario con todos los proyectos, en una sola consulta). `projects.repository` no referencia la tabla `videos`.
- `videos.repository` ejecuta las consultas `COUNT`. Solo `videos` accede a su tabla.
- La dependencia entre los dos módulos es circular a nivel de importación (`videos.service` ya usaba `projects.service` para validar el proyecto). Se resuelve importando el módulo completo (`from app.modules.videos import service as videos`) y usando sus funciones solo en tiempo de llamada.

**Alternativas descartadas.**

- Que `projects` consulte `SELECT ... FROM videos`. Rompe D-012.
- Que el frontend pida los videos de cada proyecto para contarlos. Obliga a una petición por proyecto.

**Consecuencias.** El cambio es aditivo: no hay migración ni cambios en los datos existentes. Si algún día el conteo necesita filtrar por disponibilidad del archivo, esa lógica va en `videos.service`, no en `projects`.

---

## D-028. Conexiones SQLite por petición sin afinidad de hilo
**Fecha:** Corrección de estabilidad de la API
**Estado:** Aprobada por el usuario.

**Contexto.** La dependencia `obtener_conexion` es un generador síncrono. FastAPI ejecuta su parte de apertura y la de cierre en hilos del pool, que pueden ser distintos. Con `sqlite3` por defecto, el cierre en otro hilo lanza `ProgrammingError` y la petición responde 500. El fallo era intermitente y afectaba a todos los endpoints con la dependencia, incluido `GET /api/v1/proyectos`.

**Decisión.**

- `conectar` abre la conexión con `check_same_thread=False`.
- Invariante: cada conexión tiene un único dueño a la vez. Una petición crea su conexión, la usa y la cierra. Ninguna conexión se comparte entre peticiones ni se usa desde dos hilos simultáneamente.
- El endpoint de transmisión (`/stream`) solo usa la conexión antes de responder. El flujo posterior lee el archivo sin base de datos.

**Alternativas descartadas.**

- Convertir los endpoints a `async`. Obliga a reescribir todos los accesos y no evita la afinidad de hilo del cierre.
- Un pool de conexiones compartido. No hace falta para una aplicación local de un solo usuario y añade estado compartido.

**Consecuencias.** Un cambio futuro que comparta una conexión entre peticiones o entre hilos a la vez rompe el invariante. `backend/tests/test_conexion.py` reproduce el fallo original (crear y cerrar en hilos distintos, usar la conexión desde otro hilo) y verifica el cierre también ante errores.

---

## D-029. Cola de trabajos en SQLite con proceso hijo por trabajo
**Fecha:** Módulo 2, Etapa 0
**Estado:** Aprobada por el usuario. Implementación en la Etapa 1.

**Contexto.** La arquitectura situaba la cola en la Fase 2, pero no existía. Es prerrequisito del análisis de audio y video.

**Decisión.**

- Tablas `trabajos` y `segmentos_trabajo` en la migración 0003. Estados según la arquitectura, sección 9.1.
- **Reclamo atómico.** El worker toma un trabajo con `BEGIN IMMEDIATE` y `UPDATE ... WHERE id = ? AND estado = 'en_cola'`. Solo cuenta si la actualización afecta una fila. Al reclamar, guarda un `claim_token` (UUID aleatorio), el PID del proceso hijo y su hora de creación.
- **Token de ejecución (fencing).** Toda actualización de `trabajos` o `segmentos_trabajo` exige el `claim_token` vigente. Un proceso que perdió su reclamo no puede confirmar resultados.
- **Un trabajo pesado a la vez.** El worker reclama de a uno. Además, mantiene un bloqueo exclusivo del sistema operativo sobre `data/runtime/worker.lock`, para que dos instancias del backend no ejecuten trabajos a la vez. El bloqueo se implementa en `core/plataforma.py`.
- **Recuperación.** Antes de devolver un trabajo a `en_cola`, el sistema termina el proceso registrado. Verifica antes el PID y la hora de creación, para no matar un proceso reutilizado por el sistema. Si no logra terminarlo, el trabajo pasa a `fallido` con un error controlado y no se reasigna.
- **Gestión de procesos.** En Windows, el proceso hijo y su FFmpeg se asocian a un Job Object con `KILL_ON_JOB_CLOSE`, de modo que el cierre del padre los termina. En macOS y Linux se usa un grupo de procesos (`start_new_session` y `killpg`). Ambas implementaciones quedan detrás de `core/plataforma.py`.
- **Cancelación.** La API marca `cancelacion_solicitada`. El proceso hijo la revisa cada 10 segundos de video procesado o al cerrar cada bloque, no solo entre segmentos.
- **Latido.** El hijo actualiza `latido` cada 10 segundos. Un latido de más de 60 segundos se considera perdido.

**Alternativas descartadas.**

- Ejecutar el análisis en un hilo del proceso de la API. La memoria no se libera al terminar y un fallo de FFmpeg puede afectar a la API.
- Confiar solo en el estado de la base de datos, sin token de ejecución. Un proceso zombi podría confirmar resultados después de que otro proceso reasignó el trabajo.

**Consecuencias.** La garantía de no ejecución doble tiene tres capas: el reclamo atómico, el bloqueo del worker y el token. Un cambio que omita cualquiera de ellas rompe la garantía.

---

## D-030. Audio mediante tubería PCM sin WAV persistente
**Fecha:** Módulo 2, Etapa 0
**Estado:** Aprobada por el usuario.

**Decisión.**

- FFmpeg entrega PCM `s16le`, mono, 16 kHz, por la salida estándar. Python lee bloques de 1 MiB y calcula la energía RMS en ventanas de 200 ms.
- No se escribe WAV. Si la Fase 3 necesita WAV para faster-whisper, se genera entonces.
- Los silencios y la actividad se derivan de la serie de energía en un paso de consolidación al final, cuando ya están todos los segmentos. Así el umbral usa el video completo.
- Las invocaciones de FFmpeg usan `-nostdin`, `-protocol_whitelist file,pipe` y lista de argumentos. El stderr se escribe en un archivo temporal con tamaño máximo, para que nunca bloquee la tubería.

**Medición (Etapa 0).** Clip sintético de 120 s, 1080p, 60 fps. Audio completo en 0,15 s con 8 hilos. Cálculo estimado para una hora: unos 5 s.

---

## D-031. Video decodificado por FFmpeg y analizado con OpenCV
**Fecha:** Módulo 2, Etapa 0
**Estado:** Aprobada por el usuario.

**Decisión.**

- FFmpeg decodifica, reduce la tasa a 4 fps y escala a 320×180 en gris (rawvideo por tubería). OpenCV analiza en 160×90 y calcula escenas, movimiento y brillo.
- Se descarta `cv2.VideoCapture`. En Windows no maneja bien las rutas no ASCII, y no permite controlar la escala ni la tasa de muestreo durante la decodificación.
- Las miniaturas se codifican con `cv2.imencode` y se escriben con `pathlib`, no con `cv2.imwrite`, que falla con rutas no ASCII en Windows.
- Hilos de FFmpeg configurables. El valor por defecto se fija con la medición de la Etapa 0 y no se asume.
- La decodificación por hardware (QSV) no se usa en esta fase. En la medición fue más lenta (28,1 s frente a 15,5 s por CPU), porque obliga a descargar los fotogramas a memoria del sistema. Se revisa en otra fase con otra medición.

**Medición (Etapa 0).** Mismo clip de 120 s. Tiempo del flujo de video completo: 8,7 s con 8 hilos, 15,0 s con 4 y 21,8 s con 2. Decodificación sola con 4 hilos: 15,5 s. Con 4 hilos, el pico de memoria del FFmpeg hijo fue de 81 MB. El pico del proceso Python fue de 40 MB con 8 hilos, incluidos NumPy y OpenCV.

---

## D-032. Confirmación por segmento y recuperación de miniaturas
**Fecha:** Módulo 2, Etapa 0. Revisada a petición del usuario.
**Estado:** Aprobada por el usuario. Reemplaza, solo para señales y fotogramas, la verificación por archivo de salida de D-015.

**Decisión.** Secuencia por segmento:

1. Commit: el segmento pasa a `procesando` con el `claim_token`.
2. Análisis del segmento, sin escritura en base de datos.
3. Cada miniatura se escribe en `*.tmp` y se renombra con `os.replace`. El nombre es determinista: `data/work/<video_id>/fotogramas/<tiempo_ms>.jpg`.
4. Una sola transacción inserta las señales y las filas de `fotogramas`, y marca el segmento como `completado`. Verifica el `claim_token` en esa misma transacción.

**Recuperación cuando la miniatura existe, pero la transacción no llegó a confirmarse.**

- SQLite confirma o descarta la transacción completa. Nunca quedan señales ni filas parciales.
- El segmento sigue en `procesando`. Al recuperar, vuelve a `pendiente` y se reprocesa.
- Si el reprocesamiento genera un fotograma con el mismo `tiempo_ms`, sobrescribe el archivo anterior.
- Un archivo que quedó sin fila asociada se borra en un barrido previo a cada análisis del video. El barrido elimina en `data/work/<video_id>/fotogramas/` los archivos que no tienen fila en `fotogramas`. Solo corre cuando no hay otro trabajo activo, porque un único trabajo pesado está en ejecución a la vez (D-029).
- Si la confirmación falla por una excepción de Python, el proceso borra en su mismo flujo las miniaturas que escribió en ese segmento. Es un intento de limpieza, no una garantía. El barrido es la garantía.
- Al recuperar, un segmento `completado` se verifica contra sus filas. Si falta un archivo referenciado, el segmento vuelve a `pendiente`.

**Consecuencias.** La base de datos es el punto de verdad. Un archivo huérfano ocupa espacio hasta el siguiente barrido, pero nunca aparece en la API.

---

## D-033. Tiempos en milisegundos enteros
**Fecha:** Módulo 2, Etapa 0
**Estado:** Aprobada por el usuario.

**Decisión.** Los campos `inicio_ms`, `fin_ms` y `tiempo_ms` son enteros en SQLite y en la API. La arquitectura no fijaba unidad. Los enteros evitan errores de redondeo al comparar intervalos y al unir segmentos.

---

## D-034. Módulo `analisis` como dueño de sus datos
**Fecha:** Módulo 2, Etapa 0
**Estado:** Aprobada por el usuario.

**Decisión.**

- `modules/analisis/` es dueño de las tablas `analisis`, `senales` y `fotogramas`. Su migración es la 0004.
- `modules/audio/` y `modules/vision/` no tienen tablas, router ni repositorio. Implementan el contrato de `plugins/` y devuelven señales. Solo `analisis` escribe en la base de datos (D-012).
- `senales` referencia `analisis_id` en lugar de guardar el nombre del analizador. Así cada señal pertenece a una versión concreta del análisis.
- Clave `UNIQUE (video_id, analizador)` en `analisis`.
- Las claves externas con `ON DELETE CASCADE` son red de seguridad. El borrado real pasa por `analisis.service`, que también elimina archivos de `data/work/`.

---

## D-035. Dependencias de análisis: OpenCV headless y NumPy
**Fecha:** Módulo 2, Etapa 0
**Estado:** Aprobada por el usuario. Instalada en Etapa 0.

**Decisión.**

- Se agregan `opencv-python-headless` (5.1.0.95) y `numpy` (2.5.5) a `backend/pyproject.toml`. El lock queda en `backend/uv.lock`.
- No se instalan PyTorch ni faster-whisper en este módulo.
- No hay dependencias CUDA ni NVIDIA en el lock. El build de OpenCV reporta OpenCL, pero no CUDA.

**Verificado en Etapa 0.**

- `uv lock --check` pasa.
- Las ruedas incluyen Windows x64 (`win_amd64`), macOS arm64 (`macosx_15_0_arm64`) y macOS x86_64 (`macosx_15_0_x86_64`).
- La suite existente pasa completa: 106 pruebas, con 1 omitida por el enlace simbólico sin privilegios.

**Riesgo abierto.** Las ruedas de OpenCV para macOS requieren macOS 15 o posterior. Un Mac Intel con una versión anterior no tendrá rueda y uv intentaría compilar desde el código fuente. Eso no está verificado y bloquea el soporte de macOS Intel en este módulo. Se verifica cuando exista un equipo macOS disponible (D-017).

---

## D-036. Ampliación del proxy para análisis
**Fecha:** Módulo 2, Etapa 0
**Estado:** Aprobada por el usuario. Amplía D-026.

**Decisión.**

- Los parámetros `inicio_ms`, `fin_ms` y `limite` aceptan enteros mayores o iguales a cero. D-026 solo admitía positivos.
- El parámetro `tipo` tiene una lista cerrada de valores admitidos, que se valida en `lib/proxy/destinos.ts`.
- Las respuestas de imagen (`image/jpeg`) se reenvían solo para el destino de miniaturas. La lista blanca fija ese tipo de contenido para ese destino.
- Cada endpoint nuevo tiene su entrada en la lista blanca, con método y parámetros explícitos.

---

## D-037. Worker en el proceso de la API con bloqueo exclusivo
**Fecha:** Módulo 2, Etapa 1
**Estado:** Aprobada por el usuario al autorizar la Etapa 1.

**Decisión.**

- El worker es un hilo que el ciclo de vida de la aplicación arranca después de las migraciones. Se controla con `Configuracion.iniciar_trabajos` (por defecto activo). Las pruebas del cliente HTTP lo desactivan.
- Antes de ejecutar nada, el worker adquiere `data/runtime/worker.lock` con `plataforma.BloqueoExclusivo`: `msvcrt.locking` en Windows y `fcntl.flock` en POSIX. Si el bloqueo está ocupado, el proceso no ejecuta trabajos.
- El sistema operativo libera el bloqueo cuando el proceso termina, también ante una caída.
- Los trabajos pesados se ejecutan en procesos hijos (D-040). El worker solo supervisa, así que el hilo no realiza cálculo pesado.
- Los tipos `diagnostico_*` existen para verificar la infraestructura. No se pueden crear desde la API. Solo `service.crear`, llamado desde código del servidor, crea trabajos.

**Alternativa descartada.** Un worker en proceso separado. Añade gestión de procesos, y el trabajo pesado ya corre en un hijo.

---

## D-038. Reclamo atómico, token de ejecución e invariante de un trabajo activo
**Fecha:** Módulo 2, Etapa 1
**Estado:** Aprobada por el usuario al autorizar la Etapa 1.

**Decisión.**

- El reclamo se hace con `BEGIN IMMEDIATE` y un `UPDATE` condicionado a `estado = 'en_cola'` y a que no exista otro trabajo `ejecutando`. Solo cuenta si la actualización afecta una fila.
- Cada ejecución recibe un `claim_token` aleatorio de 128 bits. Latidos, progreso, confirmaciones de segmento, completado, fallo, cancelación y reencolado exigen ese token. Si no coincide, lanzan `ReclamoPerdido`.
- La tabla tiene un `CHECK` que relaciona `estado = 'ejecutando'` con `claim_token IS NOT NULL`. Una fila inconsistente no se puede guardar.
- Las pruebas cubren reclamo concurrente con ocho hilos, la imposibilidad de tener dos trabajos ejecutándose, y el rechazo de un token ajeno.

---

## D-039. Identidad de procesos y terminación verificada
**Fecha:** Módulo 2, Etapa 1
**Estado:** Aprobada por el usuario al autorizar la Etapa 1.

**Decisión.**

- La identidad de un proceso es su PID más su hora de creación. En Windows se lee con `GetProcessTimes`. En POSIX se lee con `ps -o lstart=` y `LC_ALL=C`.
- Un proceso solo se termina si su identidad actual coincide con la registrada. Si el PID se reutilizó, no se toca.
- En Windows, los descendientes se terminan solo si su hora de creación es igual o posterior a la del proceso raíz.
- El proceso hijo se registra a sí mismo con `os.getpid()`. En Windows, el intérprete de `venv` es un lanzador que crea el intérprete real como hijo, así que registrar el PID del lanzador daría una identidad incorrecta.
- Un trabajo sin PID registrado no se termina ni se reencola hasta que su latido supere el umbral de 60 s (D-042).

---

## D-040. Gestión de procesos con Job Objects y grupos de procesos
**Fecha:** Módulo 2, Etapa 1
**Estado:** Aprobada por el usuario al autorizar la Etapa 1. La rama POSIX no se ha verificado en macOS ni en Linux.

**Decisión.**

- **Windows.** El proceso hijo se crea con `CREATE_SUSPENDED | CREATE_NO_WINDOW`. Después se asigna a un Job Object con `JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE`, y se reanudan sus hilos. Cuando se cierra el último handle del job, el sistema termina todo lo que contiene. Si el backend cae, el sistema cierra el job y los procesos hijos desaparecen.
- **POSIX.** El proceso se lanza con `start_new_session=True`. El grupo se termina con `os.killpg` y `SIGKILL`.
- Al terminar un trabajo, el grupo se cierra: cualquier descendiente que siga vivo se termina. Así no quedan procesos huérfanos.
- Un proceso hijo que pierde su reclamo o que detecta que su padre ya no existe se termina con `os._exit`. En POSIX también mata su grupo.
- Toda la lógica del sistema operativo está en `core/plataforma.py`, según D-017.

---

## D-041. Cancelación idempotente y confirmaciones bloqueadas
**Fecha:** Módulo 2, Etapa 1
**Estado:** Aprobada por el usuario al autorizar la Etapa 1.

**Decisión.**

- Un trabajo en cola pasa a `cancelado`. Un trabajo en ejecución recibe `cancelacion_solicitada = 1`. Un trabajo en estado final no cambia.
- El proceso hijo detecta la cancelación en su latido (cada 10 s) o en cada verificación de su tarea. El worker también la vigila: si el hijo no sale en 15 s, termina el grupo.
- Completar un trabajo y confirmar un segmento exigen `cancelacion_solicitada = 0`. Un resultado tardío de un trabajo cancelado no se escribe.
- Cancelar dos veces produce el mismo resultado.

---

## D-042. Recuperación de trabajos interrumpidos
**Fecha:** Módulo 2, Etapa 1
**Estado:** Aprobada por el usuario al autorizar la Etapa 1.

**Decisión.**

- La recuperación corre al arrancar y cada 10 s cuando el worker está inactivo.
- Si el trabajo tiene PID e identidad registrados y el proceso sigue vivo, se termina primero. Si no logra terminarse, el trabajo se deja como está y se registra el error.
- Si el PID ya no existe o la identidad cambió, el trabajo se reencola de inmediato, siempre con el token observado.
- Si no hay PID registrado, el trabajo se reencola solo cuando su latido supera 60 s.
- Un trabajo con cancelación pendiente pasa a `cancelado`. Uno que ya se interrumpió 3 veces pasa a `fallido`.
- Los segmentos en `procesando` vuelven a `pendiente` al reencolar, o pasan a `fallido` si el trabajo termina.
- Al detener el backend de forma ordenada, el trabajo en curso vuelve a cola con `intentos` revertido en uno, porque el intento reclamado no llegó a ejecutarse. El `claim_token` se invalida y el segmento en `procesando` vuelve a `pendiente`. La parada no se evalúa contra el límite de intentos.
- Un fallo de la tarea o un proceso que termina sin confirmar consumen el intento. La recuperación de un proceso muerto también lo conserva.

---

## D-043. FFprobe con restricción de protocolos
**Fecha:** Módulo 2, Etapa 1
**Estado:** Aprobada por el usuario. Amplía D-024 en la parte de seguridad del Módulo 1.

**Decisión.** Cada invocación de FFprobe usa `-protocol_whitelist file`. Así un nombre con esquema, como `concat:` o `http:`, no puede leer otra fuente. Las pruebas comprueban que el argumento está antes de `-i` y que la lectura de un archivo local sigue funcionando.

---

## D-044. Persistencia de análisis y confirmación compartida con la cola
**Fecha:** Módulo 2, Etapa 2
**Estado:** Aprobada por el usuario al autorizar la Etapa 2.

**Contexto.** D-034 asigna al módulo `analisis` sus tablas, y D-032 exige que las señales, las filas de fotogramas y el estado del segmento se confirmen en una sola transacción. `jobs` es dueño de `segmentos_trabajo`, así que ningún módulo puede escribir en las tablas del otro.

**Decisión.**

- Migración `0004_analisis.sql` con tres tablas:
  - `analisis`: una fila por video y analizador (`UNIQUE (video_id, analizador)`), con `estado` (`pendiente`, `en_curso`, `completado`, `fallido`), `version_analizador`, `trabajo_id` y `error` (500 caracteres como máximo).
  - `senales`: `tipo`, `inicio_ms`, `fin_ms`, `valor` y `confianza` (entre 0 y 1). `UNIQUE (analisis_id, tipo, inicio_ms, fin_ms)`, para que reprocesar un segmento inserte con `INSERT OR IGNORE` y no duplique filas.
  - `fotogramas`: `tiempo_ms` y `ruta_relativa` a `data/`. `UNIQUE (analisis_id, tiempo_ms)`.
- `analisis.video_id` referencia a `videos` con `ON DELETE CASCADE`. `analisis.trabajo_id` referencia a `trabajos` con `ON DELETE SET NULL`.
- `jobs.service.confirmar_segmento` acepta un parámetro opcional `persistir`. Se ejecuta dentro de la misma transacción `BEGIN IMMEDIATE` que marca el segmento como `completado`. Si `persistir` falla, se deshacen las dos escrituras. `jobs` no conoce las tablas que escribe `persistir`.
- Las funciones de `analisis/repository.py` no hacen `commit`. Así no cierran la transacción de quien las llama.
- Un cambio de versión del analizador borra las señales y los fotogramas del análisis (D-015). Con la misma versión, un análisis fallido vuelve a `pendiente` y conserva sus resultados.
- Las miniaturas van en `work/<video_id>/fotogramas/<tiempo_ms>.jpg`. Se escriben en un `*.tmp` y se renombran con `os.replace`. Limitan su tamaño a 2 MiB y deben empezar con la cabecera JPEG.
- El barrido de miniaturas sin fila se hace dentro de una transacción `BEGIN IMMEDIATE`. Así un trabajo nuevo no puede empezar a escribir mientras se compara con la base. Si hay un trabajo ejecutándose, el barrido no corre.
- No hay endpoint de creación. `preparar_analisis` solo lo llama código del servidor.
- El vocabulario de tipos de señal se valida por formato (minúsculas, números y guion bajo, hasta 32 caracteres), no por lista cerrada. La lista concreta se fijará al implementar audio y visión. Agregar tipos no exige migración.

**Alternativas descartadas.**

- Que `analisis` escriba en `segmentos_trabajo` o que `jobs` escriba en `senales`. Rompe D-012.
- Confirmar el segmento primero y escribir las señales después, en otra transacción. Un fallo entre las dos dejaría un segmento completado sin datos.

**Consecuencias.** Un analizador nunca escribe en la base directamente. Devuelve su resultado al proceso del trabajo, y ese proceso lo pasa a `persistir`. Un cambio en `confirmar_segmento` que separe las dos escrituras rompe esta garantía.

---

## D-045. Contrato de analizadores, registro y API de consulta
**Fecha:** Módulo 2, Etapa 2
**Estado:** Aprobada por el usuario al autorizar la Etapa 2.

**Decisión.**

- `app/plugins/contrato.py` define `Senal`, `FotogramaProducido`, `SegmentoEntrada` y `ResultadoSegmento`, todos inmutables y validados al crearse. También define los protocolos `AlmacenFotogramas` y `Analizador`. Un analizador tiene `id`, `version` y `analizar_segmento(segmento, almacen)`. No recibe acceso a la base de datos.
- `app/plugins/registro.py` tiene el registro de analizadores. Valida el identificador, la versión y la duplicidad. Está vacío hasta la Etapa 3. Los módulos `audio` y `vision` no existen todavía, para no crear archivos vacíos (D-016).
- La API es de solo lectura, bajo `/api/v1/videos/{id}/analisis`:
  - `GET ""`: lista los análisis del video.
  - `GET /{analizador}`: devuelve un análisis.
  - `GET /{analizador}/senales?inicio_ms&fin_ms&limite`: devuelve las señales que se solapan con el intervalo. Límite de 1 a 2000, 500 por defecto.
  - `GET /{analizador}/fotogramas?limite`: devuelve los tiempos de los fotogramas.
  - `GET /{analizador}/fotogramas/{tiempo_ms}/miniatura`: devuelve el JPEG con `Cache-Control: no-store`.
- Las respuestas no incluyen rutas del sistema. La miniatura se sirve leyendo bloques, no cargando el archivo completo.
- Antes de servir una miniatura se comprueba que la ruta registrada coincide con la del almacén y que el archivo queda dentro de `data/`, aunque haya enlaces o junctions.
- Proxy (amplía D-036): entradas nuevas para cada endpoint. Los parámetros `inicio_ms` y `fin_ms` aceptan cero. El destino de miniaturas declara `image/jpeg`, y el proxy responde 502 si el backend devuelve otro tipo con éxito. No se agregó el parámetro `tipo` de D-036, porque la API todavía no lo necesita.

**Consecuencias.** Los analizadores de la Etapa 3 se registran en el registro y escriben sus resultados a través de `confirmar_segmento`. Hasta entonces, la API devuelve listas vacías o 404. No hay datos simulados.

---

## D-046. Eliminación de datos derivados de un video
**Fecha:** Módulo 2, Etapa 3. Pendiente A de la Etapa 2.
**Estado:** Aprobada por el usuario al autorizar la Etapa 3.

**Decisión.**

- `videos.service.eliminar` abre una transacción. Dentro, pide a `analisis.service.preparar_eliminacion` que compruebe que ningún análisis del video tiene un trabajo activo y que borre sus análisis. Las señales y los fotogramas se borran en cascada. Después borra la fila del video.
- Si un análisis del video tiene un trabajo en cola o ejecutándose, la eliminación responde 409 y no borra nada.
- Después del `COMMIT`, `analisis.service.borrar_archivos_derivados` borra las miniaturas (`.jpg`) y temporales (`.tmp`) de `work/<video_id>/fotogramas`. Luego quita los directorios que quedan vacíos.
- Un fallo al borrar una miniatura no cambia la respuesta (204). Se registra en el log y el archivo queda huérfano.
- Al arrancar, `analisis.service.limpiar_derivados_huerfanos` borra las miniaturas de los directorios `work/<número>` cuyo id ya no existe en `videos`. Es la recuperación de huérfanos. Un fallo en esa limpieza se registra y no impide arrancar.
- Ninguna de estas operaciones sigue enlaces simbólicos ni junctions en la ruta. Tampoco toca archivos fuera de `data/`, ni el original del video.
- El video no accede a las tablas de análisis: llama a `analisis.service`. `analisis` no accede a la tabla `videos`: usa `videos.service.ids_existentes`.
- Los ids de `videos` son `AUTOINCREMENT`, así que un id eliminado no se reutiliza y una miniatura huérfana no puede asignarse a un video nuevo.

**Alternativas descartadas.**

- Borrar los archivos antes de la transacción. Un fallo de la base dejaría miniaturas borradas que la base sigue referenciando.
- Dejar la limpieza sin barrido de arranque. Un fallo de borrado dejaría archivos sin forma de recuperarlos.

**Consecuencias.** Un análisis en curso bloquea la eliminación de su video hasta que termine o se cancele. Un análisis con trabajo ya terminado no bloquea.

---

## D-047. Rutas absolutas fuera de la API de videos
**Fecha:** Módulo 2, Etapa 3. Pendiente B de la Etapa 2.
**Estado:** Aprobada por el usuario al autorizar la Etapa 3.

**Decisión.**

- `VideoRespuesta` ya no tiene `ruta`. Tiene `nombre_archivo`, el nombre del archivo original. La reproducción sigue por `GET /videos/{id}/stream`.
- `POST /videos/seleccion` ya no devuelve la ruta elegida. Devuelve `{seleccion_id, nombre_archivo}`. La ruta queda en `RegistroSelecciones` (`modules/videos/selecciones.py`), en memoria del backend. La selección caduca a los 10 minutos, se usa una sola vez y el registro guarda como máximo 16 entradas.
- `POST /videos` acepta `ruta` (escrita por el usuario) o `seleccion_id`. Exactamente uno de los dos.
- Consumidores revisados: `DetalleVideo.tsx` muestra `nombre_archivo`. `ImportarVideo.tsx` envía `seleccion_id` en lugar de la ruta devuelta por el selector. `lib/api/videos.ts` y `lib/api/tipos.ts` se actualizaron. El proxy no necesita cambios porque reenvía el cuerpo JSON sin validar campos.
- La ruta absoluta solo existe en memoria del backend, en la base de datos (`ruta_original`) y en los procesos internos (`ruta_para_analisis`).
- Las pruebas `test_videos_privacidad.py` comprueban que ninguna respuesta pública de videos, análisis, proyectos, selección ni errores contiene la ruta del original ni la carpeta de datos.

**Consecuencias.** El campo `nombre` de `VideoRespuesta` se conserva, porque la interfaz ya lo usa como título. Hoy su valor coincide con `nombre_archivo`. Un cambio futuro que los separe debe documentarse aquí.

---

## D-048. Analizador de audio y vocabulario de señales v1.0.0
**Fecha:** Módulo 2, Etapa 3. Pendiente C y D de la Etapa 2.
**Estado:** Implementada. Parcialmente reemplazada por D-051 (umbral y duración mínima) y D-052 (vocabulario cerrado, que cierra la propuesta de esta decisión).

**Vocabulario (identificadores estables).**

- `energia_audio`: nivel medio de cada ventana de 200 ms. Valor normalizado de 0 a 1, donde 0 equivale a -90 dBFS o menos y 1 a 0 dBFS. Confianza 1.
- `silencio`: intervalo continuo de al menos 400 ms con nivel bajo el umbral adaptativo del video. Valor = (umbral - nivel medio en dB) / 20, acotado entre 0 y 1. Confianza 1.
- `cambio_intensidad`: par de ventanas consecutivas cuyo nivel cambia al menos 12 dB. El intervalo abarca las dos ventanas (400 ms). Valor = |cambio en dB| / 24, acotado entre 0 y 1. Confianza 1.

Todos los tiempos son enteros en milisegundos.

**Procesamiento.**

- FFmpeg entrega PCM s16le, mono, 16 kHz, por una tubería (D-030). Python lee ventana a ventana. No se escribe WAV.
- Un trabajo `analisis_audio` tiene segmentos `energia` de 60 s y un segmento final `consolidacion`. Cada segmento de energía se confirma con `jobs.service.confirmar_segmento`, en la misma transacción que sus señales.
- El segmento `consolidacion` calcula silencios y cambios sobre la serie completa. Escribe sus señales y marca el análisis como `completado` en la misma transacción.
- Si el trabajo falla, se cancela o pierde su reclamo, el análisis pasa a `fallido` con un mensaje corto. La cancelación se revisa entre ventanas.
- Si un trabajo cancelado en cola o terminado sin completar deja el análisis en `en_curso`, la API muestra `fallido`. La base se corrige al iniciar un análisis nuevo.

**Propuesta de umbral adaptativo (requiere confirmación).** No encontré en `docs/` ninguna regla de umbral aprobada. Usé esta regla: percentil 10 de los niveles del video, más 10 dB, acotado entre -55 y -35 dB. Si el usuario tiene la regla aprobada, se reemplaza en `senales.umbral_adaptativo`. No afecta al resto del código.

**Propuesta de contrato común (requiere aprobación antes de implementarse).** Hoy `Senal.tipo` se valida por formato (D-044). Para aplicar una lista cerrada harían falta tres cambios:

1. Una lista cerrada en `app/plugins/contrato.py`, que sea la fuente de verdad para `Senal`.
2. Un parámetro `tipo` en `lib/proxy/destinos.ts` con esa misma lista. Hoy existe el mismo acuerdo en D-036 pero no está implementado. Mantener dos listas (Python y TypeScript) exige una prueba de paridad.
3. Un filtro `tipo` en `GET /videos/{id}/analisis/{analizador}/senales`.

Mientras no se apruebe, el vocabulario de audio queda documentado aquí y en `senales.py`, y la API no filtra por tipo.

**Consecuencias.** Un analizador nuevo debe declarar sus tipos con la misma regla de formato. Un cambio de definición de un tipo existente exige una versión nueva del analizador, para que sus resultados previos se invaliden (D-015).

---

## D-049. Composición de analizadores y tipos de trabajo
**Fecha:** Módulo 2, Etapa 3.
**Estado:** Aprobada por el usuario al autorizar la Etapa 3.

**Decisión.**

- `app/composicion.py` es el único lugar donde se registran los analizadores (`REGISTRO`) y los tipos de trabajo que necesitan módulos de análisis (`jobs.tareas.registrar`).
- Lo llaman `crear_aplicacion` y el proceso hijo de cada trabajo (`app.jobs.ejecutar`). Ambos necesitan el mismo registro.
- `jobs` no importa módulos de análisis. Así no hay importaciones circulares.
- `jobs.service.crear` acepta `al_insertar`. Ese callback se ejecuta dentro de la misma transacción que crea el trabajo. `audio` lo usa para dejar el análisis en curso sin que quede un trabajo sin reservar, o un análisis reservado sin trabajo.

**Consecuencias.** Un módulo nuevo de análisis se registra en `composicion.registrar`, no en `jobs`.

---

## D-050. Prueba intermitente `test_cancelacion_mata_al_proceso_nieto`
**Fecha:** Módulo 2, Etapa 3. Pendiente E de la Etapa 2.
**Estado:** Aprobada por el usuario al autorizar la Etapa 3.

**Hallazgo.** No reproduje el fallo. Ejecuté la prueba 25 veces en serie, 20 veces con ocho procesos de carga de CPU, 24 veces en cuatro ejecuciones paralelas, y la carpeta de pruebas de trabajos seis veces seguidas. Todas pasaron.

**Causa probable.** El protocolo de publicación del PID del nieto no era atómico. El nieto creaba `nieto.pid` con `write_text` directo, así que el lector podía encontrar el archivo ya creado y todavía sin contenido. La prueba reintentaba solo mientras el contenido no fuera numérico, y no distinguía ese estado de un error de lectura. Un `PermissionError` transitorio (por ejemplo, un antivirus que bloquea el archivo recién creado) fallaba la prueba sin explicación.

**Corrección.**

- El nieto escribe `nieto.pid.tmp` y luego hace `os.replace` a `nieto.pid` (`jobs/tareas.py`). El lector ve el archivo final completo o no lo ve.
- La prueba espera el valor con `_esperar_valor`, que solo espera a que el archivo final exista y tenga un PID válido. Un `PermissionError` se propaga como fallo. No se reintenta.
- No se añadieron reintentos ni se subió el tiempo de espera.

**Limitación.** Si el fallo original fue otra causa, esta corrección no la elimina. Sin reproducción no hay confirmación. Si vuelve a aparecer, el mensaje de error de `_esperar_valor` y el log del worker indicarán en qué paso se detuvo.

**Consecuencias.** Cualquier proceso que publique un archivo que otro proceso lee debe escribir a un temporal y renombrar.

---

## D-051. Umbral adaptativo y duración mínima de silencio
**Fecha:** Módulo 2, Etapa 3. Revisión de la Etapa 3.
**Estado:** Aprobada por el usuario. Reemplaza los valores de D-048.

**Decisión.**

- Umbral del video: percentil 10 de los niveles de ventana, más 12 dB, acotado entre -55 y -35 dBFS. (D-048 usaba 10 dB.)
- Duración mínima de un silencio: 500 ms. (D-048 usaba 400 ms.) Con ventanas de 200 ms, el silencio más corto que se reporta ocupa tres ventanas.
- El resto de reglas de D-048 se mantiene: la consolidación usa la serie completa del video, y los tramos de silencio y de cambio nunca se unen a través de un hueco de tiempo.

**Consecuencias.** Un silencio de 400 ms deja de reportarse. Los resultados ya guardados con la versión 1.0.0 del analizador no cambian sin reanalizar. Un cambio de estos valores exige subir la versión del analizador para que los resultados previos se invaliden (D-015).

---

## D-052. Vocabulario cerrado de tipos de señal
**Fecha:** Módulo 2, Etapa 3. Revisión de la Etapa 3.
**Estado:** Aprobada por el usuario. Cierra la propuesta de contrato común de D-048. Reemplaza la validación de formato de D-044 para el campo `tipo`.

**Decisión.**

1. `app/plugins/contrato.py` define `TIPOS_SENAL_PERMITIDOS`. Es la única fuente de verdad. Hoy contiene `energia_audio`, `silencio` y `cambio_intensidad`. `Senal` rechaza cualquier otro tipo, además de la validación de formato.
2. `frontend/src/lib/proxy/destinos.ts` exporta `TIPOS_SENAL_PERMITIDOS` con la misma lista. El parámetro `tipo` de `GET /videos/{id}/analisis/{analizador}/senales` usa el validador `tipo_senal`. Un valor fuera de la lista responde 400 en el proxy.
3. `GET .../senales?tipo=` filtra por tipo. Un valor fuera de la lista responde 422 en el backend. El filtro es mayúsculas y minúsculas exactas.
4. La paridad se verifica con dos pruebas. La primera compara las dos listas por texto. La segunda ejecuta el validador real de `destinos.ts` con Node, si está instalado, y comprueba casos válidos e inválidos.
5. Los tipos visuales se agregarán cuando se implemente el módulo de visión. Agregar un tipo exige cambiar ambas listas, actualizar esta decisión y pasar la prueba de paridad.

**Consecuencias.** Las pruebas de persistencia usan solo tipos del vocabulario. Las filas que ya existen en la base no se validan de nuevo, porque la base conserva la regla de formato. Un tipo antiguo fuera de la lista sigue siendo legible, pero `Senal` no lo puede crear.

---

## D-053. Inicio de análisis por API
**Fecha:** Módulo 2, Etapa 3. Revisión de la Etapa 3.
**Estado:** Aprobada por el usuario.

**Decisión.** `POST /api/v1/videos/{id}/analisis` inicia los analizadores registrados que tengan lanzador. Responde 202 con una lista de `{analizador, accion, trabajo_id, estado, detalle}`. Las acciones son:

- `iniciado`: se creó un trabajo nuevo en cola. Devuelve su id.
- `en_curso`: ya hay un trabajo activo para ese analizador. Devuelve ese trabajo, sin crear otro.
- `sin_cambios`: el análisis está completo con la versión vigente. No se repite.
- `rechazado`: el video no admite el analizador, por ejemplo por no tener audio. Devuelve el motivo.

Reglas:

- Un análisis fallido o cancelado se reintenta con un trabajo nuevo.
- Video inexistente: 404. Archivo original no disponible: 409. No se crea nada en ninguno de los dos casos.
- La creación del trabajo y el estado `en_curso` del análisis ocurren en una sola transacción (`al_insertar` de D-049). Si otra petición gana la carrera, el `Conflicto` se convierte en `en_curso` con el trabajo de la otra.
- El límite de un trabajo pesado a la vez lo aplica el worker. Los trabajos nuevos quedan en cola en orden de llegada.
- El analizador de audio se entrega desde `composicion.lanzadores()` y `app.state.lanzadores`. El router no importa módulos concretos de análisis.
- El proxy permite `POST` solo en `videos/{id}/analisis`. Otros métodos responden 405.

**Consecuencias.** La API no tiene interfaz. El endpoint solo inicia análisis: no los detiene ni los borra.

---

## D-054. Cancelación de un análisis en cola
**Fecha:** Módulo 2, Etapa 3. Revisión de la Etapa 3.
**Estado:** Aprobada. El estado `cancelado` se implementó en D-055. Se mantiene la descripción de la propuesta como referencia histórica.

**Corrección implementada.**

- Cada tipo de trabajo puede registrar un gancho de cancelación en cola (`tareas.registrar(..., al_cancelar_en_cola=...)`). `jobs.service.cancelar` lo ejecuta dentro de la misma transacción que la cancelación.
- El gancho de audio llama a `analisis.service.cerrar_por_cancelacion`. Pasa el análisis en curso de ese trabajo a `fallido`, con el error `Análisis cancelado antes de ejecutarse.`. El cambio queda persistido en la base.
- Si un trabajo se cancela mientras ejecuta, la tarea marca el análisis como fallido con `Análisis cancelado.`.
- La lectura del análisis sigue corrigiendo los casos que el gancho no alcanza, por ejemplo un trabajo eliminado por el worker tras la gracia de cancelación. La respuesta muestra `fallido` mientras el trabajo no esté activo.

**Propuesta de estado `cancelado` (no implementada).**

- Impacto: la tabla `analisis` tiene `CHECK (estado IN ('pendiente', 'en_curso', 'completado', 'fallido'))`. SQLite no permite cambiar un `CHECK` con `ALTER TABLE`. Hay que reconstruir la tabla: crear `analisis_nueva`, copiar las filas, borrar `analisis` y renombrar. Como `senales` y `fotogramas` referencian `analisis` con `ON DELETE CASCADE`, borrar la tabla vieja con las claves externas activas borraría sus señales. La migración debe ejecutarse con `PRAGMA foreign_keys = OFF`, fuera de la transacción de migración, y verificar `PRAGMA foreign_key_check` antes de confirmar.
- Riesgo: si la migración falla a medio camino, los datos de análisis se pierden. Antes de aplicarla se haría una copia verificable, como en las etapas anteriores.
- Alternativa sin migración: guardar `fallido` con un código de motivo en una columna nueva, `ADD COLUMN motivo TEXT`. No requiere reconstruir la tabla, pero deja el estado y el motivo separados.
- Recomendación: la reconstrucción con `cancelado` como estado propio, porque la API y el proxy podrían distinguirlo sin leer el texto del error.

**Consecuencias.** Hasta que se decida, un análisis cancelado aparece como `fallido`, con el error que indica la cancelación.

---

## D-055. Estado `cancelado` y migración 0005
**Fecha:** Módulo 2, Etapa 3. Cierre de la Etapa 3.
**Estado:** Aprobada por el usuario. Implementada.

**Decisión.**

- `analisis.estado` admite `cancelado`. La migración `0005_analisis_cancelado.sql` reconstruye la tabla con el nuevo `CHECK`. No se añadió una columna `motivo`.
- La reconstrucción sigue el procedimiento de 12 pasos de SQLite. Conserva las columnas, la restricción `UNIQUE (video_id, analizador)`, `ON DELETE CASCADE` hacia `videos`, `ON DELETE SET NULL` hacia `trabajos`, y el contador `AUTOINCREMENT`. `senales` y `fotogramas` siguen referenciando `analisis` con `ON DELETE CASCADE`.
- Las claves externas se desactivan antes de abrir la transacción. El runner de migraciones (`app/db/migraciones.py`) reconoce una migración que las necesita por su primera línea (`-- requiere: claves_externas_desactivadas`). Antes de confirmar ejecuta `PRAGMA foreign_key_check` y `PRAGMA integrity_check`. Si alguno falla, hace `ROLLBACK`. Al terminar, restaura el valor previo de `foreign_keys`, haya éxito o fallo.
- Las migraciones sin esa marca siguen usando el camino anterior, sin cambios.

**Estrategia de recuperación.** Antes de aplicar la migración en una base real se genera una copia con la API de backup de SQLite. Se verifica con `integrity_check`, con los conteos de cada tabla y con el SHA-256 del archivo. Si la migración falla, la transacción se deshace y la base queda en la versión 4. Un fallo a medio camino no deja la base parcialmente migrada.

**Estados y transiciones.**

| Desde | Evento | Hasta |
|---|---|---|
| (nuevo) | Inicio (`iniciar`, API o servidor) | `en_curso` |
| `en_curso` | Consolidación confirmada | `completado` |
| `en_curso` | Error de la tarea o del proceso | `fallido` (conserva resultados, D-044) |
| `en_curso` | Cancelación en cola, cancelación en ejecución o terminación forzada | `cancelado` (sin resultados, D-057) |
| `cancelado` o `fallido` | Inicio nuevo | `en_curso` |
| `completado` con versión vigente | Inicio nuevo | Sin cambios (`sin_cambios`) |

**Consecuencias.** La API y el proxy transportan el estado como texto. El proxy no valida estados, así que no requirió cambios. El frontend no muestra estados de análisis.

---

## D-056. Cierre de trabajos y gancho de terminación
**Fecha:** Módulo 2, Etapa 3. Cierre de la Etapa 3.
**Estado:** Aprobada por el usuario. Implementada.

**Decisión.**

- Todo cierre de un trabajo sin éxito llama al gancho de su tipo (`tareas.registrar(..., al_terminar=...)`), dentro de la misma transacción. El gancho recibe `(conexión, trabajo_id, estado, error)`, donde `estado` es `cancelado` o `fallido`.
- Los cierres cubiertos son: cancelación en cola, cancelación pedida al proceso, cierre tras la salida del proceso, reencolado sin intentos restantes, y fallo registrado por el proceso del trabajo.
- Así el análisis se cierra aunque lo cierre el supervisor. No depende del proceso hijo.
- El supervisor clasifica la terminación con un motivo explícito (`salida`, `parada` o `cancelacion_forzada`). Solo estos motivos pueden producir `cancelado`:
  - `cancelacion_forzada`: el supervisor terminó el proceso tras la gracia de cancelación. Es cancelación si hay cancelación pedida.
  - `parada`: parada ordenada del worker. Es cancelación si hay cancelación pedida. Si no la hay, reencola sin contar como fallo.
  - `salida`: el proceso terminó solo. Sin resultado confirmado es `fallido`, aunque hubiera cancelación pedida. Un error real nunca se registra como cancelación.
- Un motivo desconocido lanza `ValueError`.

**Consecuencias.** Un tipo nuevo de trabajo que deba cerrar un resultado propio registra su gancho. `jobs` no importa a los módulos de análisis.

---

## D-057. Política de señales en cancelaciones y fallos
**Fecha:** Módulo 2, Etapa 3. Cierre de la Etapa 3.
**Estado:** Aprobada por el usuario. Implementada.

**Decisión.**

1. **Cancelado: no se conservan señales.** Al pasar a `cancelado`, se borran en la misma transacción las señales y los fotogramas del análisis (`borrar_resultados`). Un reintento recalcula los segmentos desde cero. Así no queda ninguna señal parcial que la API pueda presentar como resultado.
2. **Fallido: se conservan los segmentos confirmados** (D-044). Son válidos para la misma versión del analizador, porque cada segmento es determinista. El reintento reutiliza esas filas por `INSERT OR IGNORE`. Un fallo no implica que las señales sean inválidas.
3. **Miniaturas.** Para análisis con fotogramas, al cancelar se borran sus filas. Los archivos `.jpg` quedan en disco hasta el siguiente barrido de huérfanos (D-032). El análisis de audio no genera miniaturas.
4. **Registros huérfanos.** Las señales siempre referencian un análisis existente (`ON DELETE CASCADE`), y `foreign_key_check` lo comprueba. La prueba con worker real verifica que no quedan señales sin análisis ni referencias rotas.
5. **Consolidación.** Los silencios y cambios se escriben junto con el estado `completado`, en la misma transacción. Un análisis cancelado antes de la consolidación no tiene silencios parciales.

**Consecuencias.** Cancelar un análisis largo y reintentarlo repite el cálculo de los segmentos ya confirmados. Es el costo de no conservar resultados parciales. Si ese costo resulta alto, se puede cambiar a conservación con reemplazo seguro en una decisión posterior.

---

## D-058. Muestreo visual a 1 fps, decodificación en color y parámetros centralizados
**Fecha:** Módulo 2, Etapa 4.
**Estado:** Implementada. Reemplaza en el analizador visual dos partes de D-031: la tasa de 4 fps y la imagen en gris de 320 × 180.

**Decisión.**

- El analizador visual muestrea una cuadrícula global cada `intervalo_muestreo_ms` = 1000 ms. El intervalo sale de la especificación de la etapa. D-031 fijaba 4 fps para la decodificación.
- FFmpeg entrega imágenes BGR de 320 px de ancho con la relación de aspecto del original (`scale` con tamaño explícito, `flags=area`). Se usa color porque las miniaturas se guardan en JPEG para inspección visual. Las medidas se calculan sobre una copia en gris de 160 px.
- `hilos_ffmpeg` = 8. Es el valor que D-031 eligió por medición en la Etapa 0, no uno nuevo.
- Todos los parámetros viven en `backend/app/modules/vision/parametros.py` (`ParametrosVision`). Su documentación y valores por defecto están en `docs/senales.md`. Cambiar cualquiera exige subir la versión del analizador (D-015).
- La versión inicial del analizador es `video` 1.0.0.

**Alternativas descartadas.**

- Mantener 4 fps y muestrear en Python. Costaba más decodificación sin beneficio para las señales de 1 s.
- Decodificar en gris para las miniaturas. Las miniaturas en gris dan menos información al inspeccionar el video.

**Consecuencias.** La cuadrícula y las resoluciones son parte del contrato del analizador. Un cambio de cualquiera invalida los resultados previos.

---

## D-059. Métricas clásicas, normalización y confianza fija por método
**Fecha:** Módulo 2, Etapa 4.
**Estado:** Implementada. Amplía el vocabulario de D-052 con los tipos visuales, siguiendo su punto 5.

**Decisión.**

- Vocabulario visual: `brillo`, `movimiento` y `cambio_escena`. Se agregan a `TIPOS_SENAL_PERMITIDOS`, al proxy y a la prueba de paridad.
- `brillo`: luminancia media de la imagen en gris, dividida entre 255. Medida puntual en el instante de la muestra.
- `movimiento`: fracción de píxeles cuya diferencia de gris con la muestra anterior es de al menos 20 niveles. El umbral ignora el ruido de compresión. Intervalo entre muestras consecutivas.
- `cambio_escena`: fracción de píxeles cuya diferencia de gris es de al menos 30 niveles. Se declara un corte si la fracción llega a 0,35 y han pasado al menos 2 s desde el corte anterior. El valor es esa fracción. Intervalo entre muestras consecutivas.
- Confianza fija por método: 1,0 para brillo (medición directa), 0,6 para movimiento (la diferencia entre fotogramas no separa cámara de objetos) y 0,8 para escena (fiable en cortes, no en fundidos).
- No se usa ningún modelo ni clasificación semántica (D-003, D-059).

**Alternativas descartadas.**

- Histogramas para detectar escenas. Son sensibles a cambios de iluminación, que la especificación pide ignorar.
- Flujo óptico. Añade más cálculo y no mejora la señal que se necesita.

**Consecuencias.** Los umbrales del método clásico no son universales. Un video con cámara muy móvil puede producir cortes falsos, y los fundidos lentos solo aparecen como cambio de brillo. Ambas limitaciones están en `docs/senales.md`.

---

## D-060. Segmentos con estado previo leído de la base
**Fecha:** Módulo 2, Etapa 4.
**Estado:** Implementada.

**Decisión.**

- Un segmento de 60 s posee las muestras cuyo tiempo cae en `[inicio, fin)`. Decodifica una muestra previa, que pertenece al segmento anterior, solo para comparar. Así ninguna muestra se procesa dos veces ni se pierde en el borde.
- La cuadrícula es global (`t = k × intervalo`). Cada segmento decodifica desde el anclaje `(primera_muestra_propia − 1) × intervalo`.
- Dos reglas dependen de lo ya confirmado: la distancia mínima entre cortes y la distancia mínima entre fotogramas representativos, además de la distinción visual con el último fotograma. El servicio de trabajos lee ese estado de la base al empezar cada segmento: `fin_ms` del último `cambio_escena` anterior, y tiempo y firma del último fotograma guardado. Como solo cuentan segmentos confirmados, reanudar produce los mismos resultados.
- La firma del último fotograma se calcula a partir de su miniatura JPEG guardada. No se guarda aparte.
- El barrido de miniaturas sin fila (D-032) se ejecuta al empezar cada trabajo visual. No cuenta como trabajo ajeno el propio trabajo, porque el worker tiene un solo trabajo en ejecución. Para eso `jobs.hay_trabajo_ejecutandose` acepta `excepto_trabajo_id`. D-032 pedía el barrido antes de cada análisis y este es el primer analizador con miniaturas que lo usa.

**Alternativas descartadas.**

- Pasar el estado entre segmentos en memoria. Un reinicio lo perdería y los resultados dependerían del orden de ejecución.
- Un segmento de consolidación que recalcule cortes sobre toda la serie. Obligaría a guardar la serie de diferencias de cada muestra, que no tiene tipo en el vocabulario.

**Consecuencias.** Un segmento depende de los segmentos anteriores confirmados, así que no se puede procesar fuera de orden.

---

## D-061. Fotogramas representativos por segmento
**Fecha:** Módulo 2, Etapa 4.
**Estado:** Implementada.

**Decisión.**

- Un candidato es un corte aceptado (puntuación 1 + fracción) o un fotograma con movimiento de al menos 0,10 (puntuación igual a la fracción).
- Se eligen los de mayor puntuación, en orden. Un candidato se descarta si queda a menos de 5 s de un elegido o de la referencia previa, o si su huella visual (16 × 9 en gris) está a menos de 0,05 de la de un elegido o de la referencia previa.
- El límite es proporcional a la duración del segmento: `maximo_fotogramas_por_minuto` (6) × duración / 60 s, con mínimo 1. Con segmentos de 60 s el límite es de 6 por segmento.
- Cada fotograma elegido se guarda en `work/<video_id>/fotogramas/<tiempo_ms>.jpg` con escritura atómica, y se registra en `fotogramas` en la misma transacción que las señales (D-032, D-044). Ningún fotograma no elegido se guarda.

**Consecuencias.** La cantidad de miniaturas por video queda acotada a 6 por minuto, pero el peso en disco depende de la resolución y la calidad JPEG.

---

## D-062. Cola, cierre y migraciones del análisis visual
**Fecha:** Módulo 2, Etapa 4.
**Estado:** Implementada. Sin migración nueva.

**Decisión.**

- Tipo de trabajo `analisis_video`, con segmentos `fotogramas` (uno por minuto) y un segmento final `cierre`. El segmento `cierre` marca el análisis como `completado` en la misma transacción que su confirmación, igual que la consolidación del audio.
- Los ganchos de cancelación y fallo son los del módulo de análisis (`cerrar_por_cancelacion` y `cerrar_por_fallo`), así que D-056 y D-057 se aplican sin cambios: una cancelación borra señales y fotogramas, y un fallo conserva los segmentos confirmados.
- Lanzador `video` en `composicion.lanzadores()`. El endpoint `POST /api/v1/videos/{id}/analisis` lo inicia junto con audio. No se creó ningún endpoint nuevo.
- Migración: ninguna. El esquema no tiene listas cerradas para `senales.tipo` ni para `analisis.analizador` (usan GLOB y CHECK de formato). Las tablas existentes bastan.
- `DatosAnalisis` (módulo `videos`) expone `tiene_video`, `ancho` y `alto` para el analizador. Son lectura de datos del video, sin cambios en su tabla.

**Consecuencias.** `POST /analisis` inicia dos trabajos cuando el video tiene audio y video. Las pruebas que contaban trabajos ahora cuentan solo los de audio, porque ese era su propósito.

---

## D-063. Trazabilidad de ejecuciones: parámetros, huella y métricas

**Fecha:** Plan definitivo del MVP, Hito A.
**Estado:** Implementada. Migración 0006.

**Decisión.**

- La migración `0006_trazabilidad_analisis.sql` añade a `analisis` tres columnas anulables: `parametros_json`, `parametros_hash` (SHA-256 del JSON canónico) y `metricas_json`. Solo hace `ADD COLUMN`, así que no reconstruye tablas ni cambia las filas existentes, que quedan con valores nulos.
- Cada análisis nuevo guarda sus parámetros al reservarse: `parametros_analisis()` en el módulo de audio y `ParametrosVision` en el visual. Un nuevo análisis reemplaza los parámetros anteriores y borra `metricas_json`.
- El umbral de silencio, calculado por video, se guarda en `metricas_json` como `umbral_silencio_db`. Se escribe en la misma transacción que las señales consolidadas.
- No se cambian las versiones de los analizadores (`1.0.0`). Subirlas invalidaría los análisis existentes, así que queda como decisión aparte.
- Revertir la migración se hace restaurando la copia de seguridad previa en `data/backups/`.

**Consecuencias.** Los análisis anteriores a la migración no tienen parámetros ni umbral registrados. Los nuevos sí. La API de consulta de análisis no cambia: sus respuestas no incluyen estos campos.

---

## D-064. Significado nominal de `confianza`

**Fecha:** Plan definitivo del MVP, Hito A.
**Estado:** Aprobada en la revisión del plan.

**Decisión.** El campo `confianza` de una señal es un valor nominal y constante por método. Indica la fiabilidad típica del método, no la probabilidad de que un intervalo concreto sea correcto. Ningún scoring, selección ni revisión debe interpretarlo como probabilidad de acierto.

**Consecuencias.** El contrato (`plugins/contrato.py`) y `docs/senales.md` documentan este significado. Los valores actuales no cambian. Una medida de confianza real requiere evaluación con etiquetas humanas, y queda fuera del MVP.

---

## D-065. Invalidación de resultados por configuración y historial de ejecuciones

**Fecha:** Bloque scoring y candidatos, aprobado por el usuario.
**Estado:** Implementada. Migración 0007.

**Decisión.**

- Un análisis completado solo se considera vigente si coinciden la versión del analizador, el hash de sus parámetros y la huella de su implementación (D-066). Antes solo se comparaba la versión, así que un cambio de código o de parámetros sin cambio de versión pasaba sin aviso.
- Si algo no coincide, `reservar_para_trabajo` guarda los metadatos de la ejecución reemplazada en `analisis_ejecuciones` (versión, hash, huella, estado final y motivo: `version`, `parametros`, `implementacion` o combinaciones), borra sus señales y fotogramas, y reanaliza. La respuesta de `POST /analisis` indica el motivo en `detalle`.
- Un registro anterior sin hash ni huella (creado antes de las migraciones 0006 y 0007) no se considera distinto: no hay con qué compararlo. Se responde `sin_cambios` con el aviso de que no tiene trazabilidad.
- No se sube la versión de ningún analizador. Ver D-E7 en el documento de diseño.

**Consecuencias.** Un cambio de parámetros o de código se detecta en la siguiente petición de análisis. Las señales de la ejecución anterior se pierden, como antes (D-015), pero sus metadatos quedan en el historial.

---

## D-066. Huella de implementación del analizador

**Fecha:** Bloque scoring y candidatos, aprobado por el usuario.
**Estado:** Implementada.

**Decisión.** La huella es el SHA-256 del contenido de los archivos `.py` del paquete del analizador y de `app/plugins/`, en orden estable y sin `__pycache__`. Se calcula una vez por proceso (`app/core/huella.py`). Se usa en lugar del commit de Git porque cubre también los cambios sin confirmar y no requiere Git en tiempo de ejecución.

**Consecuencias.** Cualquier edición de esos archivos cambia la huella y fuerza un reanálisis, aunque el cambio no afecte al resultado. Es un criterio deliberadamente conservador. El hash de parámetros no detecta cambios de código, así que la huella existe para eso.

---

## D-067. Perfiles JSON con validación estricta

**Fecha:** Bloque scoring y candidatos, aprobado por el usuario.
**Estado:** Implementada.

**Decisión.** Un perfil es un archivo JSON en `backend/app/perfiles/`, validado con Pydantic y `extra="forbid"`. Su `id` debe coincidir con el nombre del archivo. Un perfil inválido impide arrancar la aplicación, con un mensaje que nombra el archivo y el campo. Cada generación guarda el perfil completo, su versión y un hash canónico (SHA-256 del JSON con claves ordenadas).

Los dos perfiles de este bloque son `automatico` y `gaming`, con los pesos del plan. Sus diferencias están documentadas en la descripción de cada uno y no se inventaron: sin transcripción, puntúan casi igual (D-E2). El motor no contiene reglas de ningún juego.

**Consecuencias.** Las palabras clave de `gaming` son genéricas. No hay plantillas de texto: los títulos y descripciones quedan para el bloque de revisión y exportación.

---

## D-068. Regla de diversidad de señales

**Fecha:** Bloque scoring y candidatos, aprobado por el usuario.
**Estado:** Implementada, configurable por perfil.

**Decisión.** Un intervalo necesita que el umbral se cumpla en al menos `diversidad.minimo_familias` familias activas (por defecto 2), entre audio, movimiento y escena. Audio siempre está activo. Movimiento lo está si su umbral no es `null`. Escena lo está si su peso es mayor que 0. Un rechazo por diversidad se guarda en `candidatos` con `origen = 'rechazado'` y su motivo. Nunca se elimina de la base.

**Consecuencias.** Un pico de movimiento sin audio ni escena no pasa. Esta regla es una restricción de diseño. No es una afirmación de calidad editorial.

---

## D-069. Episodios de escena (hipótesis inicial)

**Fecha:** Bloque scoring y candidatos, aprobado por el usuario.
**Estado:** Hipótesis, no validada. Configurable por perfil en `episodios`.

**Decisión.** Las detecciones de `cambio_escena` separadas 4 s o menos forman un episodio. Un episodio se cuenta una sola vez, por su inicio, en la característica de escena. Un episodio de más de 10 s se clasifica como movimiento sostenido: no suma en escena, pero su actividad sigue contando en el movimiento relativo, y no se descarta.

**Consecuencias.** En el fragmento de 5 minutos, el detector produjo 5 episodios de escena y 5 de movimiento sostenido. El límite de 10 s no está validado con etiquetas. Es el primer valor que debe calibrarse.

---

## D-070. Generaciones inmutables y archivo de características

**Fecha:** Bloque scoring y candidatos, aprobado por el usuario.
**Estado:** Implementada. Migración 0007.

**Decisión.**

- Cada generación de candidatos es una fila en `generaciones`, con perfil, hash de configuración, versión del algoritmo, procedencia de los análisis (identificador, versión, hash de parámetros y huella), huella de las entradas, pesos efectivos y percentiles de normalización.
- Su archivo de características se escribe en `work/<video_id>/scoring/<generacion_id>.json` (desde D-074, comprimido como `.json.gz`), en JSON canónico, con escritura en `*.tmp` y `os.replace`. Contiene las características por segundo (normalizadas y crudas), la puntuación bruta y suavizada, los episodios, las señales originales completas de audio y video, y el perfil. Su SHA-256 queda en `generaciones.archivo_sha256`.
- Una generación no cambia después de crearse. La única escritura posterior es rellenar su archivo en la misma transacción. Crear una generación nueva no toca las anteriores.
- Reanalizar no borra generaciones. Solo las borra el borrado del video, que también elimina la carpeta de archivos.
- `GET /generaciones/{id}` informa la integridad (`ok`, `alterado`, `ausente`) y si las entradas actuales siguen coincidiendo (`entradas_vigentes`).

**Consecuencias.** Cada archivo ocupa del orden de cientos de kilobytes en un video de cinco minutos, porque incluye las señales originales. Para una hora habrá que medirlo. Si un archivo se pierde o se altera, la generación queda marcada como tal y no se reconstruye sola.

---

## D-071. Silencio sin puerta obligatoria

**Fecha:** Bloque scoring y candidatos, aprobado por el usuario.
**Estado:** Implementada. Limitación registrada.

**Decisión.** La puerta de silencio viene desactivada (`fraccion_silencio_maxima: null`) en los dos perfiles. Un perfil puede activarla. La contribución de silencio se reduce o desactiva con su peso (`contraste_tras_silencio`). El umbral de silencio de cada video se guarda (D-063), pero no se usa como condición obligatoria.

**Limitación.** En el fragmento, el umbral de silencio llegó al tope superior de −35 dB y el silencio ocupó el 26,6 % del tiempo. El analizador de audio no se modificó en este bloque. Ese resultado no está calibrado.

**Consecuencias.** La característica de silencio puede pesar en un candidato sin que el silencio sea un criterio de exclusión. Si el análisis de silencio se recalibra, habrá que subir la versión del analizador (D-015).

---

## D-072. Puntuación del evento y duración del clip exportable

**Fecha:** Revisión posterior al scoring, aprobada por el usuario (D-R1, D-R2, D-R3).
**Estado:** Implementada. El valor 40 sigue siendo provisional y sin calibrar.

**Decisión.** La puntuación que decide si un candidato supera `umbral_minimo` es la **puntuación del evento**. No es la media del intervalo de salida. El contexto (`antes_s`, `despues_s`) y el ajuste de duración construyen el intervalo exportable, pero no entran en la puntuación.

**Definiciones.**

- **Pico.** Máximo local de la curva suavizada (media móvil de 5 s), separado de otros picos al menos 10 s. Ya no se filtra por el umbral: la curva suavizada es una media de 5 s y la puntuación del evento es otra cantidad. Solo se descartan los picos de una curva nula (valor menor o igual que 1e-6). Cada pico candidato se evalúa y, si no llega al umbral, se guarda como rechazado con motivo `umbral_minimo`.
- **Núcleo del evento.** Segmento contiguo de segundos alrededor del pico en que la curva suavizada es mayor o igual que la mitad del valor del pico (la regla de expansión que ya existía, sin contexto). Se acota con el **valle** que lo separa del pico vecino: el valle es el segundo de menor valor suavizado entre dos picos consecutivos (el primero si hay empate). El segundo del valle pertenece al núcleo del pico de la izquierda, y el núcleo del pico de la derecha empieza en el segundo siguiente.
- **Los cinco segundos.** Dentro del núcleo, se toman los 5 segundos de mayor valor de la curva **bruta** `S(s)`. En un empate gana el segundo más temprano. Se guardan en orden cronológico.
- **Puntuación del evento.** Suma de `S` en esos segundos, dividida entre 5. El desglose por característica usa los mismos segundos y suma exactamente la puntuación.
- **Núcleo de menos de cinco segundos.** Se usan todos sus segundos y el divisor sigue siendo 5: los segundos que faltan cuentan como 0. Así una puntuación siempre equivale a "media sobre una ventana de 5 s", y un evento de 2 s no se compara con el umbral como si tuviera 5 s de actividad. El candidato lleva la advertencia `nucleo_corto`.
- **Sin mezcla entre eventos.** Los núcleos están acotados por los valles, así que dos núcleos nunca comparten un segundo. Los cinco segundos de un evento salen solo de su propio núcleo. El contexto del intervalo de salida sí puede solapar a un evento vecino, y la redundancia entre intervalos aceptados se resuelve como antes.
- **Intervalo exportable.** `[inicio, fin)` = núcleo expandido con el contexto del perfil, ajustado a la duración mínima y máxima del perfil y con el inicio retrocedido hasta 3 s a una pausa. No interviene en la puntuación ni en el umbral.

**Qué no cambia.** Pesos, detectores, normalización, umbral (40), niveles, la regla de diversidad y las puertas. Las puertas y la diversidad siguen evaluándose sobre el intervalo de salida, como antes.

**Trazabilidad.** `ALGORITMO_VERSION` sube a `1.1.0`. Cada candidato guarda el núcleo (`nucleo_inicio_ms`, `nucleo_fin_ms`) y los cinco segundos (`segundos_evento_json`). Cada generación guarda el método en `agregacion_json`.

**Consecuencias.** Las puntuaciones de la versión 1.0.0 (media del intervalo) y de la 1.1.0 (evento) no son comparables entre sí. Como el umbral se aplica a una cantidad con otra escala, el valor 40 debe calibrarse con material etiquetado y no ajustarse para que un fragmento produzca clips. Al quitar el filtro previo de picos, una generación guarda más rechazos que antes, todos con motivo.

---

## D-073. Huella lógica de una generación

**Fecha:** Revisión posterior al scoring, aprobada por el usuario (D-R4).
**Estado:** Implementada en la migración 0007.

**Decisión.** Una generación guarda dos hashes con funciones distintas:

| Hash | Cubre | Sirve para |
|---|---|---|
| `archivo_sha256` | Los bytes del archivo almacenado (D-074) | Integridad: detectar alteración o corrupción |
| `huella_logica` | El contenido lógico de la generación | Equivalencia: saber si dos generaciones dan el mismo resultado |

La huella lógica es el SHA-256 del JSON canónico (claves ordenadas, sin espacios) de: versión del algoritmo, método de agregación (D-072), perfil (`id`, `version`, `config_hash`), `entradas_digest`, pesos efectivos, normalización, duración, curva bruta, curva suavizada y todos los candidatos (propuestos y rechazados, ordenados por posición) con su intervalo, núcleo, segundos del evento, puntuación, nivel, motivo, desglose, familias y advertencias.

Se excluyen `generacion_id`, `video_id`, `trabajo_id`, los ids de las filas de análisis, `creado`, las rutas y el texto de la razón. Todo flotante se redondea a seis decimales antes de serializar. `-0.0` se escribe como `0.0` y un valor no finito como `null`.

**Cambio de migración.** La migración 0007 se modificó en lugar de añadir una 0008, porque no estaba aplicada en ninguna base que debamos conservar: `data/clipperai.db` y las seis copias de `data/backups/` están en la versión 4 o inferior y no tienen las tablas `generaciones` ni `candidatos` (verificado en modo de solo lectura). La migración está en el commit `a4f84c8`, pero no se aplicó en otro equipo del que haya constancia. Si apareciera una base con la 0007 aplicada, este cambio no debe aplicarse sobre ella: habría que crear una migración posterior aditiva.

La misma migración añade `agregacion_json` a `generaciones` y `nucleo_inicio_ms`, `nucleo_fin_ms` y `segundos_evento_json` a `candidatos` (D-072).

**Consecuencias.** La huella lógica no reemplaza a `archivo_sha256`. Cambia si cambia el perfil, la versión del algoritmo, las entradas o cualquier candidato. No cambia entre dos generaciones con el mismo resultado, aunque su archivo difiera en id y fecha. Se puede comparar entre videos distintos con las mismas señales, porque no incluye `video_id`.

---

## D-074. Archivo de características comprimido con gzip

**Fecha:** Revisión posterior al scoring, aprobada por el usuario (D-R5).
**Estado:** Implementada.

**Decisión.** El archivo de características se guarda como `work/<video_id>/scoring/<generacion_id>.json.gz`: el mismo JSON canónico de D-070, comprimido con gzip nivel 6. No se elimina ninguna señal ni se reduce la resolución temporal. Las señales originales de audio y video siguen completas.

- **Recuperación exacta.** `descomprimir(almacenado)` devuelve los mismos bytes que se comprimieron. Hay una prueba que lo comprueba contra el documento original.
- **Integridad.** `archivo_sha256` es el SHA-256 del archivo tal como está en disco. gzip, además, verifica su CRC32 y su tamaño al descomprimir.
- **Determinismo.** La cabecera no lleva fecha ni nombre (`mtime=0`). Con la misma versión de zlib, los mismos bytes lógicos dan los mismos bytes comprimidos. Una versión distinta de zlib puede producir otros bytes comprimidos con el mismo contenido. Por eso la equivalencia entre generaciones se comprueba con la huella lógica (D-073) y no con el archivo.
- **Escritura.** Se escribe en `*.tmp` y se renombra con `os.replace`, como antes.

**Medido.** En el fragmento de 5 minutos, gzip dejó el archivo en el 28 % del tamaño original (informe de revisión, sección 5). En el video sintético de 60 s usado para probar el instrumento, el 27 %. Ninguna de las dos cifras es una medición del video completo.

**Consecuencias.** Un archivo ya no se puede leer con un editor de texto sin descomprimirlo. Leerlo desde código usa `almacenamiento.leer_documento`.

---

## D-075. Limpieza de archivos de scoring y coherencia con la base

**Fecha:** Revisión posterior al scoring, aprobada por el usuario (D-R6, D-R7).
**Estado:** Implementada. Confirmación de borrado en el backend y eliminación lógica: no implementadas (ver abajo).

**Decisión.** La base de datos es la fuente de verdad. Los archivos son derivados.

1. **Al eliminar un video**, la base cambia en una transacción (video, análisis, generaciones y candidatos en cascada). Con la transacción confirmada se borran los archivos de `work/<id>/scoring` y las miniaturas. Se borran uno por uno: un archivo que falla no impide borrar los demás. El borrado solo toca `*.json.gz` y `*.tmp`, no sigue enlaces ni junctions, y quita los directorios si quedan vacíos. El original no se toca.
2. **Si un borrado falla**, se registra una advertencia con el número de archivos. La eliminación responde 204 porque la base ya está confirmada. Los archivos quedan huérfanos sin ninguna fila que apunte a ellos.
3. **Al arrancar el backend** se barre `work/<número>/scoring`:
   - En un video que ya no existe, se borran todos sus archivos propios, sin periodo de gracia.
   - En un video que existe, se borra un archivo que ninguna generación registra, o un `*.tmp`, si lleva más de una hora sin modificarse. Los recientes se conservan porque pueden ser de una escritura en curso.
   - Un archivo registrado nunca se borra por el barrido.
4. **Si el proceso muere** entre escribir el archivo y confirmar la transacción, el archivo queda sin fila y el barrido lo retira cuando cumple la hora de gracia. Si muere antes de escribirlo, la transacción se deshace y no queda nada.

**Garantías.**

- Una fila de generación nunca queda sin archivo por el borrado normal de un video: ambos se eliminan.
- Un archivo huérfano no es corrupción de datos. Ocupa disco hasta el siguiente arranque.
- Un archivo borrado o alterado fuera de la aplicación se detecta con `integridad` = `ausente` o `alterado`. No se repara solo.
- Un borrado confirmado en la base no se puede deshacer. No hay papelera ni eliminación lógica.

**No implementado.**

- *Tabla de archivos pendientes de borrar.* El barrido de arranque cubre el mismo caso sin un cambio de esquema, porque el criterio de huérfano sale de la base. La ventana de huérfanos dura hasta el siguiente arranque.
- *Confirmación en el backend.* `window.confirm` solo protege contra un clic accidental en la interfaz. El backend ya exige token de sesión, `Origin` y `Host` válidos, y rechaza con 409 un borrado con trabajos activos. Un cliente local con el token puede borrar un video sin confirmar. Con estos controles, y como el original nunca se toca y los análisis se pueden repetir, no se añadió un paso de confirmación. Lo que no se puede repetir son las generaciones y las revisiones de candidatos. Si el flujo de revisión se habilita, hay que revisar esta decisión: un token de confirmación efímero o la eliminación lógica con periodo de gracia.
- El mensaje de `window.confirm` se corrigió para nombrar lo que se pierde: análisis, generaciones y candidatos.

---

## D-076. Rechazos: resumen por generación y muestra limitada

**Fecha:** Medición real del MVP, aprobada por el usuario.
**Estado:** Implementada en la migración 0007 (aún no aplicada a ninguna base conservada; ver D-073).

**Decisión.** No existía una estructura que guardara el conteo y las estadísticas de los rechazos sin una fila por cada uno, así que se añadió la columna `generaciones.rechazos_resumen_json` en la migración 0007, sin crear una migración nueva.

- `rechazos_resumen_json` guarda el total, y por cada motivo la cantidad, el mínimo, el máximo, la media y los percentiles 50, 90 y 99 de la puntuación del evento, más las mismas estadísticas globales.
- En `candidatos` solo se guardan como fila los **propuestos** y, de los rechazados, los 5 de mayor puntuación de cada motivo (los más cercanos a pasar, que son los más útiles para diagnosticar). El resto queda solo en el resumen.
- Un rechazo sigue siendo `origen = 'rechazado'` con su motivo. Nunca se convierte en candidato publicable.
- El resumen forma parte del archivo de características y de la huella lógica (D-073).
- `candidatos_rechazados` en la API es el total real. `rechazos_guardados_como_muestra` es el número de filas guardadas.

**Consecuencia.** Un rechazo individual fuera de la muestra no se puede consultar. Se conserva su puntuación solo como parte de las estadísticas. Se puede recalcular entero con las entradas y el perfil, porque la generación es reproducible.

---

## D-077. Revisión humana de candidatos

**Fecha:** Flujo de revisión, aprobado por el usuario.
**Estado:** Implementada en backend y frontend. Migración 0008. Probada por API y en build; pendiente de prueba en navegador.

**Decisión.**
- Solo los candidatos propuestos se revisan. Los rechazos son estadísticos y responden 409.
- Cada decisión se guarda en `revisiones` (historial inmutable, con trigger que impide UPDATE). El estado vigente se mantiene en `candidatos.estado_revision`, que ya existía.
- Cada petición de decisión incluye `estado_esperado`, el estado que la persona vio. Si no coincide, o si la decisión ya estaba aplicada, el backend responde 409 y no registra nada.
- La generación no cambia al revisar. Su huella lógica y su hash de archivo siguen iguales.
- El proxy del frontend solo reenvía las rutas nuevas que están en la lista blanca de `destinos.ts`.

**Consecuencias.** Un rechazo individual no se puede revisar, solo su resumen y una muestra. El historial se borra con el video, como el resto de datos derivados.

---

## D-078. Exportación de candidatos aceptados a MP4

**Fecha:** Etapa de exportación, aprobada por el usuario.
**Estado:** Implementada en backend y frontend. Migración 0009. Probada con FFmpeg y FFprobe reales y por la interfaz.

**Decisión.**
- Solo se exportan candidatos propuestos y aceptados. Un lote con un candidato no aceptado no crea ninguna exportación.
- Cada exportación es un trabajo de la cola (`exportar_candidato`), con su fila en `exportaciones`. Guarda el candidato, la generación, el video, el formato y el intervalo copiado del candidato.
- Formatos: `original` (resolución y FPS de la fuente, H.264 CRF 18, AAC 192 kbps) y `vertical_9_16` (1080x1920; el video entra completo, centrado, sobre un fondo del mismo video escalado y desenfocado).
- El recorte usa `-ss` antes de `-i` con re-codificación, para que el inicio sea exacto a fotograma y no al keyframe.
- Los clips se guardan en `data/exportaciones/<proyecto>/<video>/<generacion>/<candidato>-<formato>.mp4`, dentro del proyecto y fuera de `%TEMP%`. Se escriben en un `.tmp` y se renombran al final.
- Cada archivo se verifica con FFprobe antes de confirmarse: duración con tolerancia de 0,25 s, resolución esperada, FPS igual al de la fuente (±0,05) y códec H.264. Si algo no cuadra, el archivo se borra y la exportación queda fallida con el motivo.
- Una exportación activa o completada es única por candidato y formato: un índice único parcial lo garantiza en la base. Pedir lo mismo devuelve la existente. Las fallidas y canceladas no bloquean un reintento y quedan como historial.
- El video original solo se lee. Eliminar un video borra sus clips, y no se permite si hay una exportación en curso.

**Consecuencias.** Medido: el original de 23 s pesa 7,8 MB (unos 2,7 Mbps) y el vertical de 30 s pesa 20 MB (unos 5,3 Mbps). Una exportación vertical de un 720p agranda la imagen a 1080 de ancho. No hay exportación de texto de publicación ni un ZIP con varios clips.

---

## D-079. Generador de texto detrás de una interfaz, con plantillas como primera implementación

**Fecha:** Generación de contenido local, aprobada por el usuario el 2026-11-30.
**Estado:** Implementada en backend y frontend. Probada con pruebas unitarias, de servicio y de API.

**Decisión.**
- La generación de títulos, descripciones, copy y etiquetas pasa por el protocolo `GeneradorTexto` (`backend/app/modules/contenido/generadores.py`).
- La primera implementación, `plantillas_senales` 1.0.0, usa plantillas fijas y reglas. No usa modelos, red ni dependencias nuevas.
- El generador activo se fija en `GENERADOR_ACTIVO` (`service.py`). Para cambiarlo basta con otro objeto que cumpla el protocolo. Ningún otro módulo cambia.
- Un modelo de lenguaje local o la transcripción no se incluyen. Requieren autorización aparte, por las decisiones de dependencias de `AGENTS.md`.
- El módulo consulta candidatos con `candidates.service.detalle_candidato`, una función de solo lectura que se agregó. No lee tablas de otros módulos.
- Solo se escribe contenido para candidatos propuestos y aceptados.

**Consecuencias.** El proxy del frontend solo reenvía las tres rutas nuevas (`candidatos/{id}/contenido` en GET, `generaciones` y `ediciones` en POST). Se agregaron a `lib/proxy/destinos.ts`. El panel de contenido se abre desde la tabla de exportación. No se modificaron scoring, detectores, exportación ni los MP4.

## D-080. Contenido en versiones inmutables con historial

**Fecha:** Generación de contenido local, aprobada por el usuario el 2026-11-30.
**Estado:** Implementada. Migración 0010.

**Decisión.**
- Cada generación y cada edición manual añade una fila a `contenidos_clip`. Las filas no se modifican: un trigger lo impide.
- El contenido vigente de un candidato es la fila de `numero` más alto. Las versiones anteriores siguen en el historial.
- Cada fila guarda: origen (`generado` o `manual`), fuente (`senales`, `transcripcion` o `ninguna`), generador y versión, perfil y versión del perfil, idioma, estado, texto, avisos, señales usadas y una huella (`entradas_digest`) de los datos medidos.
- Una edición manual conserva el generador y la fuente de la versión sobre la que se editó.
- El historial se borra en cascada con su candidato, y el candidato con su video. El proyecto no se borra mientras tenga videos. No deja archivos en disco.
- Se marca como desactualizado el texto vigente cuya huella ya no coincide con los datos medidos.

**Consecuencias.** Generar dos veces con el mismo generador y los mismos datos produce el mismo texto. La regeneración sirve después de un cambio en los datos o en el generador. Un texto escrito a mano no tiene generador propio.

## D-081. Sin transcripción, el texto solo describe señales medidas

**Fecha:** Generación de contenido local, aprobada por el usuario el 2026-11-30 con siete condiciones.
**Estado:** Implementada. Cubierta por pruebas que buscan palabras de suceso en todos los textos generados.

**Decisión.**
- El generador solo nombra características que se miden sin transcripción: subida de volumen, salto de volumen, movimiento por encima de lo habitual, cambios de escena, cambio de brillo y volumen tras una pausa.
- `densidad_habla` y `palabras_clave` no producen texto. Sin transcripción valen cero.
- El título tiene la forma `Fragmento mm:ss–mm:ss, marcado por señales técnicas`. Nombra el intervalo y no nombra ninguna señal. Las señales aparecen en la descripción, con la frase "Señales detectadas".
- Todo texto generado lleva el aviso "Texto basado en señales técnicas. No describe lo que ocurre en el video." y la etiqueta "Generado con señales técnicas".
- Si las señales no bastan, el estado es `contexto_insuficiente`, sin título ni descripción. La persona puede escribir el texto a mano.
- El texto escrito a mano lleva el aviso "Texto escrito o editado a mano" y su origen se muestra aparte.
- Las etiquetas (hashtags) salen del perfil, por ejemplo `#gaming` para el perfil gaming, y no nombran personas ni juegos.

**Consecuencias.** Los títulos no hablan de eliminaciones, victorias, enfrentamientos ni conversaciones. Esa información requiere transcripción o un analizador visual, que no existen todavía. Las pruebas comprueban una lista de palabras de suceso. No detectan afirmaciones formuladas con otras palabras.
## D-082. Paquete de publicación en ZIP
**Fecha:** Paquete de publicación, implementación autorizada por el usuario.
**Estado:** Implementada. Migración 0011. Pendiente de aprobación formal del usuario, por ser una decisión nueva.
**Contexto.** El usuario necesita llevar los clips exportados y sus textos fuera de ClipperAI en un solo archivo. Los MP4 pesan gigabytes, así que el archivo no puede generarse dentro de una petición HTTP ni cargarse en memoria.
**Decisión.**
- La generación del ZIP es un trabajo de la cola (empaquetar_publicacion), igual que la exportación. La API crea el trabajo y devuelve id. El frontend consulta el estado cada 2 segundos (D-010).
- El ZIP se guarda en data/paquetes/<video_id>/<paquete_id>.zip. Se escribe primero en un .tmp del mismo directorio, se renombra con os.replace y solo después el paquete pasa a completado, en la misma transacción que confirma el segmento. Nunca se usa %TEMP%.
- Entran solo candidatos con estado_revision = aceptado, con exportación completado y archivo presente con el tamaño registrado. Los candidatos descartados no aparecen ni en la vista previa ni en el índice.
- Los MP4 se copian en bloques de 1 MiB y se guardan sin compresión (ZIP_STORED), porque ya están comprimidos. Cada bloque pasa por SHA-256, que se compara con la huella que dejó la exportación. Si no coincide, el paquete falla y se borra el temporal.
- El texto de cada clip es la versión vigente de contenidos_clip. El paquete no regenera ni sustituye textos, así que una edición manual se conserva.
- Subtítulos: ClipperAI no genera SRT, así que la carpeta subtitulos/ no se crea. El índice lo indica.
- El nombre de descarga es ClipperAI_<proyecto>_<AAAA-MM-DD_HHMM>.zip, con el nombre del proyecto saneado a ASCII. Se guarda en la fila al crear el paquete.
- Un paquete activo (en cola o en curso) es único por video. Pedir otro devuelve el existente.
- Al eliminar un video, se borran sus ZIP y se rechaza la eliminación si hay un paquete en curso.
- El proxy reenvía Content-Disposition para que el navegador conserve el nombre del archivo.
**Alternativas descartadas.**
- Generar el ZIP en la petición HTTP. Bloquea la API durante minutos con archivos grandes y no tiene recuperación.
- Guardar el ZIP en %TEMP%. Windows puede borrarlo y no pertenece al directorio de datos.
- Regenerar el texto en el momento de empaquetar. Sustituiría ediciones manuales.
**Consecuencias.** Cada paquete ocupa espacio en disco hasta que se elimine el video. Los temporales que queden tras un cierre abrupto del proceso no se limpian todavía.

## D-083. Modelo inicial de transcripción: base
**Fecha:** Integración de faster-whisper, autorizada por el usuario.
**Estado:** Aprobada por el usuario. No sustituye a D-002, que fijaba small como modelo del MVP. small queda aplazado.
**Decisión.**
- El modelo inicial del MVP es ase (faster-whisper, CTranslate2, CPU, INT8).
- Motivo: equilibrio inicial entre tamaño y capacidad en un equipo sin GPU. La medición real del 2026-11-30 (10 minutos de Warzone) mostró que ase tarda unos 47 s en CPU y pesa 145 MB. Su calidad en español es irregular en audio de juego con micrófono.
- 	iny (75,5 MB) es la alternativa si el rendimiento de ase no alcanza.
- small (483,5 MB según Hugging Face) queda aplazado hasta disponer de mediciones con la misma muestra.
- El modelo se elige con CLIPPERAI_MODELO_WHISPER (	iny, ase o small). Cambiarlo no exige modificar código.
- Dependencia: aster-whisper==1.2.1 (requiere ctranslate2 4.9.1, av 19.0.2, onnxruntime 1.32.0, huggingface-hub 2.5.0, tokenizers 0.23.3 y tqdm). Se añadieron 17 paquetes al lock y no cambió la versión de ningún paquete ya presente.
**Consecuencias.** La descarga del modelo es el único acceso a la red. Después la transcripción funciona sin red (local_files_only=True).

## D-084. Transcripción como módulo desacoplado sobre la cola de trabajos
**Fecha:** Integración de faster-whisper, autorizada por el usuario.
**Estado:** Implementada. Migración 0012.
**Decisión.**
- modules/transcripcion/ contiene: daptador.py (el único archivo que importa aster_whisper), udio.py (PCM mono de 16 kHz por tubería de FFmpeg, sin WAV), srt.py (funciones puras), modelos.py (disponibilidad y descarga), service.py, epository.py, 	area.py y outer.py.
- La transcripción es el trabajo 	ranscribir_video de la cola existente, con reclamo atómico, token de ejecución y recuperación de D-029. No hay hilos propios.
- Persistencia: 	ranscripciones (una ejecución, con su intervalo, modelo, idioma, estado y SRT), segmentos_transcripcion y palabras_transcripcion. Los segmentos, las palabras y el estado se escriben en la misma transacción.
- Modelos en data/models/whisper/<nombre>/. La caché de Hugging Face se fija en esa carpeta y no usa %USERPROFILE% ni %TEMP%. Solo python -m app.modules.transcripcion.modelos <nombre> descarga, y solo un modelo por orden.
- Si el modelo configurado no está descargado, la solicitud responde 503 con la instrucción para descargarlo. No crea trabajo.
- El video original solo se lee. FFmpeg decodifica el intervalo pedido y no se escribe ninguna copia.
- Un intervalo permite transcribir un tramo del video. Así se pueden recuperar los segmentos de un candidato sin transcribir la hora completa.
**Consecuencias.** Un motor distinto necesita solo otro adaptador con la forma de 	ranscribir. El audio decodificado vive en memoria: unos 220 MB por hora de audio en float32.

## D-085. Subtítulos SRT agrupados por palabras con tiempos del motor
**Fecha:** Integración de faster-whisper, autorizada por el usuario.
**Estado:** Implementada y medida en un tramo de 10 minutos. Pendiente de revisión de calidad con más muestras.
**Decisión.**
- Con word_timestamps, las palabras se agrupan en bloques. Un bloque se cierra al superar 72 caracteres, 7 s o una pausa de 1,5 s entre palabras. Sus tiempos son los de sus palabras.
- Sin palabras (respaldo), el texto largo se parte por palabras completas y el tiempo se reparte por caracteres. Es una aproximación y se marca así en el resumen.
- Los bloques no se solapan. Un solape se corrige desplazando el inicio y se cuenta en las estadísticas.
- Cada bloque tiene como máximo dos líneas de 42 caracteres. El archivo es UTF-8 con saltos LF.
- Sin voz reconocible, la transcripción falla con un mensaje y no se crea un SRT vacío.
- El texto de condicionar_texto_previo se mantiene en su valor del motor (True). La variante False se midió y no mejoró el resultado de forma clara en la muestra (ver informe).
**Consecuencias.** El SRT no está integrado todavía con el generador de contenido ni con el paquete ZIP. Esa integración espera a la revisión de calidad.

## D-086. Comparación de base y small en el mismo tramo: small como candidato, sin cambio de predeterminado
**Fecha:** 2026-12-12. Medición pedida por el usuario sobre el tramo central de 10 minutos de Warzone.mp4.
**Estado:** Propuesta, pendiente de aprobación del usuario. El modelo predeterminado no cambió. D-083 sigue vigente.
**Decisión.**
- Se propone adoptar small como modelo predeterminado en una fase posterior. Para eso debe cumplir tres condiciones: tiempo repetido en al menos tres ejecuciones por modelo, WER frente a una transcripción humana de 1 o 2 minutos, y una segunda muestra de otro tramo.
- Mientras tanto, CLIPPERAI_MODELO_WHISPER sigue en base y no se modifica el código.
- Motivo de calidad: en la variante condicionada, small produce frases más coherentes, con mejor puntuación y sin términos sin sentido como los de base en los bloques 24, 28 y 29. En la variante sin condicionar, base repite frases tres o cuatro veces y small solo repite una frase corta. La mejora no está cuantificada: es una muestra de un tramo y no hay referencia.
- Motivo de recursos: small usa unos 756 MB de pico en el proceso Python frente a 503-509 MB de base (+49 %). Con 3,4 GB libres cabe en el equipo.
- El tiempo no decide. Las dos mediciones de base dieron 42,5 s y 46,8 s para la misma configuración, y small dio 29,3 s. Hace falta repetir antes de afirmar cuál es más rápido.
**Alternativas descartadas.**
- Adoptar small ya como predeterminado. Se descarta por la restricción de no cambiar el modelo predeterminado en esta fase, y porque la mejora no está medida con referencia.
- Mantener base sin más medición. Se descarta porque small es mejor en esta muestra, y el coste de memoria es asumible.
- Usar tiny. No se descargó ni se evaluó; el informe anterior ya indicó que tiene menos capacidad que base.
**Consecuencias.** Si se aprueba, el cambio es de configuración (CLIPPERAI_MODELO_WHISPER), y el modelo small debe estar descargado en data\models\whisper\small (ya lo está). La integración con el generador de contenido y con el ZIP sigue esperando la decisión de calidad. Ver el detalle en `docs/planificacion/informe_transcripcion_local.md`, sección «Comparación base frente a small».

## D-087. Validación de Whisper: el modelo predeterminado no cambia hasta completar segunda muestra y WER
**Fecha:** 2026-12-12. Validación pedida por el usuario tras D-086.
**Estado:** Decisión provisional. base sigue como predeterminado. La elección final queda pendiente de la segunda muestra, del WER y de la aprobación del usuario.
**Decisión.**
- `CLIPPERAI_MODELO_WHISPER` sigue en `base`. No se cambió la configuración ni el backend de producción.
- `small` sigue como candidato preferido por su salida estable (153 palabras en tres ejecuciones, frente a 122 a 178 de `base`) y por la calidad cualitativa de la muestra de 10 minutos.
- El tiempo no separa claramente los modelos: `small` tuvo media de 33,8 s y `base` de 37,2 s, con mediana invertida. La variación de RAM libre del host afecta a los tiempos.
- Coste de memoria: `small` usa unos 756 MB de pico del proceso, frente a 506 a 510 MB de `base`.
- No se tomará la decisión final hasta tener una segunda muestra audiovisual de unos 10 minutos distinta de Warzone, y un WER sobre 1 o 2 minutos transcritos por una persona. La segunda muestra está bloqueada: en el equipo solo hay dos clips de 7,6 s.
- El intervalo 25:31 a 30:34 tiene audio (volumen medio −18,3 dB) con 26,4 s de silencio. No se sabe si contiene voz; la escucha humana está pendiente. No se cambian parámetros globales por este caso.
**Alternativas descartadas.**
- Cambiar a `small` ya. Se descarta porque no hay WER ni segunda muestra, y el usuario pidió no cambiar sin aprobación expresa.
- Desactivar `vad_filter` de forma global para recuperar el intervalo. Se descarta sin evidencia de que el VAD esté descartando voz.
**Consecuencias.** La decisión final depende de tres entradas externas: un video de 10 minutos que aporte el usuario, una transcripción humana de referencia, y la escucha del intervalo. Ver `docs/planificacion/informe_transcripcion_local.md`, sección «Validación final de Whisper».

## D-088. Contenido contextualizado con la transcripción del intervalo del candidato
**Fecha:** 2026-12-12. Integración pedida por el usuario tras la validación de Whisper.
**Estado:** Implementada. Sin migración: no se crean tablas. Pruebas en `backend/tests/test_integracion_transcripcion.py`.
**Decisión.**
- Un candidato usa una sola transcripción terminada del video. Se prefiere la más reciente que cubre su intervalo por completo. Si ninguna lo cubre, se usa una parcial y el aviso lo indica. Las transcripciones no se combinan.
- Pertenencia por punto medio: un segmento o palabra entra en un clip si su punto medio cae en [inicio, fin). Un elemento que cruza un límite se asigna a un solo clip. Sus tiempos se recortan al intervalo.
- Con al menos 4 palabras en el intervalo, el texto cita el extracto reconocido («…») y se marca como reconocimiento automático, que puede contener errores. La versión queda como `fuente = transcripcion`. El título solo indica «con audio transcrito». No afirma sucesos.
- Con menos de 4 palabras, o sin texto en el intervalo, el generador usa señales y avisa del motivo. Sin transcripción alguna, el texto y los avisos son los de antes de D-088.
- La versión del generador pasa a 1.1.0 porque cambió su comportamiento.
- La huella de las entradas (`entradas_digest`) no incluye el campo de transcripción cuando no existe. Así las versiones anteriores no se marcan como desactualizadas. Si aparece una transcripción que solapa el candidato, la versión anterior sí queda marcada como desactualizada.
- Edición manual e historial no cambian.
**Alternativas descartadas.**
- Asociar toda la transcripción del video a cada candidato. Se descarta porque el encargo lo prohíbe y produciría texto de otros momentos.
- Título que describa la acción transcrita. Se descarta porque una frase aislada de la transcripción no respalda un título.
- Combinar varias transcripciones para cubrir un intervalo. Se descarta por complejidad: no hay una tabla de tramos. Se marca como pendiente si hace falta.
**Consecuencias.** El texto de la transcripción pasa a la descripción tal cual, con sus errores. Por eso el aviso es obligatorio y la revisión manual sigue siendo necesaria antes de publicar. El detalle de la validación con video real está en `docs/planificacion/informe_transcripcion_local.md`.

## D-089. Subtítulos SRT por clip, generados al empaquetar y solo con cobertura completa
**Fecha:** 2026-12-12. Integración pedida por el usuario tras D-088.
**Estado:** Implementada. Pruebas unitarias y de paquete con SQLite real y ZIP.
**Decisión.**
- El SRT de cada clip se genera al planificar el paquete, a partir de las palabras del intervalo, con el generador existente de `srt.py`. No se guarda en disco ni en base de datos, así que no hay una copia que pueda quedar desincronizada.
- Los tiempos del SRT son relativos al inicio del clip. Empiezan en cero.
- Se generan solo con cobertura completa. Con cobertura parcial el SRT quedaría incompleto, y se omite.
- Si el intervalo no tiene palabras, no se crea archivo. El paquete se genera igual y el índice indica que no hay subtítulos.
- Ruta dentro del ZIP: `subtitulos/clip_NN.srt`, con la misma numeración que los MP4 y los textos (`clip_NN`). El encargo mostraba `candidato_001`, pero se mantiene la convención existente del paquete.
- El índice dice cuántos clips llevan subtítulos. Si ninguno lleva, conserva el texto anterior.
- El SRT se escribe en UTF-8 con LF, igual que el SRT de la transcripción.
**Alternativas descartadas.**
- Persistir el SRT por clip. Se descarta porque añade una tabla o archivos que duplican la transcripción y deben sincronizarse.
- Crear un SRT vacío cuando no hay texto. Se descarta por el encargo.
**Consecuencias.** Cada descarga del paquete recalcula los SRT desde la base. Si la transcripción cambia, el paquete nuevo refleja el cambio. Un paquete ya descargado no cambia.

## D-090. Estado de transcripción y fuente del contenido en la lista de candidatos
**Fecha:** 2026-12-12. Cierre de la integración pedido por el usuario.
**Estado:** Implementada y verificada con la API real y con el proxy del frontend. Sin migración.
**Decisión.**
- `GET /generaciones/{id}/candidatos` añade a cada candidato `transcripcion` (`disponible`, `cobertura`, `texto_suficiente`, `subtitulos`) y `contenido_fuente` (`senales`, `transcripcion`, `ninguna` o null si no hay contenido). Son campos nuevos y aditivos: los consumidores anteriores no cambian.
- El cálculo es por lote. Una consulta trae las transcripciones completadas del video, una carga de segmentos y palabras por cada transcripción usada, y una consulta trae las fuentes vigentes. No hay consultas por candidato.
- La composición está en `contenido.service.estado_de_candidatos`, y la llama el router de candidatos. Así `candidates` no depende de la transcripción; el router compone.
- `texto_suficiente` usa `MINIMO_PALABRAS_TEXTO` del generador. Hay un solo umbral.
- La interfaz muestra dos etiquetas discretas en la tarjeta del candidato. No añade peticiones.
**Alternativas descartadas.**
- Endpoint aparte. Habría añadido una petición por revisión y duplicaría la carga de la lista.
- Calcular el estado en el frontend a partir de las palabras. Duplicaría la regla del backend y la mantendría en dos sitios.
**Consecuencias.** La lista hace más trabajo en el servidor, proporcional a las palabras del video. Con videos de varias horas hay que medir ese coste antes de dar el flujo por bueno.

## D-091. Panel "Procesar video" en la pantalla de revisión y cuatro rutas nuevas en el proxy
**Fecha:** 2026-12-14. Primer incremento del enfoque MVP iterativo pedido por el usuario.
**Estado:** Implementada. Verificada con una prueba real por el proxy del frontend (ver Consecuencias). La pantalla no se vio en un navegador: solo se comprobó que se genera sin error y que contiene los controles.
**Problema.** La interfaz no tenía ningún control para iniciar el análisis ni para generar candidatos. Todo el flujo anterior a la revisión se ejecutaba por API o por scripts. La pantalla de Inicio lo decía ("Todavía no hay un control para iniciar el análisis").
**Decisión.**
- Un panel `PanelProcesamiento` encima de la revisión de cada video. Muestra tres pasos (análisis de audio y video, candidatos, transcripción) con su estado, un selector de perfil, una casilla para transcribir y cuatro acciones: "Procesar video completo", "Solo analizar", "Generar candidatos" y "Solo transcribir". Consulta el estado cada 2 segundos (D-010) y, si ya había un trabajo en curso al abrir la pantalla, sigue su avance.
- `VistaRevision` une el panel y la revisión. Al crearse una generación nueva, la revisión se vuelve a montar y recarga sus candidatos.
- No hay endpoint ni orquestador nuevo en el backend. El panel encadena las llamadas que ya existían.
- Rutas añadidas a la lista blanca del proxy: `GET perfiles`, `POST videos/{id}/generaciones`, `GET videos/{id}/transcripciones` y `POST videos/{id}/transcripciones`. Las de análisis, trabajos y generaciones ya estaban.
- La lógica de estado de los pasos está en `lib/procesamiento/estado.ts` y no depende de React.
**Alternativas descartadas.**
- Un endpoint de backend que orqueste todo el proceso. Habría duplicado la cola de trabajos y esperaba a tener evidencia de qué pasos conviene encadenar.
- Una página aparte. Los usuarios ya llegan a la revisión desde la lista de videos, y el panel ocupa poco.
**Consecuencias.**
- Mientras la pantalla está abierta, el panel sigue el trabajo. Si se cierra, el trabajo continúa en el servidor y al volver se retoma el seguimiento del análisis y la transcripción. La generación de candidatos dura unos 2 s, así que no se retoma.
- Si se pide una generación con un perfil que ya tiene una, se crea otra nueva (no reemplaza).
- Prueba real por el proxy con `Warzone.mp4` (57 min) y datos nuevos en `data/experimentos/e2e_ui/`: análisis 154 s, candidatos 2 s por perfil, transcripción 302 s, 7 exportaciones (5 originales y 2 verticales) en unos 220 s, paquete ZIP en 6 s (92,3 MB, 15 entradas, integridad correcta). Total del recorrido: unos 11,5 minutos. `gaming` repite 10 propuestos y 225 rechazos.
- Pendiente: probar el panel en un navegador real.

## D-092. Perfil experimental `gaming_exp1` junto a la línea base `gaming`
**Fecha:** 2026-12-14.
**Estado:** Implementada. Sin validación estadística. `gaming` y `automatico` no cambian.
**Evidencia.** Evaluación humana de 30 fragmentos de Warzone (una persona, y 12 con una segunda). Ver `docs/planificacion/informe_evaluacion_humana_scoring_warzone.md`. En esa muestra, el límite de 10 candidatos dejó fuera 2 clips que la persona consideró interesantes y que superaban el umbral, y el umbral de 40 y la regla de diversidad dejaron fuera otros 2.
**Decisión.** Nuevo perfil `backend/app/perfiles/gaming_exp1.json`, idéntico a `gaming` salvo tres valores: `maximo_candidatos` 20 (antes 10), `umbral_minimo` 30 (antes 40) y `diversidad.minimo_familias` 1 (antes 2). Se elige en el selector del panel de procesamiento y se compara con `gaming` en la revisión, que ya filtra por perfil.
**Resultado sobre la muestra etiquetada (`scripts/experimento_perfiles.py`, solo lectura, el motor actual sobre una variante en memoria, y el mismo resultado desde el archivo).**
- `gaming`: 10 propuestos; 5 Interesantes, 1 Ambiguo, 3 No interesantes y 1 No evaluable.
- `gaming_exp1`: 20 propuestos; 19 caen en fragmentos etiquetados: 11 Interesantes, 2 Ambiguos, 5 No interesantes y 1 No evaluable. Hay 1 propuesto sin etiqueta. Cubre 11 de los 13 fragmentos Interesantes de la muestra (`gaming`: 5).
- Los 10 mejores por puntuación son los mismos que en `gaming`. Las ganancias están en los puestos 11 a 20, de modo que la puntuación no ordena la calidad dentro de ese rango.
- Control de escala: quitar el movimiento con el umbral en 40 sube toda la puntuación y afloja el umbral sin decirlo. Con el umbral en 30 en ambos, quitar el movimiento aporta 1 Interesante más y 1 No interesante menos. Por eso `gaming_exp1` conserva el movimiento.
**Limitaciones.** La muestra se compuso a propósito con ventanas rechazadas, así que la cobertura medida es optimista y no es un recall. Los candidatos sin etiqueta no se pueden juzgar. Solo hay un video.
**Consecuencias.** Se actualizaron las dos pruebas que listan los perfiles. El Inicio contará las generaciones de ambos perfiles. Cuando haya más videos etiquetados, `gaming_exp1` se promueve, se ajusta o se descarta.

## D-093. Títulos desde una frase del audio y título neutro sin audio; panel de procesamiento sin ejecuciones duplicadas
**Fecha:** 2026-12-14.
**Estado:** Implementada. Pruebas de backend verificadas. La pantalla no se vio en un navegador.
**Problema.** Los títulos eran "Fragmento 10:06–10:33, marcado por señales técnicas" o "Fragmento … con audio transcrito". Servían para identificar un candidato, no para publicarlo. El panel de procesamiento no mostraba qué video procesaba, dejaba pulsar botones mientras un trabajo seguía en el servidor al volver a la pantalla, no marcaba el paso fallido y un corte breve de red cortaba el seguimiento.
**Decisión.**
- Generador `plantillas_senales` 1.2.0. Con transcripción suficiente (4 palabras o más), el título es una oración literal del audio del clip, elegida así: pregunta, luego exclamación, luego la de longitud más cercana a 8 palabras; entre 4 y 14 palabras; se descartan las repetitivas (menos de 60 % de palabras distintas). Se pone mayúscula inicial, se quita el punto final y se corta en palabra completa a 70 caracteres. El texto para redes es la misma frase (hasta 200 caracteres). Si ninguna oración sirve, o no hay transcripción, el título es neutro: "Fragmento de 27 s (10:06–10:33)". No se añaden palabras ni se afirma ningún hecho.
- Un aviso nuevo indica que el título es una frase del audio reconocido y que debe confirmarse.
- Edición manual e historial inmutable sin cambios. No se instalan modelos ni dependencias.
- `PanelProcesamiento` muestra video, duración y perfil; marca el paso en curso y el paso fallido; muestra el avance de la transcripción; bloquea los botones mientras haya un análisis o una transcripción en curso en el servidor; tolera hasta 3 consultas fallidas seguidas al seguir un trabajo.
**Evidencia con datos reales (solo lectura, `data/experimentos/e2e_ui`, 20 propuestos de `gaming_exp1`).** 14 de 20 ventanas no tienen texto transcrito. De las 6 con texto, 5 produjeron título desde el audio y 1 quedó neutro. Con el modelo `base`, la transcripción de Warzone es a veces ilegible ("Puy se metí este zapo, huevo"), y el título la cita tal cual.
**Limitaciones.** Un título desde una frase del audio hereda los errores del reconocimiento. No se guarda la confianza del reconocimiento, así que el generador no puede descartar texto ilegible. Mejorar esto requiere guardar esa confianza o usar el modelo `small` (D-086), y queda como siguiente paso.

## D-094. Confianza del reconocimiento por segmento y títulos solo con texto fiable
**Fecha:** 2026-12-14.
**Estado:** Implementada y probada con datos sintéticos y con una copia de datos reales. Los criterios de fiabilidad son **provisionales**.
**Problema.** Con el modelo `base`, parte de la transcripción de Warzone es ilegible. El generador (D-093) la citaba como título porque no guardábamos ninguna medida de confianza.
**Decisión.**
- Migración `0013_confianza_transcripcion.sql` (solo `ALTER TABLE ... ADD COLUMN`, todas nulas): `segmentos_transcripcion.avg_logprob REAL`, `segmentos_transcripcion.no_speech_prob REAL` (0 a 1) y `palabras_transcripcion.probabilidad REAL` (0 a 1). Las transcripciones anteriores conservan NULL y no se reescriben.
- `avg_logprob` y `no_speech_prob` son los valores del motor para la ventana de decodificación (unos 30 s) del segmento: segmentos de una misma ventana comparten el valor. `probabilidad` es por palabra. El adaptador limita las probabilidades a [0, 1] y descarta valores no numéricos.
- El generador (`plantillas_senales` 1.3.0) usa solo tramos de segmentos fiables. Un segmento es fiable si `avg_logprob` está medido y es mayor o igual que -0,9, `no_speech_prob` (si existe) es menor o igual que 0,6, y la probabilidad media de sus palabras (si existe) es mayor o igual que 0,5. Un segmento dudoso corta el tramo, de modo que una oración no cruza de un tramo fiable a otro.
- Con texto fiable suficiente: título y texto para redes desde una frase de esos tramos (D-093). Con medidas pero sin texto fiable suficiente: título neutro, sin citar el texto, con un aviso. Sin medidas (transcripción anterior a esta decisión): título neutro, el texto sigue citándose en la descripción como antes, y un aviso pide volver a transcribir.
- Edición manual e historial inmutable sin cambios. La huella de las entradas (`entradas_digest`) no cambia para clips sin medidas, así que las versiones ya guardadas no figuran como desactualizadas.
**Criterios provisionales.** Los tres umbrales salen de 7 ventanas de un solo video (Warzone, `base` y `small`). Con ellos, `base` conserva 6 de 26 segmentos de esas ventanas, y ninguno de los de las ventanas que a simple vista eran ilegibles, aunque algunos de la ventana 37 siguen siendo dudosos. `small` conserva 15 de 29. No son definitivos: se revisarán con las medidas guardadas de al menos 2 o 3 videos más y con el criterio del usuario. Los valores están en constantes de `generadores.py` (`AVG_LOGPROB_MINIMO`, `NO_SPEECH_MAXIMO`, `PROBABILIDAD_PALABRAS_MINIMA`).
**Consecuencias.** Las transcripciones existentes dan títulos neutros hasta que se vuelvan a transcribir. `compression_ratio` y la probabilidad del idioma por ventana no se guardan. El scoring y los perfiles no cambian.


## D-095. Ajustes de los límites de un clip (migración 0014)
**Fecha:** 2026-12-21.
**Estado:** Implementada. Pruebas de backend verificadas y flujo comprobado con candidatos reales de Warzone2 a través del proxy. Las pantallas no se vieron en un navegador.
**Problema.** Los clips se exportaban siempre con el inicio y el fin del candidato, y `candidatos` es inmutable. No había forma de corregir un fragmento sin herramientas externas.
**Decisión.**
- Migración `0014_ajustes_clip.sql`: tabla `ajustes_clip` (solo inserciones). Cada fila guarda `numero`, `origen` (`manual`, `sugerencia` o `restaurado`), `inicio_ms`, `fin_ms` y un `detalle` opcional. Un trigger impide modificar filas y otro impide límites que sobrepasen la duración conocida del video. Las filas solo desaparecen en cascada al borrar su candidato.
- El ajuste vigente es el de mayor `numero`. Restaurar inserta una fila `restaurado` con los límites originales, que siguen en `candidatos` sin cambios. Guardar los mismos límites vigentes, o restaurar cuando ya son los originales, no añade filas.
- Reglas del servicio: solo candidatos propuestos; el inicio debe ser anterior al final; duración de 1 s a 10 min; el final no supera la duración del video más 1 s. `numero_esperado` evita pisar un ajuste hecho desde otra pestaña (409).
- `GET /candidatos/{id}/ajuste` devuelve límites originales, vigentes y el historial. `POST /candidatos/{id}/ajustes` guarda. `POST /candidatos/{id}/ajustes/restaurar` restaura. La lista de candidatos añade `limites` a cada uno. Los campos `inicio_ms` y `fin_ms` del candidato no cambian, así que los contratos existentes se mantienen.
- El video original nunca se modifica: los límites solo indican qué intervalo se exporta.
**Consecuencias.** Las pruebas que comprobaban la versión 13 del esquema pasaron a 14. El scoring, los perfiles y los detectores no cambian.

## D-096. Sugerencias de recorte calculadas con las señales guardadas
**Fecha:** 2026-12-21.
**Estado:** Implementada. Umbrales **provisionales**, calibrados con un solo video (Warzone2).
**Decisión.**
- `GET /candidatos/{id}/sugerencias-recorte` calcula al consultar, sin guardar nada, con las señales de `brillo`, `movimiento`, `cambio_escena` y `silencio`. Cada sugerencia mueve un solo extremo, cita la medida que la motiva y dice cuánto recorta. Tipos: pantalla negra (brillo menor que 0,08 durante 2 s o más), tramo casi estático (movimiento menor que 0,06 durante 4 s o más, con 1 s de margen), transición (cambio de escena en los primeros o últimos 12 s con poco movimiento al otro lado) y silencio (3 s o más con 0,5 s de margen). Si dos cortes del mismo lado caen a menos de 1,5 s, queda el de mayor prioridad en ese orden.
- Zona protegida: los segundos que puntúan el evento con 1 s de margen. Ninguna sugerencia entra en ella ni deja el clip por debajo de 1 s. Si el corte entra en el núcleo del evento (más amplio), la sugerencia lo avisa con `entra_en_nucleo`.
- "Casi estático" mide movimiento. No identifica un menú: la detección por el minimapa del HUD **no se integró**, porque exige analizar fotogramas y las señales guardadas no la permiten de forma fiable. La respuesta lo declara en `limitaciones`.
- No descarta candidatos, no toca el scoring ni los perfiles y no cambia los detectores.
**Evidencia (copia aislada de Warzone2, 30 candidatos propuestos).** 4 candidatos reciben sugerencias y 26 no. En ejemplos que el diagnóstico visual ya había señalado, el menú inicial del candidato 45 se detecta (movimiento entre 0 y 0,055 durante 9 s y silencio). El final con pantalla de resultados del 42 y el desvanecido del 41 no se detectan, porque las señales no los distinguen.
**Limitaciones.** Los umbrales salen de un video. No se midió la tasa de aciertos. Las sugerencias son un apoyo que la persona revisa y aplica.

## D-097. Exportación y paquete con los límites vigentes
**Fecha:** 2026-12-21.
**Estado:** Implementada y probada con FFmpeg real (sintético) y con exportaciones reales de Warzone2.
**Decisión.**
- La exportación toma los límites vigentes (D-095) y los guarda en su fila, como antes. El índice único `idx_exportaciones_activa` se recreó con `inicio_ms` y `fin_ms`: pedir lo mismo con los mismos límites devuelve la exportación existente; otros límites generan una nueva. Las exportaciones anteriores, sus filas y sus archivos se conservan.
- El archivo con límites ajustados se llama `{candidato}-{formato}-{inicio_ms}-{fin_ms}.mp4`, así no pisa el de otros límites. Con los límites originales conserva el nombre de siempre. `exportacion.service.ruta_de_exportacion` es la única función que lo decide.
- El paquete ZIP elige, para cada clip, la exportación completada con los límites vigentes. Si solo hay exportaciones de otros límites, el clip se omite con ese motivo. Los subtítulos y el texto se calculan con el intervalo vigente, y los SRT empiezan en cero respecto al nuevo inicio.
- Restaurar los límites originales vuelve a usar la exportación original ya hecha, si existe.
**Limitaciones.** Para exportar con límites nuevos hay que pedir la exportación de nuevo: el sistema no la lanza solo.

## D-098. Textos por plataforma dentro de `contenidos_clip`
**Fecha:** 2026-12-21.
**Estado:** Implementada. Sin migración.
**Decisión.**
- Los textos de TikTok, YouTube Shorts e Instagram Reels viven en `metadatos_json` de cada versión de `contenidos_clip` (clave `plataformas`). Las versiones siguen siendo inmutables y la edición añade una versión nueva. Una edición sin `plataformas` conserva las de la versión anterior.
- Si nadie escribió un texto propio, se derivan del texto general vigente sin añadir información (se recorta en palabra completa). Límites de ClipperAI: TikTok 300 caracteres y 5 etiquetas; Shorts 100 de título, 500 de descripción y 3 etiquetas; Reels 500 y 10 etiquetas. No son los límites de las plataformas.
- El contenido describe el intervalo vigente. Ajustar los límites cambia la huella de las entradas, así que el texto guardado figura como desactualizado, igual que con los demás datos medidos.
- No se añadió una nueva fuente de texto: el texto generado sigue obedeciendo los criterios de confianza de D-094.
**Limitaciones.** Los subtítulos no se editan a mano en esta versión.

## D-099. Editor de clips y flujo de ocho pasos
**Fecha:** 2026-12-21.
**Estado:** Implementada. `tsc`, ESLint y `next build` sin errores. **No se abrió en un navegador:** reproducción, arrastre y vista previa no están verificados visualmente.
**Decisión.**
- Ruta `proyectos/[id]/videos/[videoId]/editor?candidato=ID`, accesible desde Revisión y Exportación. Usa el reproductor `<video>` nativo con `/videos/{id}/stream`, una línea de tiempo con dos asas (arrastre, teclado ±0,1 s y ±1 s con Mayús), botones de ±0,1 s y ±1 s, marcar el extremo en la posición actual, vista previa del fragmento que pausa en el final, guardar, descartar cambios, restaurar y historial. Las sugerencias se aplican al borrador y solo se guardan al pulsar Guardar.
- Cuatro rutas nuevas en la lista blanca del proxy (`ajuste`, `ajustes`, `ajustes/restaurar`, `sugerencias-recorte`). El proxy sigue sin admitir PUT ni PATCH.
- `FlujoPublicacion` muestra ocho pasos calculados solo con datos del backend: importado, análisis, candidatos, revisados, editados (opcional), contenido, exportación y paquete. Cada clip aceptado muestra las etapas que alcanzó. El estado "paquete listo" avisa si hay exportaciones más recientes que el último ZIP.
- Sin dependencias nuevas.

## D-100. Mejoras de distribución y manejo del editor de clips
**Fecha:** 2026-12-21.
**Estado:** Implementada. `tsc`, ESLint y `next build` sin errores. Interacciones comprobadas con Chrome por DevTools sobre una copia aislada de Warzone2 (ver `validaciones/revision_visual_editor/mejoras/`).
**Decisión.** Solo frontend, sin cambios de backend, esquema ni contratos. Flujo de ocho pasos como barra compacta con detalles plegables (`FlujoPublicacion compacto`). Dos columnas en pantallas anchas: reproductor y línea de tiempo a la izquierda, y a la derecha el panel con duración, acciones y ajuste de inicio y final. Asas de 18 px con zona de agarre ampliada hacia afuera y compensación del punto de agarre, de modo que ampliar la zona no cambia los tiempos. Zona protegida como franja azul sólida y límites originales con rayado. La vista previa no mueve el video mientras se editan los límites y se reinicia, tras 250 ms sin cambios, desde el inicio vigente y con el final vigente.

## D-101. Preparación de publicaciones: textos por red, restaurar versiones, SRT y paquete ampliado
**Fecha:** 2026-12-21.
**Estado:** Implementada. Sin migración (todo cabe en `contenidos_clip`). Backend probado; el panel nuevo solo tiene `tsc`, ESLint y `next build` (webpack, en una copia): no se abrió en un navegador.
**Decisión.**
- Generador `plantillas_senales` 1.4.0. Descarta como texto los segmentos repetidos: un segmento idéntico a otro del mismo clip, o con menos de 60 % de palabras distintas. Si no queda texto fiable, el título es neutro y la preparación no se bloquea.
- Cada versión generada guarda un texto propio por red en `metadatos_json.plataformas` con los mismos hechos del clip: TikTok directo, Shorts con título y descripción, Reels con una frase natural. Solo cambia la presentación; no se añade información. Etiquetas `#shorts` y `#reels` para su red. Se aplican los límites de D-098.
- Restaurar una versión crea una versión nueva con su contenido (conserva origen, fuente y huella de entradas). No se borra ni modifica nada. Endpoint `POST /candidatos/{id}/contenido/versiones/{n}/restaurar`.
- SRT por clip con los límites vigentes: `GET /candidatos/{id}/subtitulos` (estado y motivo) y `GET /candidatos/{id}/subtitulos/archivo` (descarga). Reutiliza `subtitulos_del_intervalo`; solo con cobertura completa.
- Vista consolidada `GET /candidatos/{id}/preparacion`: estados derivados de los datos guardados (texto, plataformas, SRT, exportaciones con los límites vigentes y archivo en disco).
- El ZIP añade `publicacion/clip_NN_<red>.txt`, `metadatos/clip_NN.json` (límites, perfil, huellas SHA-256, versión del texto, SRT) y `README.txt`. Los MP4 y sus huellas no cambian. `archivos_total` de la vista previa cuenta los archivos nuevos.
- Cuatro rutas nuevas en la lista blanca del proxy (`restaurar`, `subtitulos`, `subtitulos/archivo`, `preparacion`).
**Limitaciones.** El título de una frase reconocida con confianza alta puede seguir siendo un error de reconocimiento (los criterios de D-094 son provisionales); por eso el texto lleva aviso y es editable. Los subtítulos no se editan a mano. Sin transcripción, los textos son neutrales (duración, intervalo y señales medidas).

## D-102. Biblioteca de clips del proyecto
**Fecha:** 2026-12-21.
**Estado:** Implementada. Sin migración. Backend probado (`test_biblioteca.py`, 10 pruebas; suite completa 772 pasan). Interfaz verificada en Chrome headless sobre una copia aislada de Warzone2 (`validaciones/biblioteca/`).
**Decisión.**
- Endpoint de solo lectura `GET /proyectos/{id}/biblioteca` (módulo `app/modules/biblioteca`). Reúne los candidatos propuestos de todos los videos del proyecto con el estado de cada etapa, calculado con las mismas fuentes que ya usan las demás pantallas: `ajustes.limites_vigentes`/`anotar`, `contenido.estado_de_candidatos` (SRT), `paquetes.estado_exportacion` (MP4 en disco con los límites vigentes), la versión vigente de `contenidos_clip` y los `metadatos/*.json` de cada ZIP. No guarda nada ni crea otra fuente de verdad.
- Consultas agrupadas por video (unas diez por video), no por candidato. No se puntúa, no se analiza y no se abre ningún video: la miniatura es el fotograma del análisis más cercano al centro del núcleo.
- Estados por etapa: `completado`, `en_progreso`, `no_iniciado`, `no_disponible` (la etapa no aplica, p. ej. exportar un descartado) y `atencion`. Un clip solo cuenta como exportado si hay un MP4 con sus límites vigentes; como contenido preparado si la versión vigente guardada tiene título; y como "en un paquete" si un ZIP lo incluye con sus límites vigentes.
- Filtros (revisión, editado, exportado, contenido, subtítulos, paquete, video, perfil, búsqueda por número), combinables con AND. Orden por identificador, duración, puntuación, última modificación y estado. Paginación de 24 (máximo 100). Los indicadores son del proyecto entero y cada candidato cuenta una vez.
- `paquetes.service._estado_exportacion` pasa a ser público (`estado_exportacion`) para reutilizarlo; su lógica no cambia.
- Frontend: ruta `/biblioteca?proyecto=ID` y enlace "Biblioteca" en la navegación principal. Tarjetas con acciones que navegan a las pantallas existentes. El detalle lateral reutiliza `PanelContenido` para preparar la publicación. `PanelRevision` admite `?generacion=G&candidato=C` para abrir un candidato concreto; sin esos parámetros se comporta igual que antes.
- Cinco rutas de consulta nuevas en la lista blanca del proxy, con validadores cerrados (`estado_revision`, `identificador`, `verdadero`, `orden_biblioteca`, `direccion`).
**Limitaciones.** Los ZIP creados antes de D-101 no tienen metadatos: sus clips no cuentan como "en un paquete". El filtrado y la paginación se hacen en el backend después de calcular todos los clips del proyecto; para proyectos con miles de candidatos convendría filtrar en SQL. El aviso de "texto desactualizado" solo aparece en el detalle (calcularlo para todos exigiría leer la transcripción de cada candidato).

## D-103. Análisis de contexto visual (MVP)
**Fecha:** 2026-12-22.
**Estado:** Implementada. Migración 0015. Backend probado (`test_contexto_visual.py`, 18 pruebas; suite completa 790 pasan). Probado con Warzone y Warzone2 reales en copias aisladas e interfaz en Chrome headless (`validaciones/contexto_visual/`).
**Decisión.**
- Módulo independiente `app/modules/contexto_visual`: muestreo (1 imagen por segundo a 320 px, por bloques de 5 min con la captura por tubería de `vision`), clasificador por reglas (función pura), relación con candidatos (función pura), tarea en la cola de trabajos y API. No usa OCR ni modelos; no instala nada.
- Señales: densidad de bordes (Canny) en las cuatro esquinas y en el centro, brillo, contraste y movimiento (mismo cálculo que `vision.medidas`). La esquina del HUD se elige por persistencia; el video "tiene HUD" solo si esa esquina supera 0,18 en el 40 % de las muestras no negras y hay movimiento de juego. Sin HUD, todo lo que no es negro queda `desconocido`.
- Categorías emitidas: gameplay, menú, resultados o repetición final, cinemática o transición, pantalla negra, transporte (vista aérea, confianza baja) y desconocido. `espectador` existe en el vocabulario pero no se emite: el espectador conserva el HUD.
- Persistencia: tabla nueva `contextos_visuales` (0015). No se reutilizaron `analisis`/`senales` porque su vocabulario de señales es cerrado y lo usan los candidatos y el proxy: añadir tipos habría tocado el scoring. Una fila por ejecución, un solo análisis activo por video, borrado en cascada con el video. Guarda las medidas por muestra: si cambia `VERSION_CLASIFICADOR`, se reclasifica al leer sin volver a abrir el video.
- Relación con candidatos: composición por contexto con los límites vigentes, predominante, fracción de gameplay, advertencias y sugerencias. Las sugerencias solo recortan tramos no gameplay pegados a un borde, nunca entran en la zona protegida (si los segundos clave caen dentro del tramo, recorte parcial hasta la zona) y exigen confianza media; si el tramo incluye "resultados o repetición final", la confianza es siempre baja y se avisa, porque la repetición de la baja final puede ser el mejor momento.
- Integración: las sugerencias se suman a `GET /candidatos/{id}/sugerencias-recorte` (el editor ya las aplica al borrador; nada se guarda solo) y sustituyen la limitación `menus_por_minimapa` de D-096. La biblioteca añade `contexto` a cada clip. Editor: banda de contexto bajo la línea de tiempo y botón para analizar. Detalle de la biblioteca: sección "Contexto visual". Tres rutas nuevas en el proxy.
**Limitaciones.** Umbrales de Warzone/Warzone2 (720p, interfaz en español): otro juego puede dar `desconocido`. Victoria y repetición de la baja final no se distinguen. El helicóptero se confunde a veces con gameplay sin HUD (transporte, confianza baja). Espectador y redespliegue no se reconocen. Análisis completo obligatorio (no por intervalos).

## D-104. Selector inteligente de clips (MVP)
**Fecha:** 2026-12-22.
**Estado:** Implementada. Sin migración. Backend probado (`test_seleccion.py`, 18 pruebas; suite completa 808 pasan). Probado con Warzone y Warzone2 reales en copias aisladas e interfaz en Chrome headless (`validaciones/seleccion/`).
**Decisión.**
- Módulo `app/modules/seleccion`: `criterios.py` (evaluación por criterios, función pura), `diversidad.py` (selección diversa, función pura), `entradas.py` (arma la entrada con lo que ya carga la biblioteca), `service.py` y `router.py` (`GET /proyectos/{id}/seleccion`).
- No se persiste nada: se calcula al leer con puntuación, desglose, segundos del evento, contexto visual (D-103), transcripción con confianza (D-094) y estado de revisión. Sin migración ni fuentes duplicadas; cualquier cambio de datos se refleja en la siguiente lectura. Cada evaluación lleva `version` del selector.
- Criterios en grupos: dentro de un grupo solo cuenta el hallazgo más fuerte (no se penaliza dos veces la misma circunstancia). Índice orientativo = 50 + suma de grupos, 0-100 en pasos de 5. La categoría combina índice, confianza y señales contradictorias. La confianza mide la evidencia, no la calidad.
- Reglas conservadoras: el audio solo no suma (debe coincidir con cambios en la imagen); solo menú y negro restan; resultados o repetición final, transición, transporte y desconocido no restan y piden revisión; la transcripción solo suma con texto fiable; sin análisis de contexto un pendiente es "información insuficiente".
- Diversidad: entran solo "muy prometedor" y "prometedor", no descartados; solape o menos de 20 s con un elegido -> alternativa de ese elegido; como máximo 3 por cada 10 min de video; máximo 10 (configurable). Nunca se rellena con peores; si hay menos de 5, se avisa.
- Biblioteca: cada clip trae `recomendacion`; filtro `recomendacion` y orden `recomendacion` (por defecto); recuentos `por_recomendacion`. La biblioteca abre en "Selección recomendada" (tarjetas, detalle y acciones existentes) con "Todos los candidatos" al lado.
- Para ello `relacion.analizar_candidato` (D-103) devuelve también `tiene_hud`.
**Limitaciones.** Umbrales y reglas fijados a mano con Warzone/Warzone2; no es un modelo entrenado. No distingue "movimiento sin acción" de combate (dos fragmentos no interesantes de Warzone quedaron en la selección). El aceptado en revisión suma 10 puntos: en las copias de Warzone las aceptaciones las hicieron scripts de validación anteriores.

## D-105. Flujo completo de producción de clips (MVP)
**Fecha:** 2026-12-22.
**Estado:** Implementada. Sin migración. Backend probado (`test_produccion.py`, 21 pruebas sintéticas; suite completa 829 pasan, 2 omitidas). Probado con Warzone y Warzone2 reales en una carpeta de datos aislada, con dos reinicios del backend a mitad de un trabajo, e interfaz en Chrome headless (`validaciones/flujo_produccion/`).
**Decisión.**
- Módulo `app/modules/produccion` (`service.py`, `router.py`). `GET /proyectos/{id}/produccion[?video_id=]` devuelve por video diez etapas (importado, audio, video, contexto visual, transcripción, selección recomendada, revisión, edición, contenido, exportación) con estado, detalle, fecha, avance y si hay resultado; las cifras detectados / recomendados / aceptados / editados / con texto / exportados / en ZIP; los trabajos en curso; la siguiente acción y avisos. Se calcula al leer con los datos de los demás módulos (biblioteca D-102 y selector D-104 incluidos): no guarda nada.
- `POST /videos/{id}/produccion` (`perfil_id`, `contexto_visual`, `transcripcion`) encola lo que falta en este orden: análisis de audio y video, generación, contexto visual y transcripción. Lo completo o en curso no se repite. La cola ejecuta de a un trabajo por orden de id, así que la generación se encola antes de que termine el análisis y corre después; si el análisis falla, la generación falla con el mensaje de qué falta. Todo sigue en el servidor sin la pantalla abierta y la recuperación de la cola reanuda lo interrumpido.
- `candidates.service.crear` devuelve el trabajo de generación en cola o en curso del mismo video y perfil en lugar de crear otro (antes podía duplicarse), y admite `esperar_analisis` para el caso anterior. No se tocó el scoring, los detectores, los perfiles ni el selector.
- Siguiente acción por orden del flujo: archivo no disponible, análisis (reintentar, procesar o esperar), candidatos, revisar recomendados (si aún no hay aceptados), texto, exportación, ZIP y "listo". Con clips aceptados se sigue con ellos aunque queden recomendados sin revisar; eso se recuerda en el texto y en los avisos. Las etapas opcionales (contexto, transcripción, edición) no bloquean.
- Interfaz: resumen de producción en la página del proyecto (totales, fila por video con etapas, siguiente acción y "Procesar todos los videos"); panel de producción en la revisión; "Procesar video completo" usa el endpoint nuevo y suma el paso de contexto visual; la biblioteca acepta `?video=` y avisa del filtro en la vista recomendada.
**Limitaciones.** Una sola cola: una transcripción larga retrasa exportaciones pedidas después. El avance de audio y video solo distingue en cola o en curso. `FlujoPublicacion` (editor y exportación, 8 pasos) sigue calculándose en el frontend; no se unificó con este estado. En la validación real las decisiones de revisión, el ajuste, los textos y las exportaciones los hizo un script.