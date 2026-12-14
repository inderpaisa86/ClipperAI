# Informe: estabilización de la interfaz, confianza de Whisper, uso de la transcripción y videos largos

**Fecha:** 2026-12-14. Sin commits. Sin instalar nada. Los datos de Warzone se leyeron en solo lectura.

## 1. Confianza de Whisper (títulos)

### Qué devuelve faster-whisper (medido)
Se transcribieron 7 ventanas reales de Warzone (candidatos 27, 29, 31, 35, 37, 42, 43) con `base` y con `small`. Cada segmento trae:

| Indicador | Nivel | Observación |
|---|---|---|
| `avg_logprob` | Ventana de decodificación (~30 s). Todos los segmentos de una ventana comparten el valor. | Mide qué tan segura está la decodificación. |
| `no_speech_prob` | Ventana. | Probabilidad de que no haya voz. |
| `compression_ratio` | Ventana. | Detecta repeticiones ("no, no, no…"). |
| `word.probability` | Palabra (se pide ya con `word_timestamps=True`). | Varía mucho dentro de una frase. |
| `info.language_probability` | Ventana de detección de idioma. | Baja si el idioma detectado no es fiable. |

### Datos por ventana (`base` / `small`)
| Cand. | `base`: avg_logprob / prob. idioma | Lectura humana del texto `base` | `small`: avg_logprob / prob. idioma |
|---|---|---|---|
| 27 | -1,81 / 0,91 | ilegible ("Lo Tuto es tan levallos") | -0,61 / 0,85 |
| 29 | -1,05 / 0,19 | ilegible ("No le pote de ir, manido") | -0,49 / 0,92 |
| 31 | -1,22 / 0,27 | ilegible ("y se metí a este salvo") | -0,82 / 0,36 (detecta finés) |
| 35 | -0,82 / 0,93 | legible ("Buena zona…") | -0,43 / 0,81 |
| 37 | -0,76 / 0,89 | parcialmente legible | -0,70 / 0,97 |
| 42 | -1,10 / 0,40 (portugués) | idioma erróneo | -0,91 / 0,36 (inglés) |
| 43 | -1,17 / 0,22 | dudoso | -0,91 / 0,82 |

La lectura de "legible" es mía sobre 7 ventanas. No es una evaluación humana.

### Conclusiones
- Hay señal útil: con `base`, las ventanas ilegibles tienen `avg_logprob` menor que -1,0 o probabilidad de idioma menor que 0,4. Las legibles tienen `avg_logprob` mayor que -0,9 y probabilidad de idioma mayor que 0,8.
- **No se fija un umbral.** Son 7 ventanas de un solo video. Hace falta guardar estos valores en más videos y compararlos con el criterio del usuario.
- `small` mejora la lectura en estas ventanas (menor `avg_logprob` en valor absoluto), pero produjo un idioma erróneo en 2 de 7 (31 y 42). No se midió su costo en tiempo con una comparación controlada.
- **Hoy no se guarda nada de esto.** La base solo guarda texto y tiempos por segmento, y `probabilidad_idioma` una vez por video. El generador de títulos no puede evaluar confiabilidad con lo que hay.

### Cambio mínimo necesario (requiere su autorización: toca la base de datos)
1. Migración: columnas `avg_logprob` y `no_speech_prob` en `segmentos_transcripcion` y `probabilidad` (palabra) en `palabras_transcripcion`. Valores nulos para las transcripciones ya guardadas. Con respaldo previo.
2. `adaptador.py` y `tarea.py`: devolver y guardar esos valores.
3. Generador: título desde la frase solo si el segmento de origen cumple un umbral. Si no, título neutro. El umbral se fija después de ver los datos guardados de al menos 2 o 3 videos.

Alternativa sin migración: guardar un resumen por ventana en `resumen_json` de la transcripción. Funciona, pero deja el dato fuera de las tablas de segmentos y es más difícil de consultar. No la recomiendo.

## 2. Por qué `densidad_habla` y `palabras_clave` no participan

- `perfiles/modelo.py` define `CARACTERISTICAS_SIN_TRANSCRIPCION = ("densidad_habla", "palabras_clave")` y `scoring/caracteristicas.py` las devuelve como `inactivas`. No existe código que las calcule. Se dejaron para el "hito C" (transcripción), y cuando llegó la transcripción (D-084) no se conectaron al scoring.
- Los pesos se renormalizan sin ellas (`puntuacion.pesos_efectivos`). En `automatico` eso significa que el 45 % del peso configurado (0,30 + 0,15) no actúa.
- **Orden del flujo:** el panel transcribe después de generar candidatos. Para que la transcripción influya en el scoring, tendría que existir antes de generar candidatos.

### Cómo podría aprovecharse la transcripción (propuesta, sin implementar)
Siguiendo el diseño ya escrito (`docs/planificacion/diseno_scoring_perfiles.md`), por segundo de video:
- `densidad_habla`: palabras por segundo en la ventana, normalizada contra el propio video. Sirve para separar silencio de conversación.
- `palabras_clave`: coincidencias con la lista del perfil, y para contenido general también preguntas (frases con "?") y exclamaciones.
- Pesos: los que ya tiene `automatico`. Cambiar el perfil solo con evidencia.
- Con `gaming` y `gaming_exp1` no se tocaría nada.

Cambio mínimo: calcular las dos características desde `palabras_transcripcion` (ya guardadas con tiempos) cuando haya una transcripción completa, y dejarlas inactivas si no la hay. Riesgo: cambia la puntuación y la huella de las generaciones de `automatico`. Se debe probar primero con el video general (ver sección 4).

## 3. Videos de varias horas

### Medición real (modelo `base`, Warzone, solo transcripción, sin otras tareas)
| Audio transcrito | Arreglo de audio | Pico de memoria del proceso | Tiempo |
|---|---|---|---|
| 10 min | 37 MB | 416 MB | 11 s |
| 30 min | 110 MB | 686 MB | 119 s |

- La estimación anterior (230 MB por hora de audio) cubre solo el arreglo. El pico real crece unos **13,5 MB por minuto, unos 810 MB por hora**, porque faster-whisper calcula además las características del audio completo.
- Extrapolación lineal desde dos puntos (no medida): 1 h unos 1,1 GB, 3 h unos 2,5 GB, 6 h unos 4,9 GB. En un equipo de 16 GB, 3 horas caben. 6 horas o más empiezan a ser un riesgo si hay otros procesos.
- El tiempo no escaló de forma lineal entre las dos mediciones (depende de cuánta voz hay). No se puede estimar el tiempo de un video largo con estos dos puntos.

### Cambio mínimo propuesto (no implementado: toca el módulo compartido de trabajos y la base)
Transcribir por bloques de unos 10 minutos con solape de 5 s:
1. `audio.leer_audio` ya acepta inicio y duración, así que no hace falta código nuevo de lectura.
2. Cargar el modelo una vez. Fijar el idioma con el primer bloque para que no cambie entre bloques.
3. Al terminar cada bloque, guardar sus segmentos y palabras con la tabla `segmentos_trabajo` (ya existe, con `confirmar_segmento`). Si el trabajo se interrumpe, el reintento salta los bloques confirmados.
4. Sumar el desplazamiento del bloque a los tiempos antes de guardarlos. En el solape se conservan los segmentos cuyo punto medio cae en el bloque propio. Así los subtítulos mantienen tiempos absolutos.
5. Construir el SRT al final con las palabras ya guardadas.

Resultado esperado: memoria máxima casi constante (unos 400 MB) y recuperación por bloque.

Riesgos:
- Una palabra en el corte puede perderse o duplicarse. El solape lo reduce, y hace falta una prueba con corte dentro de una frase.
- Se pierde el contexto del texto previo entre bloques (en parte es una ventaja: reduce los bucles de repetición).
- El estado de la transcripción y el reintento deben aceptar una transcripción "procesando" a medias. Hay que revisar `jobs` (`test_jobs_intentos`) antes.
- Cambia el comportamiento de un módulo que hoy funciona; necesita pruebas con cortes sintéticos y una prueba real con Warzone (57 min) para comparar con la transcripción actual.

## 4. Procedimiento de prueba con contenido general
Ya está en `docs/planificacion/procedimiento_prueba_contenido_general.md` (30 a 60 minutos, perfil `automatico`). No se ejecutó: falta el video.

## 5. Revisión del panel (código)

| Punto pedido | Resultado |
|---|---|
| Video y duración | Implementado. Se lee con `obtenerVideo`. |
| Perfil | Implementado. |
| Estados de análisis, candidatos, transcripción | Implementado. Se marca la etapa en curso y la que falló. |
| Porcentaje de transcripción | Implementado. Se muestra cuando la transcripción está "procesando". |
| Bloqueo de botones | Implementado, también cuando el trabajo sigue en el servidor. |
| Salir y volver | El panel retoma el seguimiento del análisis y de la transcripción. **Limitación:** si se sale con "Procesar video completo" a la mitad, la cadena no continúa. Por ejemplo, termina el análisis pero no se generan candidatos. Hay que pulsar "Generar candidatos". |
| Errores de conexión | Durante una ejecución, se toleran 3 consultas fallidas seguidas. Al retomar el seguimiento, ahora se muestra el aviso "No se puede consultar el servidor" (cambio nuevo). |
| Candidatos al terminar | `alCrearGeneracion` vuelve a montar la revisión. |
| Duplicados | Bloqueado en la interfaz. El backend no impide crear dos generaciones iguales (D-091). |

Cambio nuevo en esta iteración: el aviso de falta de conexión al retomar el seguimiento.

## 6. Pruebas
- Backend: `pytest` completo en la iteración anterior (682 aprobadas, 2 omitidas). Esta iteración no cambió código de backend.
- Frontend: `tsc --noEmit` y ESLint de `src/components/procesamiento` sin errores (código de salida 0).
- `next build`: no se ejecutó (memoria libre de unos 4 GB de 16, con la política de no forzar el equipo).
- Comprobación visual: no se realizó.

## 7. Qué debe comprobar el usuario en el navegador
1. Abrir la revisión de un video. Debe verse el nombre, la duración y el perfil.
2. Pulsar "Procesar video completo". Los pasos deben cambiar a "En curso" de uno en uno, y la transcripción debe mostrar un porcentaje.
3. Mientras corre, salir a la lista de videos y volver. Los botones deben seguir bloqueados hasta que termine.
4. Detener el backend unos segundos durante un análisis. Debe aparecer el aviso de conexión y desaparecer al volver.
5. Al terminar, los candidatos nuevos deben aparecer sin recargar la página.
