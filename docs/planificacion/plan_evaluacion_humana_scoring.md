# Plan de evaluación humana y propuesta de mejora del scoring

Fecha: 2026-12-12. Fase de preparación y diseño. No se modificó código de producción, scoring, detectores, perfiles, umbrales, pesos, Whisper, base de datos ni video original. No se hicieron commits ni migraciones y no se instalaron dependencias.

## Estado actual (2026-12-12)

- **Preparación técnica: cerrada.** No se reconstruye la muestra ni se rehacen los paquetes.
- **Formulario HTML (2026-12-14, autorizado por el responsable):** cada paquete incluye `formulario_evaluacion_E1.html` o `formulario_evaluacion_E2.html`, alternativa a la plantilla CSV para quien no pueda abrir CSV. Mismas columnas, mismos valores permitidos y mismas categorías; descarga un CSV que `validar_evaluacion.py` acepta. Solo contiene los ids de su plantilla. Generado por `scripts/generar_formularios.py`. Se agregó una sección corta a las dos instrucciones; videos, plantillas y hashes de videos no cambiaron.
- **Paquetes: listos para entrega** (`paquetes/evaluador_1/` con 30 videos y `paquetes/evaluador_2/` con 12). Revisión final en la sección 5.10, con dos observaciones menores de redacción de las instrucciones pendientes de decisión.
- **Evaluación humana: respuestas recibidas el 2026-12-14** (E1 JuanJo, 30 fragmentos; E2 Diego, 12 fragmentos). Validación formal, concordancia y cruce con el scoring en `informe_evaluacion_humana_scoring_warzone.md`. Las secciones siguientes describen el diseño previo a las respuestas y no se reescribieron; donde difieran del informe, manda el informe.
- **Limitaciones residuales (duración como pista indirecta y reconocimiento del contenido por quien conozca la auditoría): documentadas y aceptadas** como limitaciones metodológicas (sección 9).
- **Análisis estadístico y evaluación del scoring: pendientes** de recibir y validar las respuestas.

**Corrección 2026-12-12 (cegamiento).** La primera versión de la plantilla incluía `candidato_id`, lo que permitía deducir qué fragmentos había propuesto el sistema. Se reemplazó por una plantilla neutral y se separó lo que recibe cada evaluador de lo interno. Cambios en las secciones 1, 3, 4, 5, 9 y 10. La muestra (30 fragmentos, videos, duraciones y solapamientos) no cambió.

Continúa `docs/planificacion/auditoria_calidad_seleccion_warzone.md`. Esa auditoría se hizo con un solo video, un solo evaluador, 8 fotogramas por ventana y sin audio. Sus clasificaciones son provisionales y no se usan aquí como verdad de referencia.

Convención de evidencia:

- **Comprobado**: leído de la base, del scoring, del código o calculado con un script reproducible.
- **Observado**: visto en fotogramas por el evaluador de la auditoría. No es etiqueta humana.
- **Hipótesis**: explicación posible que falta probar.
- **Pendiente**: trabajo por hacer.
- **No verificado**: afirmación sin evidencia suficiente todavía.

## 1. Resumen

1. Se preparó una muestra de **30 fragmentos** (rango de 20 a 35 s) con sus clips de video y audio, dos **paquetes ciegos** (evaluador 1 con 30 fragmentos, evaluador 2 con 12) cuyas plantillas solo usan los identificadores M01 a M30 y tienen las etiquetas vacías, y un archivo de metadatos interno que guarda el estado original de cada fragmento.
2. Se diseñó un protocolo de revisión humana con audio, que usa solo las cuatro etiquetas permitidas (Interesante, Ambiguo, No interesante, No evaluable).
3. Se propone un máximo de **tres mejoras iniciales**: un descriptor genérico de escenas de baja información, una puerta de calidad que haga variable el número de candidatos, y una revisión experimental de la regla de diversidad y de la dependencia del audio. Ninguna se implementa. Se evalúan con un protocolo de comparación que mantiene la ejecución original como referencia inmutable.
4. No se calcula precisión ni recall. No hay etiquetas humanas.

## 2. Estado de la evidencia

### Comprobado

- La generación de referencia (id 1, perfil `gaming` 0.1.0, algoritmo 1.1.0) produjo 25 candidatos guardados: 10 propuestos y 15 de los 225 rechazados. Solo se guardan los propuestos y los 5 rechazos de mayor puntuación de cada motivo (D-076).
- Los 10 propuestos son de nivel `baja` (42,3 a 49,5; el nivel `media` empieza en 50). El perfil `automatico` sobre el mismo análisis propuso 7 candidatos, también todos `baja` (`informe_medicion_warzone.md`).
- Los propuestos no tienen una separación natural entre "buenos" y "malos" por puntuación: tras el primero (49,5), los otros nueve están entre 44,8 y 42,3. Los rechazados siguen desde 42,3 hasta 32 sin saltos grandes.
- La familia `audio` está activa en los 25 candidatos. En el código, su puerta es `contraste_audio_minimo_db` = 6 dB (`perfiles/gaming.json`), y el candidato propuesto con menos contraste tiene 21,6. En la práctica, la regla de diversidad (`minimo_familias` = 2) se reduce a exigir que haya movimiento por encima de 1,5 o al menos un evento `cambio_escena` en la ventana (`scoring/puertas.py`).
- `cambio_escena` aparece en los 10 propuestos.
- El contraste de audio aporta entre 64 % y 84 % de la puntuación del núcleo en 9 de los 10 propuestos (en #4 aporta 40 %).
- Correlaciones por segundo entre características normalizadas: contraste de audio con salto de audio 0,47; salto de audio con audio tras silencio 0,44; contraste de audio con audio tras silencio 0,36; escena con movimiento 0,28; el resto cercano a 0.
- La transcripción tiene 226 segmentos y 1012 palabras. 18 segmentos de más de 10 s suman 902 s, con textos de 2 a 12 palabras.
- El scoring tarda menos de 1 s por generación y reutiliza los análisis de audio y video (`informe_medicion_warzone.md`). Los análisis tardan unos 2 minutos para una hora de video, casi todo video. La memoria nunca se midió.

### Observado (auditoría, provisional)

- De los 10 propuestos: 1 interesante provisional (#4), 5 ambiguos (#1, #2, #3, #6, #7) y 4 no interesantes (#5, #8, #9, #10).
- #11, #17 y #23 parecen contener acción visible. Se rechazaron por `diversidad`, `limite_maximo` y `umbral_minimo`. Son posibles falsos negativos que **requieren revisión audiovisual humana. No son positivos.**
- #19 y #24 (menús y video introductorio) tienen movimiento alto por pantallas que no son juego.
- Cámara de muerte y espectador aparecen en #1, #7, #16 y en tres picos no cubiertos.

### Hipótesis

Las de la sección 6.

### Pendiente

- Etiquetas humanas con audio de los 30 fragmentos.
- Medición de memoria y tiempo para cualquier versión experimental.
- Más videos y más tipos de contenido (otro juego, podcast, entrevista, stream).

### No verificado

- Que las correlaciones entre detectores de audio impliquen redundancia funcional completa. No se asume.
- Que el audio de los fragmentos aporte o no valor de publicación (nadie lo ha escuchado todavía).
- Que los 30 fragmentos sean representativos del video completo o de otros contenidos.
- Que el flujo de la API permita generar con un perfil experimental sobre una copia de los datos sin efectos laterales. Hay que confirmarlo antes de ejecutar el protocolo de la sección 8.

## 3. Diseño de la muestra

Archivos: `data/auditoria_calidad_warzone/evaluacion_humana/` (carpeta nueva dentro de la ya existente; no se creó `validaciones\warzone\`).

- `paquetes/evaluador_1/` y `paquetes/evaluador_2/`: **lo único que recibe cada evaluador** (instrucciones, plantilla neutral y videos). Ver sección 5.
- `muestra_metadatos.csv`: interno. Relación de `M##` con candidato, intervalo, estado, puntuación y señales. **No debe abrirla quien evalúa hasta terminar.**
- `interno/`: asignación del segundo evaluador, manifiesto de hashes, informe de verificación, `LEEME_INTERNO.md` y la plantilla obsoleta archivada.
- `fragmentos/M01.mp4` a `M30.mp4`: videos maestros (los paquetes contienen copias idénticas, verificadas por hash). Un clip por muestra con video y audio. Cortados del original con FFmpeg (H.264 `veryfast`, `crf` 23, AAC 128 kbps). Son copias de revisión, no exportaciones de ClipperAI.
- `scripts/generar_muestra.py` (generó la muestra y los metadatos), `scripts/preparar_paquetes_evaluacion.py` (paquetes y plantillas neutrales), `scripts/verificar_cegamiento.py` y `scripts/validar_evaluacion.py`. Son de solo lectura sobre la base y el scoring y no sobrescriben archivos existentes.

El scoring no se volvió a ejecutar. Los resultados históricos están íntegros: el SHA-256 de `work/1/scoring/1.json.gz` coincide con el guardado en la base (`72ada3ec…`) y el del SRT también (`5aec6e3b…`).

### 3.1 Criterios de selección

| Criterio | Muestras | Por qué |
|---|---|---|
| Los 10 propuestos | 10 | Medir la precisión de lo que el sistema entrega hoy. |
| Posibles falsos negativos #11, #17, #23 | 3 | Pedidos en la tarea. Se evalúan sin etiqueta previa. |
| Menús, carga y resultados (#13, #19) | 2 | Falsos positivos de baja información. |
| Cinemática (#24) | 1 | Movimiento alto sin juego. |
| Cámara de muerte o final de partida (#16 y picos 24:39, 45:47, 55:14) | 4 | Origen recurrente de ventanas largas de espera. |
| Sin acción (pico 41:05) | 1 | Pasillo y saqueo. Los pasillos de #8 y #10 ya están entre los propuestos. |
| Combate o actividad rechazados (#20 y picos 53:50 y 48:36) | 3 | Posibles falsos negativos adicionales. |
| Control: rechazados que la auditoría no revisó (#21, #22, #25) | 3 | Evitan que la muestra solo contenga lo que ya miró la auditoría. |
| Control aleatorio (3 ventanas, semilla 20261212) en zonas de puntuación suavizada máxima menor de 30 | 3 | Buscan falsos negativos fuera de los picos. |

Total: 30. Exclusiones deliberadas:

- #18 (rechazado) duplica la ventana de #7.
- #12, #14 y #15: rechazados por `diversidad` que la auditoría no revisó. Se dejan fuera para no inflar la muestra; si hace falta ampliar, son los primeros.

Solapamientos documentados (no eliminados porque el solapamiento es parte de la pregunta):

- M04 (#23, 33:31–33:55) con M16 (#2, 33:09–33:39): 8 s. Sirve para ver si un mismo enfrentamiento queda dividido entre dos ventanas.
- M07 (#3, 1:07–1:31) con M24 (#19, 1:28–1:55): 3 s.

Las ventanas de picos son el pico de la curva suavizada ± 12 s. Las demás son la ventana de salida del candidato.

### 3.2 Orden ciego

Los 30 fragmentos se barajaron con semilla 20261213, y `muestra_id` sigue ese orden, de modo que el número `M##` no revela el tipo de fragmento. Las plantillas que reciben los evaluadores usan `fragmento_id` (el mismo `M##`) y no incluyen tipo, estado, puntuación ni candidato (sección 4.1). La persona que evalúa no debe consultar el mapa de esta sección ni la auditoría antes de terminar.

### 3.3 Mapa de la muestra (no abrir antes de evaluar)

| Muestra | Intervalo | Cand. | Tipo | Estado original | Puntuación |
|---|---|---|---|---|---|
| M01 | 24:27–24:51 | | pico no cubierto, muerte | no candidato | 34,51 |
| M02 | 31:56–32:18 | 20 | combate rechazado | rechazado (separación) | 40,53 |
| M03 | 18:31–18:56 | | control aleatorio | no candidato | 12,33 |
| M04 | 33:31–33:55 | 23 | posible falso negativo | rechazado (umbral) | 38,62 |
| M05 | 6:27–6:49 | 8 | propuesto | propuesto, baja | 42,52 |
| M06 | 42:39–43:08 | 5 | propuesto | propuesto, baja | 44,40 |
| M07 | 1:07–1:31 | 3 | propuesto | propuesto, baja | 44,77 |
| M08 | 13:14–13:34 | 13 | menú o carga | rechazado (diversidad) | 32,83 |
| M09 | 26:54–27:18 | 9 | propuesto | propuesto, baja | 42,45 |
| M10 | 39:11–39:46 | 6 | propuesto | propuesto, baja | 43,97 |
| M11 | 48:24–48:48 | | pico no cubierto, combate | no candidato | 34,86 |
| M12 | 51:50–52:13 | 22 | control no revisado | rechazado (umbral) | 39,05 |
| M13 | 53:38–54:02 | | pico no cubierto, combate | no candidato | 36,68 |
| M14 | 55:02–55:26 | | pico no cubierto, muerte | no candidato | 33,04 |
| M15 | 12:19–12:41 | 25 | control no revisado | rechazado (umbral) | 37,76 |
| M16 | 33:09–33:39 | 2 | propuesto | propuesto, baja | 44,77 |
| M17 | 45:35–45:59 | | pico no cubierto, muerte | no candidato | 37,17 |
| M18 | 50:16–50:35 | 11 | posible falso negativo | rechazado (diversidad) | 35,12 |
| M19 | 8:52–9:26 | 7 | propuesto | propuesto, baja | 43,15 |
| M20 | 20:50–21:15 | | control aleatorio | no candidato | 27,10 |
| M21 | 10:06–10:33 | 1 | propuesto | propuesto, baja | 49,48 |
| M22 | 34:39–34:59 | 4 | propuesto | propuesto, baja | 44,67 |
| M23 | 40:53–41:17 | | pico no cubierto, sin acción | no candidato | 34,27 |
| M24 | 1:28–1:55 | 19 | menú o resultados | rechazado (separación) | 41,58 |
| M25 | 2:25–2:47 | 21 | control no revisado | rechazado (umbral) | 39,74 |
| M26 | 27:43–28:07 | 24 | cinemática | rechazado (umbral) | 38,18 |
| M27 | 25:32–25:57 | 16 | cámara de muerte | rechazado (límite) | 41,95 |
| M28 | 19:30–19:55 | | control aleatorio | no candidato | 24,24 |
| M29 | 56:04–56:30 | 17 | posible falso negativo | rechazado (límite) | 40,42 |
| M30 | 31:06–31:33 | 10 | propuesto | propuesto, baja | 42,31 |

Para los no candidatos, la "puntuación" es el máximo de la curva suavizada en la ventana, no la de un candidato. No son comparables con las demás.

`muestra_metadatos.csv` añade, por muestra: motivo de rechazo, nivel, núcleo, familias activas, aporte porcentual por característica, contraste de audio y movimiento máximos, eventos de escena, palabras transcritas, segmentos largos de transcripción, solapamientos y la clasificación provisional de la auditoría (marcada como provisional).

### 3.4 Qué puede y qué no puede decir esta muestra

- Sirve para diagnosticar tipos de error y ensayar el protocolo de revisión.
- **No sirve** para estimar precisión o recall globales: se compuso con criterio y proviene de una sola ejecución. Solo la parte de los 10 propuestos permite hablar de "precisión de lo propuesto en este video", y aun así con una muestra de 10 y un solo video.

## 4. Plantilla de evaluación (versión corregida)

### 4.1 Qué se corrigió y por qué

**Problema (Comprobado).** La plantilla de la primera versión incluía `candidato_id`, y los identificadores 1 a 10 eran exactamente los propuestos. Con eso se podía deducir qué fragmentos había elegido el sistema, lo que rompía la evaluación ciega. También incluía `inicio` y `fin` (tiempos en el video original), que permiten cruzar un fragmento con los informes de la auditoría y con el original, y `fragmento_archivo`.

**Corrección.** La plantilla que recibe el evaluador usa solo `fragmento_id` (M01 a M30) y no contiene ningún dato que provenga del algoritmo. La relación entre `M##` y el candidato, el intervalo, la puntuación y el estado original queda solo en `muestra_metadatos.csv` (interno). La plantilla anterior se archivó en `interno/archivo_obsoleto/` con el aviso `NO_ENTREGAR`; su contenido no cambió (SHA-256 `91c0dfae…`) y estaba sin etiquetas.

| Campo | Cambio | Justificación |
|---|---|---|
| `muestra_id` | Renombrado a `fragmento_id` | Nombre neutral. El valor sigue siendo `M01` a `M30` y coincide con el nombre del video. |
| `candidato_id` | Retirado de la plantilla | Revelaba qué fragmentos eran propuestos. |
| `inicio`, `fin` | Retirados de la plantilla (siguen en los metadatos) | Permiten cruzar con la auditoría o con el original, y el original no se necesita para evaluar. |
| `fragmento_archivo` | Retirado | Es redundante: el video se llama `<fragmento_id>.mp4`. |
| `hay_intercambio_disparos` | **Añadido** | Pedido explícito. Distingue un intercambio de disparos de un combate más amplio. |
| `tipo_situacion` | **Añadido** | Pedido explícito. Lista cerrada de 7 valores (ver tabla). Sirve para analizar por tipo de error sin pedir una etiqueta más a quien evalúa. |
| Resto de campos | Sin cambios de nombre, valores ni significado | No se alteran las categorías de la metodología original. |

Equivalencias con lo pedido en esta fase: "combate real" = `hay_combate`; "eliminación" = `hay_eliminacion`; "acción interesante" = `hay_momento_interesante`; "calidad del momento para publicación" = `etiqueta_humana` (las cuatro etiquetas ya definidas; no se duplica con otra escala); "nivel de confianza" = `confianza_evaluador`.

### 4.2 Campos

Archivos: `paquetes/evaluador_1/plantilla_evaluacion_E1.csv` (30 filas) y `paquetes/evaluador_2/plantilla_evaluacion_E2.csv` (12 filas). UTF-8 con BOM, separador coma. Solo `fragmento_id` está rellenado.

| Campo | Valores | Notas |
|---|---|---|
| `fragmento_id` | M01 a M30 | Neutral. Coincide con el video `fragmentos/<id>.mp4`. |
| `etiqueta_humana` | `Interesante`, `Ambiguo`, `No interesante`, `No evaluable` | Sin otros valores. |
| `confianza_evaluador` | `alta`, `media`, `baja` | Seguridad de la etiqueta. |
| `hay_combate` | `si`, `no`, `no_se` | Enfrentamiento real y activo entre partes. Ver un enemigo sin acción no cuenta. |
| `hay_intercambio_disparos` | `si`, `no`, `no_se` | Se ven u oyen disparos entre partes. |
| `hay_eliminacion` | `si`, `no`, `no_se` | Alguien es eliminado, incluido el propio jugador (se anota quién en `observaciones`). |
| `hay_reaccion` | `si`, `no`, `no_se` | Reacción audible o visible del jugador. |
| `hay_momento_interesante` | `si`, `no`, `no_se` | Algo destacable, aunque no sea un combate. |
| `tipo_situacion` | `combate_real`, `camara_de_muerte_o_resultados`, `menu_lobby_o_carga`, `cinematica`, `movimiento_sin_accion`, `mixto`, `otro` | Lo que predomina. `mixto` si no hay una dominante. |
| `es_menu_o_carga`, `es_cinematica` | `si`, `no`, `no_se` | Presencia de esas pantallas en una parte importante del fragmento. Pueden ser `si` aunque `tipo_situacion` sea `mixto`. |
| `hay_audio_relevante` | `si`, `no`, `no_se` | El audio aporta valor. |
| `observaciones` | texto libre | Obligatorio. Qué se ve y se oye, sin suponer. |
| `evaluador` | texto | Nombre o iniciales. Obligatorio. |
| `fecha_revision` | `aaaa-mm-dd` | Obligatorio. |

Definiciones de la etiqueta (sin cambios):

- **Interesante**: lo publicaría o compartiría tal cual, o con un recorte menor.
- **Ambiguo**: podría funcionar, pero depende del contexto, de lo que pasa antes o después, o de un recorte importante.
- **No interesante**: no lo publicaría. Incluye menús, esperas y escenas sin acción.
- **No evaluable**: el clip no se reproduce, no hay audio o video suficiente, o falta contexto que impide opinar. No es un sinónimo de "no me gusta".

No se rellenó ninguna etiqueta. Las revisiones guardadas en la base (aceptado o descartado por una regla de puntuación) no se usaron como etiquetas.

## 5. Protocolo de revisión

### 5.1 Entrega ciega

Cada evaluador recibe **solo su carpeta de paquete**:

| Evaluador | Carpeta | Contenido |
|---|---|---|
| 1 | `paquetes/evaluador_1/` | `INSTRUCCIONES_EVALUADOR_1.md`, `plantilla_evaluacion_E1.csv`, `fragmentos/` con 30 videos. |
| 2 | `paquetes/evaluador_2/` | `INSTRUCCIONES_EVALUADOR_2.md`, `plantilla_evaluacion_E2.csv`, `fragmentos/` con 12 videos. |

Los paquetes no contienen puntuaciones, posición en el ranking, estados de aceptación o rechazo, motivos de selección, candidatos, tiempos ni informes. Los nombres de los videos son neutrales (`M##.mp4`) y sus metadatos internos son idénticos entre sí (verificado, sección 5.6).

Reglas para quien coordine: no entregar nada fuera del paquete; no mostrar `muestra_metadatos.csv`, la auditoría ni este plan antes de que el evaluador entregue; no comparar ni compartir respuestas entre evaluadores hasta tener ambos archivos; **quien coordine y conozca el mapa de la muestra no debe ser evaluador.** Si coincide (por ejemplo, porque ya leyó la auditoría), sus etiquetas quedan marcadas como "evaluador no ciego" y no cuentan como independientes.

### 5.2 Primer evaluador

Procedimiento completo en `paquetes/evaluador_1/INSTRUCCIONES_EVALUADOR_1.md`. En resumen: ver cada fragmento completo y con audio, responder primero las preguntas de contenido, después `tipo_situacion` y la etiqueta, escribir una observación, y entregar el CSV con otro nombre (`evaluacion_E1_<iniciales>_<fecha>.csv`). No se consulta el video original ni material del proyecto. Tiempo estimado de 30 a 40 minutos (no medido).

### 5.3 Segundo evaluador

Procedimiento completo en `paquetes/evaluador_2/INSTRUCCIONES_EVALUADOR_2.md`.

- **Fragmentos:** 12 de los 30 (mínimo exigido: 10; los 2 adicionales cubren posibles "No evaluable"). Selección estratificada con semilla 20261214 y cupos por tipo de muestra: 4 propuestos, 2 posibles falsos negativos, 1 menú o carga, 1 cinemática, 1 muerte o final de partida, 1 pico no cubierto de combate, 1 control rechazado no revisado y 1 control aleatorio. Asignados: M04, M05, M06, M08, M10, M11, M16, M17, M25, M26, M28 y M29. El tipo de cada uno está solo en `interno/asignacion_segundo_evaluador.csv`.
- **Independencia:** otro paquete, otras instrucciones, otro archivo de respuestas, **orden de las filas distinto** al del primer evaluador, y sin contacto entre ambos durante la evaluación. No conoce la clasificación del algoritmo ni las respuestas del primero.
- Si el segundo evaluador dispone de tiempo, se puede ampliar a los 30 con el paquete 1; en ese caso se pide a otra persona distinta de E1, y se documenta la ampliación.

### 5.4 Plan de análisis del acuerdo (fijado antes de tener datos; no se calculó nada)

Solo se ejecutará cuando existan los dos archivos completados y validados.

1. **Datos.** Solo filas evaluadas por ambos. Los pares en que alguno marcó `No evaluable` se excluyen del kappa y se cuentan aparte.
2. **Acuerdo porcentual** (coincidencias / fragmentos comparados), por cada uno de estos campos: `etiqueta_humana`, `tipo_situacion`, y cada campo `si/no/no_se`.
3. **Kappa de Cohen**:
   - `etiqueta_humana` con 3 categorías (Interesante, Ambiguo, No interesante).
   - Dos colapsos de la etiqueta: *estricto* (Interesante frente al resto) y *amplio* (Interesante o Ambiguo frente a No interesante).
   - `tipo_situacion` y cada campo `si/no` (excluyendo `no_se`), **solo si la categoría varía en ambos evaluadores**. Si casi todas las respuestas son iguales (prevalencia extrema), el kappa puede ser indefinido o engañoso: en ese caso se informa solo el acuerdo porcentual y la tabla de coincidencias, y se dice por qué.
4. **Desacuerdos.** Lista de cada fragmento con respuestas distintas, con las observaciones de ambos. Matriz de confusión de la etiqueta. Tasa de desacuerdo por etiqueta y por `tipo_situacion`, para identificar qué categorías generan más ambigüedad (por ejemplo, si `Ambiguo` se usa de forma muy distinta).
5. **Incertidumbre.** Con 12 fragmentos, el kappa tiene un intervalo muy amplio. Se informa con ese intervalo y como descriptivo, nunca como estimación precisa.
6. **Interpretación (Hipótesis).** Una escala orientativa de kappa (por ejemplo, la de Landis y Koch) sirve para describir, no para aprobar. Un acuerdo bajo en la etiqueta indica revisar las definiciones antes de tomar las etiquetas como referencia, no descartar a un evaluador.
7. **Política de referencia.** Los fragmentos con coincidencia son referencia más sólida. Los desacuerdos se marcan `disputado` y se resuelven con discusión documentada o un tercer evaluador. No se promedia ni se elige una de las dos etiquetas sin registrar el motivo.

### 5.5 Qué ocurre con los resultados

Las etiquetas de los evaluadores se cruzan con `muestra_metadatos.csv` solo después de recibir ambos archivos y cerrar su validación. Hasta entonces no se calcula ninguna métrica del scoring (sección 8).

### 5.6 Verificaciones realizadas (2026-12-12)

Resultado completo en `interno/verificacion_cegamiento.txt` (script `scripts/verificar_cegamiento.py`, solo lectura):

- 30 identificadores únicos en E1 (M01 a M30) y 12 en E2, subconjunto de E1 y coherente con la asignación interna.
- Cada identificador tiene su video en el paquete, sin videos de más. SHA-256 de cada video del paquete igual al del maestro y al del manifiesto.
- Duración de cada video igual a la de los metadatos (±0,15 s), con pista de video y de audio.
- Contenido correcto: el fotograma de cada fragmento coincide con el del original en `inicio_s + 1` (SSIM mínimo 0,993). Un control negativo (M01 contra el instante de M02) da 0,49.
- Las plantillas no contienen números salvo los identificadores `M##` (ningún id de candidato, tiempo ni puntuación), ninguna celda rellenada, y las instrucciones no contienen términos que revelen estado o selección.
- Metadatos internos intactos (SHA-256 `072a9436…`). Video original, base y archivo de scoring con los hashes de partida.
- Etiquetas internas de los MP4 idénticas en los 30 videos.

El script `scripts/validar_evaluacion.py` revisa un CSV ya completado (columnas, valores permitidos, identificadores, campos obligatorios). Se probó con la plantilla en blanco (rechazada) y con un archivo sintético desechable en el scratch de la sesión (aceptado). No son etiquetas reales ni se guardó nada.

### 5.7 Reglas de la evaluación

**Comunes a ambos evaluadores**

- Mismos criterios: las mismas cuatro etiquetas, los mismos campos y las mismas definiciones (sección 4.2).
- Las etiquetas y las categorías **no se modifican durante la evaluación**. Si una definición resulta insuficiente, se anota en `observaciones` y se discute después, sin cambiar las reglas a mitad de camino.
- Imagen y sonido en cada fragmento. Cada evaluador completa su propia plantilla.
- Ninguno consulta la auditoría, los metadatos internos ni el video original, y ninguno recibe indicaciones sobre qué debería encontrar.

**Evaluador 1:** evalúa los 30 fragmentos.

**Evaluador 2:** evalúa exclusivamente sus 12 fragmentos asignados, trabaja independientemente del evaluador 1, no consulta sus respuestas y no recibe información sobre las decisiones del algoritmo.

**Coordinador:** quien conozca el mapa de fragmentos no evalúa (sección 5.1).

### 5.8 Recepción y validación de las respuestas

Pendiente hasta que lleguen los CSV. Orden fijo:

1. Guardar cada CSV recibido **tal como llegó** en `evaluacion_humana/respuestas/originales/` (carpeta que se crea al recibirlo, no antes) y registrar su SHA-256. No se abre para editarlo.
2. Ejecutar la validación sobre el original:
   `backend\.venv\Scripts\python.exe data\auditoria_calidad_warzone\scripts\validar_evaluacion.py <archivo.csv> E1` (o `E2`).
3. El script comprueba columnas, identificadores válidos y esperados, ausencia de campos obligatorios vacíos, valores permitidos y formato de fecha. No cambia el archivo.
4. Registrar cada error de formato en un informe aparte (`respuestas/validacion_<evaluador>.txt`) sin alterar ninguna respuesta. Un error se devuelve al evaluador para que lo corrija él mismo y envíe un archivo nuevo; el original recibido se conserva.
5. Hacer copias de trabajo en `evaluacion_humana/respuestas/trabajo/` y usar solo esas copias para el análisis.
6. No inventar etiquetas, no completar respuestas por inferencia y no corregir en silencio las decisiones de los evaluadores.

### 5.9 Análisis posterior (se prepara y ejecuta solo con los dos archivos validados)

1. Distribución de `etiqueta_humana` (por evaluador y, donde coincidan, combinada).
2. Número de fragmentos con combate confirmado (`hay_combate` = `si`), intercambios de disparos y eliminaciones.
3. Momentos interesantes para publicación (`Interesante` y `hay_momento_interesante`) y fragmentos `Ambiguo`.
4. Comparación con el scoring, cruzando por `M##` con `muestra_metadatos.csv`: puntuación y estado original frente a la etiqueta humana. Falsos positivos (propuestos con etiqueta `No interesante`) y posibles falsos negativos (no propuestos con etiqueta `Interesante`, con el aviso de la sección 3.4: la muestra no permite estimar recall global).
5. Acuerdo entre evaluadores según la sección 5.4: porcentaje de coincidencia, kappa de Cohen cuando sus condiciones sean aplicables, desacuerdos y categorías más ambiguas.

El segundo evaluador revisa 12 fragmentos: sus resultados son **orientativos y no una validación estadística definitiva**. Las cifras de precisión que se obtengan de los 10 propuestos describen este video y esta muestra, no el sistema en general.

### 5.10 Revisión final de entrega (2026-12-12)

Se repitió la verificación de `scripts/verificar_cegamiento.py` (resultado: 0 fallos) y se revisó el contenido de cada paquete.

| Comprobación | Resultado |
|---|---|
| Existen ambos paquetes | Sí |
| Evaluador 1 con 30 videos y plantilla con 30 filas | Sí (30 videos; plantilla M01 a M30) |
| Evaluador 2 con 12 videos y plantilla con 12 filas | Sí (12 videos; subconjunto de E1) |
| Cada plantilla corresponde exactamente a sus videos | Sí (lista de archivos igual a la de ids; hash y contenido verificados) |
| Archivos internos, metadatos, puntuaciones o mapas dentro de los paquetes | Ninguno. Cada paquete contiene solo instrucciones, plantilla y `fragmentos/` |
| Instrucciones piden trabajar de forma independiente | E2: sí, explícito. E1: parcial (prohíbe hablar de respuestas con otros evaluadores, sin decir "independiente") |
| El coordinador que conoce el mapa no evalúa | Documentado en la sección 5.1 y en `interno/LEEME_INTERNO.md`. No está en los paquetes, a propósito |

**Observaciones menores (no se corrigieron; los paquetes no se tocaron):**

1. Las instrucciones de ambos evaluadores dicen "los fragmentos son variados: puede haber acción, esperas, menús o pantallas sin juego". Se puede leer como una indicación de qué encontrar. Su efecto es pequeño porque la plantilla ya nombra esas categorías.
2. Las instrucciones del evaluador 1 no incluyen una regla explícita de independencia como las del evaluador 2 (no pedir ni mirar respuestas de otros).

Corregirlas es cambiar dos frases de texto en `INSTRUCCIONES_EVALUADOR_1.md` y `INSTRUCCIONES_EVALUADOR_2.md`; no afecta a videos, plantillas ni hashes. Se hará solo con autorización. Si no se autoriza, los paquetes se entregan como están y ambas observaciones quedan como limitaciones.

## 6. Hipótesis técnicas

Hechos del código en los que se apoyan (Comprobado): los picos de la curva suavizada se expanden (`expandir`) con 8 s antes y 5 s después del núcleo; se evalúan (`evaluar`), se rechazan por puertas (diversidad, nivel de audio, silencio) o por `umbral_minimo`; luego se ordenan por puntuación, se descartan por conflicto temporal (`separacion_minima_s` 30 s) y se cortan en `maximo_candidatos` (`candidates/generador.py`, `scoring/puertas.py`). Las señales visuales existentes son `brillo`, `movimiento` y `cambio_escena`. Ninguna es semántica (`docs/senales.md`).

### A. Escenas de baja información

- **H-A1.** Los menús, cargas y resultados tienen rasgos visuales genéricos medibles sin reconocer ningún juego: poca variación espacial (grandes zonas uniformes u oscuras), estructura estable durante varios segundos (un fondo estático con elementos que cambian poco) o cambios globales bruscos de tipo fundido. Una señal sobre la imagen (por ejemplo, entropía, densidad de bordes y estabilidad temporal) podría separarlos del juego. *Hipótesis.*
- **H-A2.** El audio de menús y cinemáticas (música continua, sin picos de transitorios) puede distinguirse del audio de acción por rasgos espectrales y de dinámica. El sistema solo mide nivel y saltos hoy. *Hipótesis.*
- **H-A3.** La cámara de muerte y el espectador se parecen visualmente al juego (el entorno 3D sigue visible). Un descriptor genérico de imagen probablemente no los separe bien. *Hipótesis; riesgo de que la parte genérica no baste.*
- **H-A4.** Reconocer texto de pantalla (OCR) dependería del idioma y del juego, así que no cumple el requisito de generalidad. *Descartada como primera opción.*
- Factibilidad: una señal nueva exige subir la versión del analizador (D-015), ampliar el vocabulario de señales (`TIPOS_SENAL_PERMITIDOS`, proxy y D-052) y reanalizar el video. El análisis de video ya es la etapa más lenta (104,5 s de 119,1 s). *No verificado el costo extra.*

### B. Calidad del candidato y cupo variable

- **H-B1.** Con la escala actual, `umbral_minimo` 40 y `maximo_candidatos` 10, el sistema propone los mejores 10 aunque todos sean `baja`. Un nivel mínimo para proponer cambiaría el número de candidatos con la calidad. En este video dejaría 0 propuestos (todos son `baja`), lo cual es coherente con "calidad antes que cantidad", pero muestra que la escala actual no está calibrada. *Comprobado el hecho; hipótesis el efecto.*
- **H-B2.** Detectar un "codo" (salto entre puntuaciones consecutivas) no sirve aquí: no hay salto natural entre propuestos y rechazados. *Comprobado en este video.*
- **H-B3.** Un nivel relativo a la distribución del propio video (por ejemplo, un percentil de la curva) se adapta a otros contenidos, pero puede forzar candidatos en un video sin momentos buenos. Hay que combinar un mínimo absoluto y uno relativo. *Hipótesis.*
- **H-B4.** Los candidatos de nivel `baja` podrían conservarse como "sugeridos para revisión opcional" y no como propuestos. *Hipótesis de producto.*

### C. Diversidad, señales y redundancia

- **H-C1.** La regla de diversidad no mide diversidad de evidencia: la familia `audio` es siempre cierta (6 dB frente a un mínimo observado de 21,6 en propuestos) y `escena` se activa con un solo evento. Solo exige efectivamente movimiento o un corte. *Comprobado en código y datos.*
- **H-C2.** Esa regla rechazó #11 (visualmente una eliminación), que solo tiene audio. Y dejó pasar menús que tienen un corte de escena. *Hipótesis: la regla es un mal sustituto del criterio de calidad.*
- **H-C3.** Los tres detectores de audio se mueven juntos (r de 0,36 a 0,47) porque miden un mismo fenómeno físico (un golpe de volumen) desde ángulos parecidos. **Esto no demuestra redundancia funcional completa**: cada uno responde a situaciones distintas (por ejemplo, audio tras silencio). Hay que evaluarlo con etiquetas, no asumirlo. *Hipótesis.*
- **H-C4.** Dos candidatos con el mismo contraste de audio alto pueden diferir en valor porque el audio cuenta la intensidad, no el significado. Por eso una puntuación mayor no ordena la calidad en esta muestra (#4 propuesto 4.º, #11 y #17 rechazados con mejor aspecto que #5, #8, #9, #10). *Observado, 3 positivos provisionales. No concluyente.*
- No se elimina ninguna señal ni se cambia un peso en esta fase.

### D. Contexto temporal

- **H-D1.** Un enfrentamiento largo puede dividirse en dos picos que se evalúan por separado. #2 y #23 solapan 8 s y la acción visible parece continuar entre ambos. *Observado en un caso, sin confirmar.*
- **H-D2.** El contexto posterior de 5 s incluye cámara de muerte en #1, #3 y #7. Un contexto fijo no se adapta al tipo de evento. *Observado.*
- **H-D3.** Los núcleos de 7 a 17 s se centran en el pico de audio. Un momento narrativo (preparación, reacción posterior) puede quedar fuera. *Hipótesis; no evaluable sin etiquetas.*
- Esta línea no se incluye entre las tres mejoras iniciales porque su evidencia es un solo caso. Queda para cuando haya etiquetas de M04 y M16.

## 7. Propuesta: tres mejoras iniciales

Ninguna se implementa en esta fase. El orden refleja prioridad y dependencia.

### Mejora 1. Señal genérica de baja información, como puerta configurable

- **Problema.** Menús, pantallas de carga, resultados y video introductorio reciben puntuación por audio y movimiento (observado en #5, #9, #13, #19, #24).
- **Evidencia.** 5 de las 18 ventanas revisadas visualmente en la auditoría son menús, cargas o cinemáticas (#5, #9, #13, #19, #24). 2 de los 10 propuestos (#5, #9) son menús. #19 y #24 tienen movimiento 21,8 y 22,0, los más altos de los 25. *Observado; muestra pequeña.*
- **Componentes afectados.** `modules/vision` (nueva medida y nueva versión del analizador), `plugins/contrato.py` y `frontend/src/lib/proxy/destinos.ts` (vocabulario de señales), `scoring/puertas.py` y `perfiles/modelo.py` (puerta opcional por perfil), `docs/senales.md` y `docs/decisiones.md`. Ningún código específico de un juego.
- **Riesgos.** Una escena de juego con poco detalle (cielo, pasillo oscuro) puede marcarse como baja información. Los menús de otros juegos pueden verse distintos. No separa cámara de muerte (H-A3). Cambiar el analizador obliga a reanalizar y sube el tiempo (video ya es el 88 % del procesamiento).
- **Cómo probarla.** Primero offline, sin cambiar producción: calcular candidatos de descriptores sobre los 30 fragmentos y comparar con las etiquetas humanas (`es_menu_o_carga`, `es_cinematica`). Después, un perfil experimental con la puerta activa, y comparación con la referencia (sección 8). Probar además en al menos un video de otro tipo, sin juego.
- **Métricas de éxito.** Entre los fragmentos etiquetados como menú o cinemática, la fracción detectada; entre los etiquetados Interesante, la fracción excluida por error (debe ser 0 o casi). Sin cifras objetivo hasta tener etiquetas. Tiempo de análisis adicional por hora de video.
- **Efectos secundarios posibles.** Falsos negativos nuevos; mayor tiempo de análisis; los análisis anteriores quedan obsoletos para el perfil que active la puerta.

### Mejora 2. Puerta de calidad y número variable de candidatos

- **Problema.** El sistema completa el cupo con candidatos de baja confianza (10 de 10 `baja` en `gaming`, 7 de 7 en `automatico`).
- **Evidencia.** Comprobado: la distribución de puntuaciones es continua y sin codo, y todos los propuestos son `baja`. Observado: 4 de 10 propuestos no tienen valor visible.
- **Componentes afectados.** `perfiles/modelo.py` (campo opcional, por ejemplo un nivel mínimo para proponer), `candidates/generador.py` (tras el filtro por conflicto y antes del cupo), API y UI (qué se muestra cuando hay 0 o pocos), `docs`. Gran parte se puede ensayar con un perfil nuevo, sin tocar el motor: subir `umbral_minimo` a 50 reproduce "solo `media` o más".
- **Riesgos.** Con la escala actual, ese cambio dejaría 0 propuestos en este video. La escala de puntuación no está calibrada contra juicio humano, así que fijar el valor hoy sería arbitrario. Un umbral relativo puede forzar candidatos en videos sin momentos buenos.
- **Cómo probarla.** Con etiquetas humanas, ver la puntuación a partir de la cual la fracción de Interesante cambia (si existe). Perfil experimental con distintos umbrales. Conservar los candidatos de nivel `baja` como "sugeridos" sin proponerlos.
- **Métricas de éxito.** Precisión de lo propuesto (estricta: solo Interesante; amplia: Interesante y Ambiguo). Número de propuestos por hora de video. Proporción de videos con cero propuestos, que se reporta y no se oculta.
- **Efectos secundarios posibles.** Pérdida de recall si el umbral es alto; experiencia vacía si no se explica por qué no hay candidatos.

### Mejora 3. Revisión experimental de la diversidad y de la dependencia del audio

- **Problema.** La regla de diversidad no filtra lo que quiere filtrar y rechaza un caso posiblemente bueno (#11). El audio aporta la mayor parte de la puntuación.
- **Evidencia.** Comprobado (sección 6, C): audio siempre activo, `escena` presente en los 10 propuestos, contraste de audio entre 64 % y 84 % en 9 de 10, correlaciones de 0,36 a 0,47 entre detectores de audio. Observado: #11 rechazado por `diversidad`.
- **Componentes afectados.** Solo perfiles y análisis offline en una primera etapa (`perfiles/*.json` experimentales, scripts de comparación). Cambios de motor (`scoring/puertas.py`, `scoring/puntuacion.py`) solo si las etiquetas lo justifican.
- **Riesgos.** Ajustar pesos con 30 fragmentos de un video produce sobreajuste. Un efecto en Warzone puede no existir en un podcast.
- **Cómo probarla.** Pruebas de ablación en perfiles experimentales (quitar o atenuar una característica a la vez, relajar o endurecer `minimo_familias`) sobre la copia de datos y comparación con las etiquetas. Medir la información que aporta cada característica respecto a la etiqueta humana.
- **Métricas de éxito.** Una característica solo se cambia si su efecto es estable entre evaluadores y entre al menos dos videos. Reducción de propuestos sin valor sin perder los Interesante.
- **Efectos secundarios posibles.** Cambiar la importancia del audio puede perjudicar contenido de voz (podcast, entrevista), donde el audio es lo principal.

### No incluidas

- Contexto temporal (sección 6, D): una sola evidencia.
- Entrenamiento de ML: con 30 fragmentos de un video no hay muestra suficiente. No se propone hasta tener muchos ejemplos etiquetados y representativos.
- Cambios en Whisper o uso de transcripción como criterio único.

## 8. Protocolo de comparación

### 8.1 Principios

1. La ejecución actual es la referencia y es inmutable. Hash de partida (Comprobado, 2026-12-12):

| Archivo | SHA-256 |
|---|---|
| `data/validacion_publicacion/clipperai.db` | `6b6a33a7e6569d38d52096845551df155620f42120a8cb390526e0224d0f4d23` |
| `…/work/1/scoring/1.json.gz` | `72ada3ecb581fd2f8f3e63309a27ef6f6c75d63258e49cc6822c2e87caf46044` |
| `…/transcripciones/1/1.srt` | `5aec6e3678d19039c27c65a0a83431fff3b8c192850c9f6d6e9493d1323b5f1e` |
| `Warzone.mp4` | `7be75300a51af892a017eea27b1e5dcffcc1531fe32178a7802ea1d9d6321d39` |

La base está en modo WAL. Abrirla con la aplicación puede cambiar el archivo, así que hay que verificar los hashes antes de usarla y consultar solo copias o con `mode=ro&immutable=1`.

2. Toda versión experimental se ejecuta sobre una **copia** de los datos, con `CLIPPERAI_DATA_DIR` apuntando a una carpeta nueva (por ejemplo `data/experimentos/<id>/`), con un perfil experimental de id y versión distintos (cambia `config_hash`). Nunca sobre la base original.
3. La copia ocupa unos 361 MB (de los cuales 118 MB son exportaciones y 118 MB paquetes que no hacen falta para puntuar). Se puede copiar solo la base, `work/` y las transcripciones.
4. Se reutilizan los análisis de audio y video si la versión y los parámetros coinciden (D-065, D-066). Solo se reanaliza si la mejora cambia un analizador.
5. Antes de cualquier comparación, repetir la referencia sobre la copia y confirmar que la `huella_logica` coincide con la original (`da7ba01e…`). Eso demuestra que la copia reproduce la referencia.

### 8.2 Pasos

1. Verificar hashes de la referencia (8.1).
2. Crear la copia y ejecutar la referencia (perfil `gaming` 0.1.0) y la versión experimental, ambas sobre la copia.
3. Guardar los resultados por separado, sin reemplazar nada (cada ejecución con su id, hash de configuración, versiones de los analizadores y fecha).
4. Comparar candidatos: ventanas propuestas, rechazadas y motivos. Dos ventanas coinciden si su superposición sobre su unión es al menos 0,5 (regla propuesta, *hipótesis*).
5. Etiquetar a ciegas los candidatos nuevos de la versión experimental que no estén en la muestra actual. La muestra se compuso con la salida de la referencia, así que sin esto la comparación favorecería a la referencia.
6. Calcular métricas (8.3) y medir recursos (8.4).
7. Escribir un informe por comparación con parámetros, hashes y limitaciones.

### 8.3 Métricas

Todas dependen de etiquetas humanas. **No se calculan ni se presentan hasta tenerlas.**

| Métrica | Definición | Condición |
|---|---|---|
| Precisión de propuestos (estricta) | Interesante / propuestos | Solo con etiquetas de todos los propuestos. |
| Precisión de propuestos (amplia) | (Interesante + Ambiguo) / propuestos | Se reporta junto a la estricta. |
| Interesantes no detectados | Fragmentos etiquetados Interesante que no están entre los propuestos | Es un recall **dentro de la muestra**, no absoluto. |
| Recall absoluto | Interesantes propuestos / interesantes reales | Solo si se etiqueta una muestra aleatoria de ventanas del video completo (o un tramo completo). |
| Falsos positivos | Propuestos etiquetados No interesante | Con desglose por causa (`es_menu_o_carga`, `es_cinematica`, sin acción). |
| Paso de menús | Propuestos con `es_menu_o_carga` o `es_cinematica` = `si` | Mide la Mejora 1. |
| Diversidad | Separación temporal mínima y media, reparto por tercios del video, solapamientos, y variedad de tipos (combate, eliminación, reacción) | Con los `hay_*`. |
| Propuestos por hora | Candidatos propuestos / duración en horas | Comparar con "5 a 10 por hora" sin forzar el cupo. |
| Acuerdo entre evaluadores | Kappa de Cohen | Con un segundo evaluador. |
| Estabilidad | Misma configuración dos veces da la misma `huella_logica` | Ya soportado por el sistema. |

Condiciones mínimas para presentar precisión o recall con intervalos de confianza (propuesta, *hipótesis*): al menos 3 videos de 2 o más tipos de contenido, unas 100 ventanas etiquetadas y al menos 30 Interesante, con dos evaluadores. Por debajo, se reporta como cifras descriptivas con la salvedad.

### 8.4 Recursos

- Tiempo por etapa (análisis de audio, de video, scoring) de la referencia y de la versión experimental, ambas en la misma copia y máquina, 3 repeticiones. Referencia previa: análisis 113,6 s, scoring menos de 1 s (`informe_medicion_warzone.md`).
- Memoria máxima del proceso: **nunca medida** (sin `psutil`, por decisión anterior). Hace falta una forma de medirla sin instalar dependencias (por ejemplo, contadores del sistema operativo) o autorizarla. *Pendiente.*
- Tamaño en disco de los resultados y de la copia.
- El equipo es un i7-1165G7 con 15,6 GB de RAM y procesamiento en CPU.

### 8.5 Criterios de aceptación de una versión experimental (propuestos)

- No pierde ningún fragmento etiquetado Interesante que la referencia sí proponía, salvo que haya justificación escrita.
- No empeora la precisión estricta de lo propuesto.
- Reproduce `huella_logica` en dos ejecuciones.
- No aumenta el tiempo de análisis más de lo acordado (por fijar).
- Se probó en al menos un video que no es de Warzone antes de adoptar el cambio como valor por defecto.

## 9. Limitaciones y riesgos

- **Una sola muestra, un solo video, un solo juego.** Los resultados no se pueden generalizar a podcasts, entrevistas o streams.
- **Muestra con sesgo de origen.** Se compuso a partir de la salida de la referencia y con la mirada de la auditoría. Los controles (3 no revisados y 3 aleatorios) reducen el sesgo, pero no lo eliminan.
- **Ciego con fugas residuales.** La plantilla y el paquete ya no revelan el origen. Quedan dos fugas menores, que no se corrigieron porque exigirían cambiar los fragmentos: (1) la **duración** (Comprobado: las ventanas de picos no cubiertos duran todas 24 s y los controles aleatorios 25 s, mientras que los propuestos varían entre 20 y 35 s; quien note esa regularidad podría deducir que no son candidatos), y (2) el **contenido**: alguien que haya leído la auditoría puede reconocer fragmentos concretos. Por eso quien evalúa no debe haberla leído y quien coordina no debe evaluar. **Ambas fugas están documentadas y aceptadas como limitaciones metodológicas (2026-12-12).** No se reconstruyen los fragmentos para corregirlas.
- **Segundo evaluador sobre 12 fragmentos.** Con tan pocos pares el kappa tiene un intervalo muy amplio y solo orienta. Las etiquetas del primer evaluador son de una sola persona hasta que se amplíe.
- **Los clips de revisión son recodificados.** Tienen la misma duración y contenido, pero no son idénticos byte a byte al original. Si un detalle de calidad importa, hay que mirar el original.
- **Las puntuaciones de los no candidatos no son comparables** con las de los candidatos (son el máximo de la curva suavizada).
- **Hay 210 rechazos no persistidos** (225 menos 15): no se pueden revisar sin volver a ejecutar el scoring en una copia.
- **Memoria sin medir.** Cualquier afirmación sobre consumo de recursos de una versión experimental queda pendiente.
- **Riesgo de sobreajuste a Warzone.** El objetivo es una capacidad que sirva a otros contenidos: cada mejora debe probarse fuera de este video antes de adoptarse.
- **El flujo de la API con perfiles experimentales no se verificó.** Hay que confirmarlo en una copia antes del protocolo.

## 10. Siguientes pasos (sin ejecutar)

1. **Entregar los paquetes** (listos, secciones 5.6 y 5.10): `paquetes/evaluador_1/` al primer evaluador y `paquetes/evaluador_2/` a un segundo evaluador distinto. Entregar solo cada carpeta. La evaluación humana **no ha comenzado** hasta que existan respuestas.
2. El evaluador 1 devuelve `evaluacion_E1_<iniciales>_<fecha>.csv`. Se valida con `scripts/validar_evaluacion.py`.
3. En paralelo, un segundo evaluador distinto recibe `paquetes/evaluador_2/` y devuelve `evaluacion_E2_...csv`, sin contacto con el primero.
4. Con ambos archivos validados, calcular el acuerdo según la sección 5.4 y resolver los desacuerdos.
5. Solo entonces cruzar las etiquetas con `muestra_metadatos.csv` y decidir si hay evidencia para probar la Mejora 1 de forma offline.
6. Reunir al menos un video de otro tipo para la comparación (sin juego, por ejemplo una entrevista o un podcast).
7. Resolver cómo medir la memoria.

Cualquier cambio en el algoritmo requiere aprobación posterior y una decisión nueva en `docs/decisiones.md`.
