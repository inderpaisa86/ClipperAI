# Auditoría de calidad de selección de candidatos (Warzone)

Fecha: 2026-12-12. Fase de auditoría y diagnóstico. No se modificó código, perfiles, umbrales, detectores, Whisper, exportación ni ZIP. No se hicieron commits ni migraciones, no se instalaron dependencias y no se tocó el video original.

Convención de evidencia usada en todo el informe:

- **Comprobado**: dato leído de la base de datos, del archivo de scoring o calculado con un script sobre ellos. Reproducible.
- **Observado**: algo visto en fotogramas extraídos del video. Es mi lectura de imágenes fijas, no una etiqueta humana.
- **Inferido**: conclusión que se deduce de lo comprobado y lo observado, pero no está demostrada.
- **Pendiente**: trabajo que falta o requiere a una persona.
- **No evaluable**: no hay evidencia suficiente para opinar.

## 1. Resumen ejecutivo

1. **Comprobado.** Los 10 candidatos propuestos tienen nivel `baja` (puntuación 42,3 a 49,5; el nivel `media` empieza en 50). Ninguno alcanza `media` ni `alta`. El sistema llenó el cupo de 10 con candidatos de baja confianza.
2. **Observado.** De los 10 propuestos, 1 muestra un enfrentamiento claro (#4, provisional), 5 son ambiguos y 4 no tienen valor de publicación visible: 2 son pantallas de menú (#5, #9) y 2 son pasillos sin acción (#8, #10).
3. **Observado.** Entre 8 de los 15 rechazados revisados hay 2 con combate visible (#11, #17) que el sistema descartó por `diversidad` y `limite_maximo`, y 1 con enemigos cercanos en un tejado (#23, ambiguo). Hay candidatos rechazados por el cupo que se ven mejores que 4 de los propuestos.
4. **Comprobado.** El contraste de audio aporta entre 40 % y 84 % de la puntuación en los propuestos (mediana cercana al 79 %). Cuando la puntuación viene del movimiento (#19, #23, #24: 44 % a 58 %), los fotogramas muestran menús, un video introductorio de helicópteros y enemigos en un tejado.
5. **Observado.** La transcripción solo ayudó en 1 caso (#4, el texto coincide con el enfrentamiento visible, sin confirmar el audio). En 5 de los 10 propuestos no hay ninguna palabra transcrita. Hay 18 segmentos de más de 10 s que suman 902 s (26 % del video) con textos de 2 a 12 palabras, lo que indica tiempos poco fiables.
6. **Inferido.** El scoring premia "audio fuerte frente a su entorno" sin distinguir su causa. Con una sola muestra (un video, un juego, un revisor y sin audio) la evidencia no basta para cambiar pesos ni umbrales. Sí basta para plantear tres hipótesis a probar (sección 10) y para diseñar el conjunto etiquetado que falta.

## 2. Material analizado

| Elemento | Detalle | Estado |
|---|---|---|
| Video | `C:\Users\inder\OneDrive\Desktop\warzone\Warzone.mp4` (772 208 537 bytes, 3412 s, 1280x720, 30 fps). | Comprobado: mismo tamaño que el registrado en la base (ruta `Downloads`). No se comparó el hash. |
| Base de la última ejecución | `C:\Jose\ClipperAI\data\validacion_publicacion\clipperai.db` | Abierta solo en lectura (`mode=ro&immutable=1`). |
| Archivo de scoring | `data\validacion_publicacion\work\1\scoring\1.json.gz` (curva por segundo, características crudas y normalizadas, rechazos). | Leído, no modificado. |
| Generación | id 1, perfil `gaming` 0.1.0, algoritmo 1.1.0, creada 2026-12-12T20:31:01Z. Sin transcripción en el scoring. | Comprobado |
| Transcripción | id 1, modelo `base`, idioma `es` (0,98), 226 segmentos, 1012 palabras, SRT `transcripciones/1/1.srt`. | Comprobado |
| Contenido generado | 6 filas para 5 candidatos (#1 a #5). La fila 2 del #2 es manual. | Comprobado |
| Exportaciones | 9 (#1 a #4 en original y vertical, #5 solo original). | Comprobado |

**Desviación de la ruta indicada.** `C:\Jose\ClipperAI\validaciones\warzone\` no existe. Las evidencias reales están en `data\validacion_publicacion\` (última ejecución) y `data\mediciones\warzone_completo\` (corridas anteriores, no usadas). No se volvió a ejecutar el scoring: los resultados persistidos son íntegros (la huella lógica, el hash del archivo y los 25 candidatos están en la base).

**Evidencias nuevas** (carpeta nueva, no se sobrescribió nada): `data\auditoria_calidad_warzone\`

- `contactos\cand_NN.jpg`: 18 hojas de contacto (8 fotogramas repartidos en la ventana del candidato, un fotograma cada ventana/8 s aproximadamente).
- `contactos_picos_no_cubiertos\pico_*.jpg`: 6 hojas de picos de la curva no cubiertos por ningún candidato.
- `scripts\*.py`: los cuatro scripts de solo lectura usados (`vol.py` vuelca contenidos y transcripción por candidato).

Nada se guardó en `%TEMP%`.

## 3. Candidatos propuestos (los 10)

Todos: perfil `gaming` 0.1.0, nivel `baja`, familias audio+escena activas. Tiempos `mm:ss`. "Nuc." es el núcleo del evento.

| # | Ventana | Dur. | Nuc. | Puntuación | Revisión en la base | Palabras en ventana | Contenido generado |
|---|---|---|---|---|---|---|---|
| 1 | 10:06–10:33 | 27 s | 10:14–10:28 | 49,48 | aceptado | 0 | señales |
| 2 | 33:09–33:39 | 30 s | 33:20–33:34 | 44,77 | aceptado | 33 | transcripción (+1 manual) |
| 3 | 1:07–1:31 | 24 s | 1:15–1:26 | 44,77 | aceptado | 0 | señales |
| 4 | 34:39–34:59 | 20 s | 34:47–34:54 | 44,67 | aceptado | 6 | transcripción |
| 5 | 42:39–43:08 | 29 s | 42:47–43:03 | 44,40 | aceptado | 0 | señales |
| 6 | 39:11–39:46 | 35 s | 39:24–39:41 | 43,97 | pendiente | 4 | no existe |
| 7 | 8:52–9:26 | 34 s | 9:11–9:21 | 43,15 | pendiente | 2 | no existe |
| 8 | 6:27–6:49 | 22 s | 6:37–6:44 | 42,52 | pendiente | 0 | no existe |
| 9 | 26:54–27:18 | 24 s | 27:02–27:13 | 42,45 | pendiente | 0 | no existe |
| 10 | 31:06–31:33 | 27 s | 31:15–31:28 | 42,31 | descartado | 4 | no existe |

**Comprobado.** Las revisiones de #1 a #5 (aceptado) y #10 (descartado) las produjo una regla de script basada en la puntuación. No son etiquetas humanas y no se usan como verdad de referencia.

Aportes por característica (peso efectivo × valor normalizado, media del núcleo, en % de la puntuación del núcleo), calculado con `curva2.py`:

| # | Contraste audio | Salto audio | Audio tras silencio | Movimiento | Escena | Brillo |
|---|---|---|---|---|---|---|
| 1 | 64 | 6 | 0 | 26 | 2 | 1 |
| 2 | 81 | 8 | 0 | 10 | 0 | 2 |
| 3 | 81 | 5 | 0 | 10 | 2 | 2 |
| 4 | 40 | 11 | 6 | 38 | 3 | 2 |
| 5 | 79 | 8 | 0 | 12 | 0 | 0 |
| 6 | 79 | 12 | 0 | 7 | 0 | 2 |
| 7 | 84 | 8 | 0 | 3 | 3 | 2 |
| 8 | 68 | 16 | 11 | 0 | 4 | 0 |
| 9 | 80 | 10 | 3 | 6 | 0 | 1 |
| 10 | 70 | 14 | 9 | 1 | 3 | 3 |

## 4. Candidatos rechazados revisados

De los 15 rechazados guardados se revisaron 8 (los 6 de mayor puntuación entre los rechazados por motivos distintos de `redundante`, más #13 y #11 como muestra de `diversidad`).

**Comprobado, limitación del dato.** El resumen de rechazos indica 225 ventanas rechazadas en total; solo se persistieron 15 (máximo 5 por motivo). No se pueden revisar las otras 210 desde la base.

| # | Ventana | Puntuación | Motivo de rechazo | Familias activas |
|---|---|---|---|---|
| 11 | 50:16–50:35 | 35,12 | diversidad | solo audio |
| 13 | 13:14–13:34 | 32,83 | diversidad | solo audio |
| 16 | 25:32–25:57 | 41,95 | limite_maximo | audio, escena, movimiento |
| 17 | 56:04–56:30 | 40,42 | limite_maximo | audio, escena, movimiento |
| 19 | 1:28–1:55 | 41,58 | separacion (solapa con #3) | audio, escena, movimiento |
| 20 | 31:56–32:18 | 40,53 | separacion | audio, movimiento |
| 23 | 33:31–33:55 | 38,62 | umbral_minimo | audio, movimiento |
| 24 | 27:43–28:07 | 38,18 | umbral_minimo | audio, movimiento |

No revisados: #12, #14, #15, #18 (duplica la ventana de #7), #21, #22, #25.

## 5. Evaluación individual y evidencia

Categorías provisionales. Todas son Observado a partir de 8 fotogramas por ventana. **No evaluable en todos los casos: el audio.** No pude escuchar ningún clip; no sé qué se oye ni si hay gritos, disparos o reacciones. Un fotograma cada 2 a 4 s puede perder una eliminación breve.

### Propuestos

| # | Categoría | Qué se observa | Qué no se puede saber |
|---|---|---|---|
| 1 | Ambiguo | Recorrido por un tejado, indicadores de daño (viñeta roja), luego cámara de muerte con cuenta atrás de 28 s. | Quién eliminó al jugador y cómo. Hay una muerte entre fotogramas, sin enfrentamiento visible. |
| 2 | Ambiguo | Interior (baño y habitación con literas). Un enemigo cruza en un fotograma. Aviso "Nuevo desbloqueado". | Si hubo disparos. La transcripción es ruido ("Vuelve lo tumbo, loca"). |
| 3 | Ambiguo | Aviso de nueva zona segura, descenso por un tejado, fuego en un fotograma y pantalla "5.º puesto". | Si hay eliminación o solo una caída. Es el final de la partida. |
| 4 | **Interesante (provisional)** | Tejado con francotirador: enemigos en pantalla en casi todos los fotogramas (uno tendido, uno muy cerca, disparos con mira). | Resultado exacto (eliminaciones). El texto "No le puedo creer, María" coincide con una reacción, sin confirmar el audio. |
| 5 | No interesante | Menú "Elegir clase / Resurgimiento - Cuartetos" sobre una escena de fondo. | Nada relevante. |
| 6 | Ambiguo | Tejado, francotirador, aviso de zona, un soldado cerca en el último fotograma. | Si hubo combate. |
| 7 | Ambiguo (tendiendo a no interesante) | Saqueo en un edificio, luego cámara de muerte con cuenta atrás 13 a 1 y modo espectador. | Causa de la muerte. Casi toda la ventana es cámara de muerte. |
| 8 | No interesante | Habitación con literas, jugador caminando y mirando por la ventana. Sin enemigos ni acción. | Por qué hubo un pico de audio (ver sección 9). |
| 9 | No interesante | Pantalla de carga "Rebirth Island / Resurgimiento - Tríos" y menú de clases. | Nada relevante. |
| 10 | No interesante | Habitación con literas y miras hacia el exterior. Sin enemigos ni acción. | Nada relevante. |

Resumen: Interesante 1 (#4), Ambiguo 5 (#1, #2, #3, #6, #7), No interesante 4 (#5, #8, #9, #10), No evaluable 0 en lo visual (todos con límite de audio).

La decisión del script de descartar #10 coincide con mi lectura. La de aceptar #5 (un menú) y #1 y #3 (ambiguos) no la respalda.

### Rechazados revisados

| # | Categoría | Qué se observa |
|---|---|---|
| 11 | **Interesante (provisional)** | Nave industrial: pasillos, escalera, enemigos en el pasillo, ventana de "150 XP" con la mira puesta (indica una eliminación), salpicaduras de sangre. |
| 13 | No interesante | Mapa de despliegue con helicóptero y menú de caída. |
| 16 | Ambiguo | Daño, cámara de muerte siguiendo al eliminador con mira, pantalla "3.º puesto". Final de partida. |
| 17 | **Interesante (provisional)** | Nave industrial: enemigos en ventanas y pasarelas, mira sobre un enemigo, sangre, daño recibido y muerte al final. La transcripción dice "y lo mataron", coherente con lo visto. |
| 19 | No interesante | Pantallas posteriores a la partida: desbloqueos de armas e informe "Puesto 5.0". |
| 20 | Ambiguo | Interior con avisos de bombardeo y entrega de armamento; un enemigo aparece en el último fotograma. |
| 23 | Ambiguo (con más potencial que varios propuestos) | Escalera al tejado, dos soldados enemigos muy cerca en los últimos fotogramas, aviso de vuelo de reconocimiento. |
| 24 | No interesante | Menú de clases y video introductorio de helicópteros en rojo. Es lo que más aporta movimiento (58 %). |

### Picos de la curva no cubiertos por ningún candidato

Se revisaron 6 de los 40 mayores picos de la curva suavizada que no están dentro de ningún candidato (los 25 persistidos):

| Pico | Puntuación suavizada | Qué se observa |
|---|---|---|
| 45:47 | 37,2 | Muerte en un tejado y modo espectador. No interesante. |
| 53:50 | 36,7 | Misma nave industrial. Un enemigo agachado cerca de cajas, otro saltando, sangre al final. Ambiguo. |
| 48:36 | 34,9 | Nave industrial, cuerpos en el suelo y un enemigo que se acerca al fondo. Ambiguo. |
| 24:39 | 34,5 | Cámara de muerte, espectador, "3.º puesto", menú. No interesante. |
| 41:05 | 34,3 | Saqueo en un edificio, "El círculo se está cerrando". No interesante. |
| 55:14 | 33,0 | Redespliegue en paracaídas, cámara de muerte y espectador. Ambiguo. |

## 6. Falsos positivos identificados

**Observado.** Entre los 18 candidatos con fotogramas revisados, 5 ventanas son de menú o video introductorio (#5, #9, #13, #19, #24) y 2 son pasillos sin acción (#8, #10). Dentro de los propuestos, 4 de 10 son falsos positivos claros (#5, #8, #9, #10). Otros 5 son ambiguos y dependen de qué ocurra entre fotogramas.

**Comprobado (qué señales los elevaron):**

- #5, #9 (menús) y #8, #10 (pasillos): contraste de audio 68 % a 80 % de la puntuación. En #5 y #9 el valor crudo de contraste es 33,6 y 34,3, comparable a los de #2 y #3.
- #19 y #24 (menú y video introductorio): movimiento 44 % y 58 %. Los valores crudos de `movimiento_relativo` son 21,8 y 22,0, los más altos de los 25 candidatos. Una pantalla de menú que cambia o un video cinemático se leen como "movimiento inusual".
- `cambio_escena` aparece como evento en los 10 propuestos, incluidos #5, #8, #9 y #10.

**Inferido.** El contraste de audio mide "más fuerte que su entorno", no "qué suena". Música de menú, efectos de interfaz, pitidos de cuenta atrás y sonidos de caída pueden producirlo. Como no pude escuchar, no puedo confirmar la causa de #8 y #10. Solo puedo afirmar que visualmente no hay acción.

**Inferido.** La cámara de muerte y el espectador (#1, #7, #16 y los picos 45:47, 24:39 y 55:14) son otro origen recurrente: movimiento de cámara, avisos y audio de otros jugadores. Pueden contener un momento que sí interesa (la muerte), pero la ventana suele ser mayormente espera.

## 7. Falsos negativos identificados o limitaciones

**Observado, posibles falsos negativos (provisionales, no confirmados):**

- #11 (50:16, 35,1): eliminación con "150 XP". Rechazado por `diversidad` porque solo tiene familia de audio.
- #17 (56:04, 40,4): combate con sangre y muerte final. Rechazado por `limite_maximo` aunque supera el umbral mínimo (40). Su puntuación (40,4) está a 1,9 puntos de #10 (42,3), que sí se propuso y que visualmente no tiene acción.
- #23 (33:31, 38,6): enemigos cerca en un tejado. Rechazado por `umbral_minimo`. Solapa con el final de #2 (33:09–33:39). Esto sugiere que el momento de acción empieza justo cuando termina la ventana de #2.
- Picos 53:50 y 48:36 (misma nave industrial): enemigos presentes, ambiguos.

**Limitaciones para afirmar falsos negativos confirmados:**

- No hay etiquetas humanas. Yo no vi el video en movimiento ni oí el audio.
- Solo 15 de 225 rechazos están persistidos.
- Una ventana que el sistema no puntúa alto puede estar en un tramo bueno sin pico de audio (por ejemplo, un duelo silencioso). Con las evidencias actuales no se puede localizar.
- No hay forma objetiva de saber qué momentos "una persona querría compartir" sin un revisor humano que los marque.

Conclusión: hay indicios de falsos negativos, no falsos negativos confirmados.

## 8. Utilidad de la transcripción

**Comprobado.**

- Modelo `base`, idioma `es`. 1012 palabras en 3412 s. En 5 de los 10 propuestos hay palabras en la ventana (#2: 33, #4: 6, #6: 4, #7: 2, #10: 4) y en 5 no hay ninguna (#1, #3, #5, #8, #9).
- 18 segmentos de más de 10 s suman 902 s. Ejemplos: 552 a 881 s "Ha hecho loco" (329 s), 2897 a 3082 s "La pene palana" (185 s), 482 a 552 s "A tío" (70 s). Un segmento que cubre varios minutos con 2 o 3 palabras no sirve para ubicar nada.
- El contenido generado a partir de la transcripción (#2) incluye textos con errores evidentes ("Dóso", "Moreover", "Vuelve lo tumbo").

**Observado.**

| Caso | Aporta | Evidencia |
|---|---|---|
| #4 | Contexto posiblemente útil | "No le puedo creer" coincide con el enfrentamiento visible. El audio no está confirmado. |
| #17 (rechazado) | Coherencia con lo visto | "y lo mataron" coincide con la muerte final en los fotogramas. |
| #2 | Puede inducir a error | El texto parece diálogo pero es ruido. No ayuda a entender que, visualmente, es un recorrido por interiores. |
| #5, #8, #9, #3 | Ausente | Sin palabras. Tampoco se pueden distinguir de #4 por falta de voz. |
| #23 | Ruido | 26 palabras sin sentido claro ("Moreover", "California del León"). |

**Inferido.** En este video el jugador habla poco y a ratos. La densidad de habla no separa momentos interesantes de actividad normal: #4 y #17 tienen palabras, pero #11 (también interesante) no tiene ninguna. La transcripción sirve como contexto complementario para revisar un candidato, no como criterio de selección. Esta conclusión se limita a un video, un hablante y el modelo `base`. No se cambió Whisper.

## 9. Diagnóstico del scoring

Todos los datos de esta sección son Comprobados, salvo lo marcado como Inferido.

**Predominio del audio.** Los pesos efectivos (renormalizados sin transcripción) son: contraste de audio 0,373, movimiento 0,240, salto de audio 0,160, escena 0,093, audio tras silencio 0,067, brillo 0,067. Los tres detectores de audio suman 0,60. En el núcleo de los propuestos el contraste de audio aporta 64 % a 84 %, salvo #4 (40 %).

**Redundancia entre detectores** (correlación por segundo de las características normalizadas): contraste de audio y salto de audio 0,47; salto de audio y audio tras silencio 0,44; contraste de audio y audio tras silencio 0,36; escena y movimiento 0,28; el resto cercano a 0. Es decir, tres detectores de audio se mueven juntos y suman como si fueran evidencia independiente (Inferido).

**Umbrales y cupo.**

- `umbral_minimo` 40, `maximo_candidatos` 10, `niveles` media 50 y alta 70.
- La curva suavizada llega a un máximo de 46,2. Solo 13 de 3413 segundos tienen puntuación suavizada de 40 o más. La puntuación bruta tiene máximo 69,3 y p99 51,7.
- Los 10 propuestos están en un rango de 7,2 puntos (42,3 a 49,5). Dos candidatos rechazados por `limite_maximo` (41,95 y 40,42) estaban por encima del umbral y fuera por el cupo.
- Inferido: el sistema no distingue "bueno" de "el décimo mejor". Con puntuaciones tan juntas, el orden entre #2 y #10 es poco informativo. En la muestra, #4 (rango 4) y #11 y #17 (rechazados con 35 y 40 puntos) son los interesantes, así que la puntuación no ordena la calidad (muestra de 3 positivos: no concluyente).

**Familias y diversidad.** El perfil exige `minimo_familias: 2`. En los 10 propuestos, 8 tienen las 3 familias activas y 2 (#8, #10) tienen audio y escena. La familia "escena" se activa con un solo evento `cambio_escena`, que aparece en los 10 propuestos, también en menús y pasillos sin acción (#5, #8, #9, #10). Por eso la regla no filtra menús. Y sí rechazó ventanas de solo audio: 74 rechazos por `diversidad`, incluido #11, que visualmente es una eliminación (Observado).

**Ventanas y contexto.** El perfil usa 8 s antes y 5 s después del núcleo; duración objetivo 30 s (15 a 45 s). Los núcleos tienen 7 a 17 s. En #1, #3 y #7, la ventana termina o incluye cámara de muerte y pantallas de final de partida (Observado). En #2 y #23 el momento de mayor acción visible cae fuera de la ventana de uno y dentro del otro (Observado, ver sección 7).

**Solapamiento y episodios.** Las reglas de `redundante` (#18 duplica la ventana de #7, 8:52–9:26) y `separacion` (#19 solapa con #3, mínimo 30 s) funcionaron como se espera. La agregación del episodio usa los 5 mejores segundos del núcleo, con episodios de máximo 10 s y separación de 4 s.

**Diversidad entre candidatos.** Observado: de los 10 propuestos, 3 incluyen cámara de muerte o final de partida (#1, #3, #7) y 2 son menús (#5, #9). Inferido: no hay variedad de tipos de momento; todos se originan en un pico de audio, porque esa familia domina el perfil.

**Lo que no se puede afirmar.** Si los pesos o los umbrales están mal calibrados. Con una sola muestra de revisión sin audio, la comprobación indica dónde mirar, no cuánto mover.

## 10. Recomendaciones priorizadas

Ninguna se implementó. Cada una es una hipótesis a validar antes de tocar el scoring.

**Prioridad 1: evitar candidatos claramente irrelevantes**

1. **Descartar ventanas sin juego**: menús, pantallas de carga, informes de partida, video introductorio. Comprobar si una señal genérica de "baja información visual o interfaz estática" (por ejemplo, baja variación de textura y detalle en la imagen, no una lista de menús de Warzone) separa los casos #5, #9, #13, #19, #24. Debe vivir en perfil o analizador, no en el motor (AGENTS.md).
2. **No llenar el cupo con candidatos de baja confianza.** Los 10 propuestos son nivel `baja`. Evaluar un nivel mínimo exigido o permitir menos de 10 propuestos, según el criterio "calidad antes que cantidad".

**Prioridad 2: detectar momentos interesantes que hoy se pierden**

3. Revisar la regla de diversidad para que un pico de audio claro con eliminación (#11) no se rechace solo por no tener segunda familia. Hay que probarlo con etiquetas, no al azar.
4. Revisar el efecto del cupo: #17 quedó fuera por `limite_maximo` aunque superaba el umbral.
5. Reducir la redundancia de los tres detectores de audio (correlación 0,36 a 0,47) para que no cuenten como evidencia independiente.

**Prioridad 3: diversidad y contexto**

6. Revisar el contexto posterior (5 s) cuando hay cámara de muerte: acortar o cortar antes. Valorar un contexto distinto antes del evento.
7. Valorar candidatos que unan ventanas adyacentes cuando la acción continúa (#2 y #23).
8. Diversificar los tipos de momento, de modo que no se propongan 10 variantes de pico de audio.

**Prioridad 4: mejoras futuras (inteligencia audiovisual o ML)**

9. Clasificación de escena (gameplay frente a menú, muerte, espectador) y detección de eventos de interfaz (indicador de eliminación, "150 XP") con modelos ligeros locales. Registrar una decisión antes de añadir dependencias.
10. No entrenar modelos ML hasta contar con muchos ejemplos etiquetados y representativos (varios juegos, podcasts, entrevistas y streams). El conjunto actual (un video, 25 candidatos) no alcanza.

**Precondición común:** crear un pequeño conjunto de etiquetas humanas (empezando por los 25 candidatos y los picos no cubiertos de este informe) y probar cada cambio sobre él. Eso es lo que falta para pasar de hipótesis a decisión.

## 11. Limitaciones de la evaluación

- **No se evaluó audio.** No se escuchó ningún clip. Toda evaluación de potencial de publicación es visual y puede subestimar momentos de reacción verbal o de tensión sonora.
- **Fotogramas, no video.** 8 fotogramas por ventana (uno cada 2 a 4 s, aproximado). Eliminaciones breves pueden no aparecer.
- **Un solo evaluador, sin etiquetas humanas.** Las categorías son provisionales y las hizo un asistente. Las revisiones guardadas en la base no son etiquetas humanas.
- **Una sola muestra.** Un video, un juego (Warzone / Rebirth Island), un modelo de transcripción (`base`), un perfil (`gaming`). No se puede generalizar a podcasts, entrevistas o streams.
- **Cobertura parcial.** 18 de 25 candidatos y 6 picos no cubiertos. Solo 15 de 225 rechazos están persistidos. Los demás no se pudieron revisar.
- **Desviación de ruta.** La carpeta `validaciones\warzone` no existe. Se usó `data\validacion_publicacion`.
- **Scripts.** Los scripts son de solo lectura y están copiados en `data\auditoria_calidad_warzone\scripts\`. La base se abrió con `immutable=1`.
- **Archivos del repositorio.** Esta tarea solo crea este informe. El resto de cambios pendientes que aparecen en `git status` son de trabajo anterior.
