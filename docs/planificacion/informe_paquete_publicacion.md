# Informe: paquete de publicación en ZIP

Decisión de referencia: D-082 en `docs/decisiones.md`.

## Resumen

Un video con clips exportados puede generar un ZIP desde el panel de exportación. El ZIP contiene los MP4 de los clips
aceptados, su texto de publicación vigente y un índice. El ZIP se genera como trabajo de la cola y se descarga desde el
navegador.

## Implementado

**Backend (`backend/app/modules/paquetes/`)**

- `repository.py`: acceso a la tabla `paquetes`. No accede a otras tablas.
- `service.py`: planificación de qué entra en el paquete, vista previa, solicitud, consulta, descarga y limpieza al
  eliminar un video.
- `empaquetado.py`: textos por clip, índice y escritura del ZIP en bloques.
- `tarea.py`: tarea `empaquetar_publicacion` del worker, con temporal, verificación, renombrado y confirmación en una
  transacción.
- `router.py`: endpoints `POST /videos/{id}/paquetes/previa`, `POST /videos/{id}/paquetes` (202),
  `GET /videos/{id}/paquetes`, `GET /paquetes/{id}` y `GET /paquetes/{id}/archivo`.
- Migración `0011_paquetes.sql`.
- Registro de la tarea en `composicion.py`, router en `main.py`, y limpieza de ZIP en `videos/service.py`.

**Proxy**

- Rutas del paquete en la lista blanca de `frontend/src/lib/proxy/destinos.ts`. La descarga declara `application/zip`.
- `reenvio.ts` reenvía `Content-Disposition`. Esto también afecta a la descarga de MP4 existente: ahora el nombre
  de archivo llega desde el backend. No lo verifiqué en el navegador.

**Frontend**

- `components/exportacion/PaquetePublicacion.tsx`: sección dentro del panel de exportación. Muestra la vista previa
  (clips, archivos MP4, formatos, textos, subtítulos, tamaño y motivos de exclusión), el alcance (todos o los
  seleccionados en la tabla), el estado con consulta cada 2 segundos, el enlace de descarga y un historial de los
  últimos cinco paquetes. Si el último intento falló, ofrece reintentar y muestra el error.
- `lib/api/paquetes.ts` y tipos `Paquete` y `ResumenPaquete` en `lib/api/tipos.ts`.

**Pruebas**

- `backend/tests/test_paquetes.py`: 14 pruebas.
- Actualización de las aserciones de versión de migración de 10 a 11 en 7 archivos de `backend/tests/`: los cuatro
  indicados y tres más (`test_candidates_persistencia.py`, `test_candidates_revision.py`, `test_trazabilidad.py`), que
  fallaban con la misma aserción.

## Comprobado

| Verificación | Resultado |
|---|---|
| Pruebas nuevas del paquete (`test_paquetes.py`) | 14 de 14 pasan |
| Suite completa de backend | 629 pasan, 2 omitidas (las dos omitidas ya lo estaban antes) |
| Typecheck (`tsc --noEmit`) | Código de salida 0 |
| ESLint sobre `components/exportacion`, `lib/api`, `lib/proxy`, `lib/exportacion` | Código de salida 0 |
| Build de producción (`next build`) | Código de salida 0 |
| Descarga desde Edge headless | El ZIP se descargó con el nombre `ClipperAI_Validacion_paquete_2026-11-30_1636.zip` |
| Respuesta del proxy | HTTP 200, `Content-Type: application/zip`, `Content-Disposition: attachment; filename="…"` |
| Coincidencia del archivo | El ZIP descargado por Edge y el obtenido por el proxy son idénticos (300 521 bytes) |
| Estructura del ZIP | `testzip` sin errores, sin entradas duplicadas, sin rutas absolutas ni `..`, sin carpeta `subtitulos/` |
| MP4 dentro del ZIP | Tres MP4 con H.264 y AAC; dimensiones 640×360 y 1080×1920; duración 5 s |
| Texto vigente | `clip_01` conserva el texto editado a mano (versión 2) sin regenerar |
| Clip sin texto | `clip_02` no tiene `contenido/clip_02.txt`; el índice dice "Texto: no disponible" |
| Exclusiones | El candidato descartado no aparece en el ZIP ni en la vista previa; la exportación en cola aparece como no incluida |
| Índice | Sin rutas del equipo; lista los elementos no incluidos con su motivo |

Cobertura de pruebas (`test_paquetes.py`): vista previa, selección por candidatos, rechazo de candidatos no aceptados,
ids no válidos (422), paquete activo único, estructura y nombres del ZIP, MP4 idénticos a la exportación, texto con
edición manual, clip sin texto, reproducibilidad del MP4 con FFprobe, archivo faltante (se omite), archivo alterado
(el paquete falla y no deja temporales), limpieza al eliminar el video, bloqueo de eliminación con paquete en curso y
404 de paquete inexistente.

## Decisiones de almacenamiento y generación

- Generación asíncrona en la cola de trabajos, igual que la exportación. Motivo: los MP4 pesan gigabytes y el
  proceso no puede bloquear la API ni cargar archivos en memoria.
- ZIP en `data/paquetes/<video_id>/<paquete_id>.zip`. Escritura en `.tmp`, renombrado con `os.replace` y marca
  `completado` en la misma transacción del segmento. Sin `%TEMP%`.
- MP4 sin compresión dentro del ZIP (`ZIP_STORED`). El texto y el índice van comprimidos.
- Hash SHA-256 de cada MP4 mientras se copia, comparado con la huella de la exportación.
- Hash SHA-256 del ZIP completo guardado en la fila. La descarga comprueba que el archivo existe y que su tamaño
  coincide; no vuelve a calcular el hash.
- Nombre de descarga `ClipperAI_<proyecto>_<fecha>.zip`, guardado al crear el paquete.

## Pendiente

- Temporales `.zip.tmp` que queden tras un cierre abrupto del proceso. No se limpian todavía.
- Los paquetes anteriores se conservan en disco. No hay límite ni borrado manual.
- Subtítulos: ClipperAI no genera SRT. La carpeta `subtitulos/` se creará cuando exista un generador.
- Cancelar un paquete en curso desde la interfaz. Hoy solo se puede esperar a que termine.
- El selector "Solo los seleccionados" usa la misma selección de la tabla de exportación, no una selección propia.

## No verificado

- Estado de error y reintento en la interfaz. Está escrito en el código, pero no lo recorrí en el navegador.
- Cabeceras vistas desde el navegador. Edge descargó el archivo, pero el registro de red del navegador no capturó la
  respuesta. Las cabeceras se comprobaron con una petición directa a la misma ruta del proxy.
- Rendimiento con videos largos y paquetes de varios gigabytes. Solo probé clips sintéticos de 5 segundos.
- Apertura del ZIP con el explorador de archivos de Windows. Lo validé con `zipfile` y con FFprobe sobre los MP4.
- Nombre de descarga de los MP4 individuales tras reenviar `Content-Disposition`. No lo comprobé en el navegador.

## Notas de la validación

- Validación con datos sintéticos en `C:\Users\inder\clipperai_validacion\`, con un `CLIPPERAI_DATA_DIR` propio. No se
  tocó `data\clipperai.db` del repositorio.
- La primera ejecución del script de siembra terminó de forma anómala y dejó un video parcial (proyecto 1). La validación
  usa el proyecto 2.
- Durante la sesión apareció el commit `5ada7c9 Implementación del paquete de publicación` (autor `inderpaisa86`, 16:03).
  No lo creé yo. Incluye cambios previos sin commitear (contenido, revisión, estilos) y una versión intermedia de los
  archivos del paquete. Los cambios posteriores de esta sesión siguen sin commitear. El commit también incluye
  `frontend/next-env.d.ts`, así que su desaparición de `git status` se debe a ese commit.
- Decisión registrada en `docs/decisiones.md`, no en `docs/planificacion/decisiones.md`. Esa ruta no existe y
  `AGENTS.md` ubica el registro en `docs/decisiones.md`.
