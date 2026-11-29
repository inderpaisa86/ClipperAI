# ClipperAI: informe de implementación de las decisiones de scoring, trazabilidad y medición

**Fecha:** 2026-11-28
**Base:** informe `revision_scoring_postimplementacion.md` y las decisiones aprobadas D-R1, D-R2, D-R3, D-R4, D-R5, D-R6, D-R7 y D-R8.
**Estado:** Los puntos 1 a 4 están implementados y probados. El punto 5 (medición con `Warzone.mp4`) **no se ejecutó**: no se proporcionó la ruta del video. Se entrega el instrumento y está probado con un video sintético.
**Commits:** no se hizo ninguno. Los cambios están sin confirmar en el árbol de trabajo.

Las decisiones quedaron registradas en `docs/decisiones.md`: D-072 (evento), D-073 (huella lógica), D-074 (gzip), D-075 (limpieza).

---

## 1. Qué cambió

### 1.1 Puntuación del evento (D-072)

El umbral de 40 se aplica ahora a la media de los 5 segundos más altos de la curva bruta dentro del núcleo del evento. El contexto y la duración del clip ya no entran en la puntuación.

| Aspecto | Regla |
|---|---|
| Selección de los 5 segundos | Los 5 valores más altos de la curva bruta `S(s)` dentro del núcleo. Empate: gana el segundo más temprano. Se guardan en orden cronológico. |
| Núcleo | Segundos contiguos al pico con curva suavizada mayor o igual que la mitad del pico (la regla que ya existía), acotados por los valles hacia los picos vecinos. |
| Núcleo de menos de 5 s | Se usan todos sus segundos y se divide siempre entre 5. Los que faltan cuentan 0. El candidato lleva la advertencia `nucleo_corto`. |
| Sin mezcla entre eventos | El segundo de menor valor entre dos picos reparte los segundos: pertenece al pico de la izquierda y el de la derecha empieza en el siguiente. Dos núcleos nunca comparten un segundo. |
| Intervalo exportable | Núcleo + contexto del perfil, ajustado a la duración del perfil. No interviene en la puntuación. |
| Picos | Ya no se filtran por el umbral sobre la curva suavizada (esa es una media de 5 s y la puntuación del evento es otra cantidad). Solo se descarta una curva nula. |

No cambiaron pesos, detectores, normalización, el valor 40, los niveles, la regla de diversidad ni las puertas. `ALGORITMO_VERSION` pasó de `1.0.0` a `1.1.0`. Las puntuaciones de ambas versiones no son comparables.

Archivos: `scoring/puntuacion.py`, `scoring/puertas.py`, `candidates/generador.py`, `candidates/service.py`.

### 1.2 Huella lógica (D-073)

Se añadió `huella_logica` (y `agregacion_json`) a `generaciones`, y `nucleo_inicio_ms`, `nucleo_fin_ms` y `segundos_evento_json` a `candidatos`, **en la migración 0007**. La condición del encargo se verificó antes: `data/clipperai.db` y las seis copias de `data/backups/` están en la versión 4 o inferior y ninguna tiene las tablas `generaciones` ni `candidatos`. La verificación fue de solo lectura y cubre este equipo. No puedo afirmar nada sobre otro equipo donde alguien haya aplicado el commit `a4f84c8`.

La huella excluye ids, fechas y rutas, y redondea los flotantes a 6 decimales. `archivo_sha256` sigue siendo la integridad binaria. Archivo: `candidates/huella_logica.py`.

### 1.3 Almacenamiento (D-074)

El archivo de características se guarda como `<generacion_id>.json.gz` (gzip nivel 6, sin fecha ni nombre en la cabecera). No se eliminó ninguna señal ni se redujo la resolución. Una prueba descomprime el archivo y comprueba que es idéntico, byte a byte, al documento original, y que comprimirlo de nuevo da el mismo archivo.

### 1.4 Eliminación (D-075)

- **Brecha corregida.** La limpieza de arranque ya cubre `work/<id>/scoring`. Antes, `barrer_videos_eliminados` solo miraba `fotogramas` y la carpeta de scoring de un borrado fallido quedaba en disco sin límite.
- **Borrado archivo por archivo.** Un fallo en un archivo no impide borrar los demás. Se reemplazó `shutil.rmtree` por un borrado que solo toca `*.json.gz` y `*.tmp`, no sigue enlaces ni junctions y quita los directorios vacíos.
- **Huérfanos tras una caída.** Un archivo sin fila y con más de una hora sin modificarse se borra al arrancar. Los recientes se conservan por si hay una escritura en curso.
- **Coherencia.** La base es la fuente de verdad. Una fila de generación no queda sin archivo por el borrado normal.
- **`window.confirm`.** Solo cubre un clic accidental, y su texto no decía que se pierden análisis, generaciones y candidatos. Se corrigió el texto. No se añadió confirmación en el backend (razones en D-075): hoy exige token, `Origin`, `Host` y devuelve 409 con trabajos activos, y el original nunca se toca. La decisión debe revisarse al habilitar el flujo de revisión de candidatos, porque las generaciones y las revisiones no se pueden recrear.
- El video original no se toca. Hay una prueba.

---

## 2. Pruebas

Se ejecutó la suite completa del backend: **555 pasaron, 2 se omitieron, 0 fallaron** (pytest con el entorno del proyecto, 144 s).

Omitidas (ya lo estaban antes de este cambio): una rama POSIX de `test_jobs_plataforma.py` y una prueba de enlaces simbólicos de `test_videos_importacion.py` que necesita privilegios.

Pruebas nuevas o modificadas:

| Archivo | Cubre |
|---|---|
| `tests/test_scoring_evento.py` (nuevo, 15) | Elección de los 5 segundos, empates, núcleo corto con divisor 5, desglose que suma la puntuación, núcleos disjuntos con una meseta entre picos, contexto y duración del perfil sin efecto sobre la puntuación, evento corto que supera 40 aunque la media del intervalo sea menor, picos sin filtro previo. |
| `tests/test_candidates_huella_y_almacenamiento.py` (nuevo, 21) | Misma huella lógica con distinto archivo, huella distinta por perfil y por configuración, independencia de ids y de video, redondeo a 6 decimales, columna obligatoria, recuperación exacta del gzip, corrupción detectada, núcleo y segundos guardados, borrado con fallo y limpieza de arranque, fallo parcial, periodo de gracia, video inexistente, enlaces/junction, original intacto. |
| `tests/test_candidates_generador.py`, `tests/test_candidates_persistencia.py` | Se adaptaron a la nueva firma del evaluador, a la versión `1.1.0` y al archivo `.json.gz`. |

Comprobado además: `npm run typecheck` del frontend pasa. No se ejecutó la interfaz en un navegador, así que el nuevo texto del diálogo no se vio en pantalla.

**No ejecutado:** pruebas sobre un video real, la suite del frontend (no hay pruebas del componente), macOS.

---

## 3. Medición con el video completo (punto 5)

**No hay resultados de `Warzone.mp4`.** La autorización era para cuando se proporcionara la ruta, y no se proporcionó. No se buscó el archivo en el disco.

Se entrega `scripts/medir_video_completo.py`. Se ejecuta con:

```powershell
backend\.venv\Scripts\python.exe scripts\medir_video_completo.py --video RUTA\Warzone.mp4
```

Usa la API y el worker reales, con una base de datos propia en `data/mediciones/<fecha>/datos`. No toca `data/clipperai.db`, no usa `%TEMP%` y solo lee el video. Escribe `resultados.json` y `resultados.md`. Mide:

| Magnitud | Cómo |
|---|---|
| Análisis de audio y de video | Tiempo de cada trabajo, con sondeo cada 0,5 s |
| Generación de características, scoring y candidatos | Tiempo del trabajo completo, y las etapas por separado (lectura de señales, características, normalización y curva, scoring y candidatos) |
| Tamaño sin comprimir y comprimido | Bytes del archivo almacenado y del mismo contenido descomprimido |
| Candidatos por perfil | Propuestos por nivel, rechazados por motivo, puntuaciones |
| Memoria | **No se mide.** No existe una forma fiable y portable sin `psutil`, que no está instalado, y no tengo autorización para instalarlo. |

**Prueba del instrumento (no es una medición del video real).** Se probó con un video sintético de 60 s generado con FFmpeg dentro de `data/mediciones/` (borrado al terminar). Funcionó de principio a fin: análisis de audio y video completados, dos generaciones con integridad `ok`. Con ese video, el archivo pasó de 29 358 a 7 964 bytes (27,1 %). Dos ejecuciones en bases distintas dieron la misma huella lógica en el perfil `automatico` y archivos distintos, como se espera. Estas cifras no sirven para estimar tiempos ni tamaños de una hora.

Para trabajar con la medición cuando se indique la ruta, el video debe estar disponible en el equipo y el análisis completo puede tardar. El script no tiene un límite corto: usa 4 horas por trabajo, ajustable con `--limite-trabajo-s`.

---

## 4. Limitaciones

1. **El umbral 40 sigue sin calibrar.** Cambió la cantidad a la que se aplica. No se midió cómo se comporta con un video real. No hay datos para afirmar que ahora salen más o mejores clips.
2. **Más rechazos guardados.** Al quitar el filtro previo de picos, cada generación guarda un rechazo `umbral_minimo` por cada pico débil. En un video de una hora pueden ser cientos de filas. Es un efecto esperado, pero no está medido y puede ser ruido en la interfaz de revisión.
3. **Las puertas siguen midiéndose sobre el intervalo de salida.** La regla de diversidad y el nivel de audio se evalúan sobre el intervalo con contexto, como antes. Un segundo de escena en el contexto puede satisfacer la diversidad aunque el núcleo no lo tenga. No se cambió porque no estaba en las decisiones.
4. **Núcleo corto.** Con el divisor fijo en 5, un evento de 2 s pierde 60 % de su puntuación frente a uno de 5 s con la misma intensidad. Es deliberado para no comparar ventanas distintas con el mismo umbral, y deja fuera eventos muy breves. Quedan registrados como rechazados.
5. **El intervalo de salida y el núcleo pueden solaparse con un evento vecino.** Solo se acotó el núcleo de la puntuación. La redundancia entre candidatos aceptados se resuelve como antes.
6. **Ventana de huérfanos.** Si un borrado de archivos falla, el archivo permanece hasta el siguiente arranque del backend. No hay un reintento periódico.
7. **Migración 0007.** La verificación de que no está aplicada cubre este equipo. Si existe otra base con la 0007 aplicada, el cambio no debe usarse sobre ella (D-073).
8. **gzip y zlib.** Otra versión de zlib puede producir bytes comprimidos distintos para el mismo contenido. La equivalencia se comprueba con la huella lógica.
9. **Sin confirmación de borrado en el backend.** Un cliente local con el token puede borrar un video sin pasar por la interfaz.
10. **La huella lógica no incluye las características crudas y normalizadas por segundo.** Están determinadas por las entradas y la versión del algoritmo. Si el código cambia sin subir `ALGORITMO_VERSION`, la huella lo detecta por las curvas y los candidatos, no por esas características.

---

## 5. Pendientes y decisiones para el usuario

1. **Ruta de `Warzone.mp4`** para ejecutar la medición.
2. **Autorizar `psutil`** si se quiere medir la memoria de forma fiable.
3. **Calibrar el umbral** con material etiquetado, ya con la agregación definitiva. No se debe ajustar para que el fragmento dé clips.
4. **Decidir qué hacer con los rechazos por umbral** si resultan demasiados: guardar solo los que superan una fracción del umbral, o agruparlos. Requiere decisión porque cambia lo que se conserva.
5. **Revisar la confirmación de borrado** (token efímero o eliminación lógica) antes de habilitar el flujo de revisión.
6. **Hacer el commit.** Los commits los hace el usuario. Archivos a incluir: los listados con `git status`, más `scripts/medir_video_completo.py` y los dos informes de `docs/planificacion/`.
