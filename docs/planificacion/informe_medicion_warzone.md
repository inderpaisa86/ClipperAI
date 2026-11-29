# ClipperAI: medición con el video completo Warzone.mp4

**Fecha:** 2026-11-28
**Complementa:** `informe_decisiones_scoring.md` (que quedó con la medición pendiente).
**Resultados crudos:** `data/mediciones/warzone_completo/corrida1/` (`resultados.json`, `resultados.md`, base de datos y archivos de la medición). Fuera de Git. No se usó `%TEMP%`.
**Commits:** ninguno.

## 1. El video

| Dato | Valor |
|---|---|
| Archivo | `C:\Users\inder\OneDrive\Desktop\warzone\Warzone.mp4` (existe en la ruta indicada) |
| Tamaño | 772 208 537 bytes (772,2 MB) |
| Duración | 3 412,0 s (56,9 min) |
| Resolución y FPS | 1280 x 720, 30 fps |
| Códecs | H.264 (video), AAC (audio) |

El original solo se leyó por referencia. No se copió, movió ni modificó.

## 2. Rechazos (D-076)

Se revisó el esquema: no había dónde guardar conteos y estadísticas sin una fila por rechazo. Como la migración 0007 no está aplicada en ninguna base conservada, se añadió `rechazos_resumen_json` a esa migración en lugar de crear otra. Cada generación guarda el total, y por motivo: cantidad, mínimo, máximo, media y percentiles 50, 90 y 99. En `candidatos` solo quedan los propuestos y los 5 rechazos de mayor puntuación de cada motivo. Detalle en `docs/decisiones.md`, D-076.

## 3. Resultados reales

Una sola ejecución, con el flujo real (API y worker), y los perfiles `gaming` y `automatico` sobre el mismo análisis de audio y video, sin repetirlo. Los tiempos de trabajo tienen resolución de 0,5 s.

### Rendimiento

| Etapa | Tiempo |
|---|---|
| Análisis de audio | 9,1 s |
| Análisis de video | 104,5 s |
| Lectura de señales de la base | 0,10 a 0,15 s |
| Generación de características | 0,13 a 0,14 s |
| Normalización y curva | 0,03 s |
| Scoring y candidatos | 0,02 s |
| Cálculo completo de una generación | 0,28 a 0,35 s |
| Trabajo de generación completo, con escritura | 0,5 a 1,0 s por perfil (resolución de 0,5 s) |
| **Duración total del procesamiento** (importación, análisis y 2 generaciones) | **119,1 s** |

El análisis de una hora tarda unos dos minutos, de los cuales casi todo es el análisis de video. Generar candidatos para un perfil adicional cuesta menos de un segundo.

### Tamaño de las características

| Perfil | Sin comprimir | Con gzip | Razón |
|---|---|---|---|
| gaming | 1 756 283 B | 454 581 B | 25,9 % |
| automatico | 1 755 832 B | 454 256 B | 25,9 % |

La estimación anterior, lineal desde el fragmento de 5 minutos, era de 1,84 MB sin comprimir y 0,52 MB con gzip para una hora. Lo medido es algo menor. Ambas generaciones tienen integridad `ok`. Las miniaturas del análisis ocupan, además, unos 5,4 MB en total en la carpeta `work` de la medición.

### Candidatos

| Perfil | Propuestos | Nivel | Rechazos totales | Guardados como fila |
|---|---|---|---|---|
| gaming | 10 | 10 `baja` | 225 | 15 |
| automatico | 7 | 7 `baja` | 228 | 11 |

Rechazos por motivo:

| Motivo | gaming | automatico |
|---|---|---|
| `umbral_minimo` | 146 (máx. 39,7; p90 34,7; p99 38,9) | 94 (máx. 39,9; p90 33,6; p99 39,3) |
| `diversidad` | 74 (máx. 35,1) | 133 (máx. 43,7) |
| `limite_maximo` | 2 | 0 |
| `separacion` | 2 | 0 |
| `redundante` | 1 | 1 |

Puntuaciones de los propuestos de `gaming`: de 42,3 a 49,5. De `automatico`: de 40,0 a 48,6. Las propuestas de `gaming` cubren desde el segundo 67 hasta el 2 588. Dos de ellas usan solo audio y escena, el resto también movimiento.

### Memoria

No se midió, por decisión del usuario (sin `psutil`). Queda pendiente y no bloqueó nada. El proceso terminó sin errores en un equipo con unos 3 GB libres, lo que indica que el consumo no es un problema inmediato, pero no es una medición.

## 4. Qué se puede y qué no se puede afirmar

**Se puede afirmar:**
- ClipperAI procesa un video de 57 minutos de principio a fin en unos dos minutos, sin errores ni advertencias, y guarda las generaciones con integridad verificada.
- Con el algoritmo 1.1.0 aparecen candidatos que antes no aparecían (el informe de revisión mostraba cero candidatos en el fragmento de 5 minutos con 1.0.0).
- El almacenamiento es del orden de 0,45 MB por generación de una hora, y los rechazos ya no crecen con el tamaño del video.

**No se puede afirmar:**
- **Que los candidatos sean útiles.** No se revisó ningún clip, por indicación expresa. Todos son de nivel `baja`: ninguno supera el nivel `media` del perfil. Es una medición de rendimiento, no de calidad editorial.
- **Que el umbral 40 esté calibrado.** Es un solo video de un solo juego. Hay 146 rechazos por umbral con un máximo de 39,7 y un p99 de 38,9, y los propuestos empiezan en 40,0 a 42,3. La densidad de eventos justo debajo y justo encima de 40 indica que la selección es sensible a ese valor, pero no dice dónde debe estar.
- **Que las diferencias entre perfiles sean significativas.** `gaming` propone 10 y `automatico` 7 sobre el mismo video. Con un solo video no se puede saber si eso refleja el perfil o el azar.

## 5. Limitaciones y problemas

1. **Candidatos de nivel `baja`.** Los niveles `media` y `alta` de los perfiles son provisionales y nada en esta medición los respalda. No conviene mostrar el nivel al usuario como si fuera una garantía.
2. **La regla de diversidad rechaza muchos intervalos** (74 y 133). En `automatico` el máximo de esos rechazos es 43,7, que pasaría el umbral. Es decir, `automatico` descarta al menos un evento con puntuación suficiente por no cumplir la diversidad. No se cambió ninguna regla.
3. **Memoria sin medir.**
4. **Un solo video.** Ninguna conclusión de rendimiento se generaliza a otro contenido, otra resolución u otro equipo.
5. **Resolución de los tiempos de generación:** los trabajos cortos se miden con sondeo cada 0,5 s. Para las etapas internas se usó un segundo cálculo en proceso (0,3 s).
6. **Sin problemas técnicos encontrados:** no hubo errores, trabajos fallidos ni advertencias en el registro de error.

## 6. Pruebas ejecutadas

- Suite completa del backend: **556 pasaron, 2 se omitieron, 0 fallaron** (las mismas 2 omitidas que antes: rama POSIX y enlaces simbólicos sin privilegios). Se añadió una prueba del resumen y la muestra de rechazos.
- Instrumento `scripts/medir_video_completo.py` ejecutado sobre el video real, de principio a fin.
- No ejecutado: pruebas del frontend (no existen para este cambio), macOS, medición de memoria.

## 7. Próximo paso concreto

Construir el **flujo de revisión** sobre la generación existente, en este orden:

1. Endpoint y pantalla para ver los candidatos propuestos de una generación, reproducir cada intervalo del original por rango y marcarlo `aceptado` o `descartado` (la columna `estado_revision` ya existe). Es lo que permite comprobar de verdad si los candidatos son útiles.
2. Exportación MP4 de los aceptados con FFmpeg, escribiendo en `data/` y sin tocar el original.
3. Textos de publicación (título y descripción) sobre los aceptados.

Con las primeras revisiones aceptadas o descartadas habrá por fin etiquetas propias para calibrar el umbral, en lugar de ajustarlo a ojo. Antes de habilitar el borrado desde esa pantalla, revisar la confirmación en el backend (D-075).

Decisión pendiente del usuario: si los datos de `data/mediciones/warzone_completo` se conservan (8 MB) o se borran.
