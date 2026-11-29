# Matriz de validación de detectores de audio y video

**Versión:** 1.1. Borrador pendiente de revisión humana. No está aprobada.
**Estado:** borrador de diseño. No hay código, migraciones ni resultados nuevos asociados.
**Alcance:** detectores `energia_audio`, `silencio`, `cambio_intensidad` (audio) y `brillo`, `movimiento`, `cambio_escena` (video), versión 1.0.0 de ambos analizadores.
**Fuentes revisadas:** `backend/app/modules/audio/{senales,energia}.py`, `backend/app/modules/vision/{analizador,medidas}.py`, pruebas `test_audio_*` y `test_vision_*`, `docs/senales.md`, `docs/decisiones.md` (D-044, D-048, D-051, D-052, D-058 a D-062) y `docs/arquitectura.md`. La versión 1.1 corrige el diseño metodológico; no añade fuentes de datos nuevas.

---

## 1. Diagnóstico del estado actual

### 1.1 Qué mide cada detector

| Detector | Qué mide exactamente | Cuándo produce una señal | Qué significa `confianza` | Parámetros configurables |
|---|---|---|---|---|
| `energia_audio` | RMS de cada ventana de 200 ms de PCM mono 16 kHz, pasado a dBFS y normalizado (0 = -90 dBFS, 1 = 0 dBFS). | Siempre, una por ventana completa. | Constante 1.0. No mide acierto. | Ventana de 200 ms (fija en código). |
| `silencio` | Tramos consecutivos de ventanas con nivel medio por debajo de un umbral del video completo. | Tramo de al menos 500 ms (D-051). | Constante 1.0. | Umbral: percentil 10 de todas las ventanas + 12 dB, acotado a [-55, -35] dBFS. Duración mínima 500 ms. |
| `cambio_intensidad` | Par de ventanas consecutivas cuyo nivel difiere al menos 12 dB. Abarca las dos ventanas (400 ms). | Cada par que cumple el salto. | Constante 1.0. | Salto mínimo 12 dB (fijo en código). |
| `brillo` | Luminancia media del fotograma en gris, dividida entre 255. | Un punto por muestra de 1 s. | Constante 1.0 (medición directa). | Muestreo 1 s, 320 px, 160 px de análisis. |
| `movimiento` | Fracción de píxeles cuyo gris cambia al menos 20 niveles respecto a la muestra anterior (1 s antes). | Un punto por par de muestras. | Constante 0.6. | Umbral de píxel 20. |
| `cambio_escena` | Fracción de píxeles con cambio de al menos 30 niveles, si supera 0,35 y han pasado al menos 2 s desde la detección anterior. | Corte que cumple ambas condiciones. | Constante 0.8. | Umbral de píxel 30, fracción 0,35, separación mínima 2 s. |

**Observaciones de diagnóstico:**

- **La confianza no mide acierto en ningún detector.** En audio es 1.0 para todas las señales. En video es una constante por método, y el propio `docs/senales.md` lo reconoce. Ninguna decisión de calibración debe apoyarse en `confianza`.
- **El silencio depende de un umbral por video que no se guarda.** La base conserva `valor` (profundidad relativa), pero para recalcularlo en dB hace falta el umbral, que solo existe en memoria durante la consolidación. Por tanto, un resultado no se puede explicar ni reproducir solo con la base.
- **`cambio_intensidad` guarda la magnitud, no la dirección.** `valor = |Δ dB| / 24` pierde si el volumen sube o baja, y eso importa para la lectura editorial.
- **Un salto sostenido genera varias detecciones solapadas.** Con tres ventanas consecutivas de nivel creciente, cada par que cumple 12 dB produce una señal. Los datos del video completo lo confirman: 83 pares a 200 ms y 73 a 400 ms.
- **`cambio_escena` tiene un periodo de bloqueo sin histéresis sobre la señal.** Tras una detección, el código ignora cualquier nueva durante 2 s, aunque el movimiento siga alto. Si el movimiento se mantiene, el detector vuelve a disparar cada 2 s. Ver sección 7.
- **Los detectores de video comparan muestras de 1 s.** Un corte de menos de 1 s o un fundido corto puede no aparecer como evento.
- **El audio se analiza sin separar voz de ruido.** No existe detector de habla. Un silencio puede ser una pausa de conversación, un tramo de juego sin sonido, un menú o una pista digital en cero, y el detector no distingue entre ellos.

### 1.2 Pruebas automatizadas existentes

| Área | Qué cubren | Limitaciones |
|---|---|---|
| `test_audio_senales.py` (≈ 25 casos) | Ventanas de 200 ms, umbral entre -55 y -35, percentil 10 + 12 dB, silencio de 400 ms (se ignora), de 600 ms (se reporta), huecos entre tramos, cambio en el borde de segmento, cambio pequeño sin señal, consolidación sin duplicados en el límite de 60 s. | Todo sintético (tonos, silencios construidos). No hay material real ni caso de salto sostenido. |
| `test_audio_integracion.py` y `test_audio_tarea.py` | Persistencia por el worker, cancelación, error de FFmpeg sin ruta, video sin pista de audio. | No evalúan calidad de las señales. |
| `test_vision_puro.py` | Normalización del brillo, ruido de compresión, variación global de iluminación, fracciones, firmas, límites de fotogramas. | Imágenes sintéticas. |
| `test_vision_analizador.py` | Tiempos exactos en ms, corte aislado detectado, variación pequeña no es corte, distancia mínima entre cortes a través del borde de segmento, segmentos consecutivos iguales a un análisis único. | Ningún caso de movimiento sostenido, giro de cámara ni fundido. |
| `test_vision_api.py`, `test_vision_servicio.py` | API, estado, reanudación sin duplicar. | No miden calidad. |

**Casos sin cobertura relevante:**

1. Movimiento continuo de cámara: no se prueba que no se generen cortes repetidos.
2. Saltos sostenidos de audio: no se prueba cuántas señales produce un ascenso de 3 o más ventanas.
3. Fundidos lentos de imagen y de audio.
4. Silencio digital (pista en cero) frente a pausa con sonido bajo.
5. Contenido real de cualquier tipo. Ningún test usa grabaciones reales.
6. Precisión temporal de los bordes de silencio frente a un evento etiquetado.
7. Estabilidad de la tasa de detecciones entre dos videos de contenido similar.

### 1.3 Información almacenada para evaluar después

| Dato | Dónde está | ¿Suficiente para evaluar? |
|---|---|---|
| Tipo, inicio, fin, valor y confianza de cada señal | `senales` | Parcial. Falta la dirección del audio y el umbral del silencio. |
| Versión del analizador | `analisis.version_analizador` | Sí, para la versión. |
| Parámetros concretos (umbrales, muestreo, tamaños) | No se guardan | **No.** Cambiarlos sin subir versión deja resultados no reproducibles. |
| Umbral de silencio calculado por video | No se guarda | **No.** |
| Fotogramas representativos (6 por minuto como máximo) | `fotogramas` y `work/<video_id>/fotogramas/` | Parcial. No hay miniaturas de cada detección, solo de una selección. |
| Identidad del contenido | `videos`: tamaño, duración, códecs, ruta | **No.** Dos archivos iguales en tamaño y duración no se distinguen. Se necesita SHA-256 completo (sección 1.4). |
| Etiquetas humanas | No existen | **No.** Es el hueco principal. |

### 1.4 Identidad del contenido

**Problema.** La identidad débil (tamaño y duración) puede confundir dos videos distintos. La propuesta anterior, que combinaba tamaño, duración y el SHA-256 de los primeros y últimos 16 MB, no se debe usar como garantía de identidad.

**Propuesta (versión 1.1).**

- **Identidad:** `id_contenido` es el SHA-256 completo del archivo original. Dos archivos con el mismo SHA-256 tienen el mismo contenido. Con distinto SHA-256, el contenido es distinto.
- **Cálculo:** el hash se calcula en bloques, sin cargar el video completo en memoria (AGENTS.md, regla de transmisión).
- **Hash parcial:** el hash de los primeros y últimos 16 MB no garantiza identidad. Dos archivos con la misma cabecera y la misma cola, por ejemplo copias o recodificaciones con metadatos similares, pueden coincidir y tener contenido distinto. Su uso admitido es solo como filtro rápido para descartar candidatos. Cualquier coincidencia debe confirmarse con el SHA-256 completo.
- **Coste:** el cálculo lee el archivo entero. Su coste crece con el tamaño del video y es principalmente de lectura de disco. No está medido. Un video de 57 minutos puede pesar varios gigabytes. Hay que medirlo en el hardware objetivo antes de planificar lotes grandes.
- **Cuándo calcularlo:** solo al preparar un conjunto de evaluación (etapa M0) o al registrar un video cuyas etiquetas se van a usar. No forma parte del flujo de análisis.
- **Cómo conservarlo:** el valor se calcula una vez por archivo y se reutiliza en todas las etiquetas de ese archivo. Junto al hash se guardan tamaño, fecha de modificación y duración como metadatos de control. Si cambian tamaño o fecha de modificación, el hash se recalcula antes de usarlo. Dónde guardarlo (migración o archivo de evaluación fuera del repositorio) queda pendiente de decisión (sección 9.4).
- **Privacidad:** el hash identifica contenido y no revela la ruta. La matriz no almacena rutas locales ni nombres de archivo. Las etiquetas usan solo `id_contenido` y tiempos.

---

## 2. Estructura de la matriz de validación

La matriz separa tres cosas que no deben mezclarse:

1. **Acierto técnico:** el detector midió lo que su regla describe. Ejemplo: hubo un salto de 14 dB entre dos ventanas.
2. **Acierto semántico:** lo que se midió corresponde a un evento real. Ejemplo: el salto corresponde a un disparo.
3. **Utilidad editorial:** el evento real sirve para un clip. Ejemplo: el disparo marca un momento de combate que el espectador seguiría.

Un detector técnico puede acertar en 1 y fallar en 2. Un evento semántico puede ser real y tener utilidad nula, o al revés. Por eso las etiquetas van en campos distintos y ninguna puntuación las combina.

### 2.1 Tabla de detecciones evaluadas

Una fila por señal que el revisor evalúa. Las señales vienen del detector; el revisor no las crea. Las relaciones entre señales y eventos viven en esta tabla, nunca en la tabla `senales`, que no se modifica durante la evaluación.

| Campo | Tipo | Descripción |
|---|---|---|
| `id_evaluacion` | texto | Identificador estable, por ejemplo `EV-0001`. |
| `id_contenido` | texto | SHA-256 completo del archivo original (sección 1.4). No contiene rutas. |
| `categoria_contenido` | enum | `gaming`, `podcast`, `entrevista`, `educacion`, `humor`, `otro`. |
| `analizador` | enum | `audio` o `video`. |
| `detector` | enum | `energia_audio`, `silencio`, `cambio_intensidad`, `brillo`, `movimiento`, `cambio_escena`. |
| `analisis_version` | texto | Versión del analizador, por ejemplo `1.0.0`. |
| `config_id` | texto | Hash de los parámetros usados. **Hoy no existe**; hay que registrarlo antes de evaluar versiones distintas. |
| `senal_id` | entero o nulo | Id de la fila en `senales`. Nulo si el evento lo añade el revisor (falso negativo). |
| `inicio_ms`, `fin_ms`, `centro_ms` | entero | Intervalo tal como lo reporta el detector. `centro_ms` se calcula. |
| `valor`, `confianza` | decimal | Valores registrados. Se copian para análisis, no se usan para etiquetar. |
| `etiqueta_tecnica` | enum | Ver sección 3.1. |
| `etiqueta_semantica` | enum | Ver sección 3.2. |
| `subtipo` | texto | Detalle opcional. Ejemplos: `silencio_digital`, `pausa`, `corte`, `giro`, `fundido`, `pico_sonoro`. |
| `relacion` | enum | `primario`, `duplicado`, `relacionado`, `falso_positivo` (ver sección 3.4). |
| `evento_id` | texto | Id del evento real al que pertenece (sección 2.2). |
| `ambiguedad` | enum | `ninguna`, `empate`, `competencia`, `borde`. Casos que se envían a revisión humana (sección 4.6). |
| `episodio_id` | texto | Solo en la capa de evaluación posterior (sección 7.7). Vacío en los datos originales. |
| `revisor` | texto | Identificador anónimo (R1, R2). |
| `fecha_revision` | fecha | |
| `version_guia` | texto | Versión de este documento con la que se etiquetó. |
| `fragmento` | texto | Nombre del clip revisado, sin ruta. |
| `ventana_contexto_ms` | entero | Ampliación de reproducción que usó el revisor alrededor del evento (sección 2.4). No modifica los tiempos originales. |
| `observaciones` | texto | Libre. Sin rutas ni datos personales. |

### 2.2 Tabla de eventos reales

Una fila por evento que una persona identifica en el material, detectado o no.

| Campo | Tipo | Descripción |
|---|---|---|
| `evento_id` | texto | Identificador estable. |
| `id_contenido`, `categoria_contenido` | | Igual que arriba. |
| `inicio_real_ms`, `fin_real_ms` | entero | Intervalo donde ocurre el evento, según el revisor, sobre la línea temporal del video original. |
| `tipo_evento` | enum | `corte`, `giro`, `fundido`, `pausa_audio`, `silencio_digital`, `pico_sonoro`, `evento_compuesto`, `otro`. |
| `duracion_clase` | enum | `puntual` o `con_duracion`. Ver sección 4.6, paso 5. |
| `detectado_por` | lista | Detectores con una detección primaria emparejada. Vacía si es falso negativo. |
| `relevancia_editorial` | enum | Ver sección 3.3. Solo para eventos reales, nunca para detecciones. |
| `observaciones` | texto | |

### 2.3 Por qué se mantienen separadas las tres evaluaciones

- Una detección se evalúa con `etiqueta_tecnica` y `etiqueta_semantica`. Esas dos son sobre la señal.
- La `relevancia_editorial` se evalúa solo sobre el evento real. Así una detección correcta de movimiento no recibe una puntuación editorial por el hecho de ser correcta.
- Ninguna métrica suma las tres. Se reportan por separado.

### 2.4 Contexto de reproducción y trazabilidad

- El fragmento inicial de revisión dura 10 s, como en la versión 1.0.
- El revisor puede ampliar la reproducción antes y después del evento. Esa ampliación se registra en `ventana_contexto_ms` y no cambia `inicio_ms` ni `fin_ms` de la señal.
- Los intervalos reales (`inicio_real_ms`, `fin_real_ms`) se etiquetan sobre la línea temporal del video original, no sobre el fragmento. Así un evento que empieza antes del fragmento se puede etiquetar con su inicio verdadero.
- Se conserva la trazabilidad entre tres identificadores: `id_evaluacion` (la detección), `fragmento` (lo que se mostró) y `evento_id` (lo que ocurrió). Cada detección debe poder seguirse hasta su evento y su fragmento, y viceversa.
- No hace falta generar fragmentos nuevos para aplicar esta regla.

---

## 3. Diccionario de etiquetas y reglas de revisión

### 3.1 `etiqueta_tecnica`: ¿el detector midió lo que su regla describe?

| Valor | Criterio | Ejemplo |
|---|---|---|
| `correcto` | La señal cumple la regla del detector y su intervalo y valor corresponden a la medida que aparece en el material. | Un salto de 14 dB se da entre dos ventanas en el segundo indicado. |
| `incorrecto` | La regla se cumplió por un artefacto: ruido de compresión, cambio de pista, error de decodificación, cambio de codec. | Un cambio de volumen que se debe a una compresión de la plataforma. |
| `dudoso` | El revisor no puede comprobarlo con el material disponible, por ejemplo un audio no escuchado. | Un silencio evaluado solo con el informe escrito. |

**Regla:** esta etiqueta se refiere a la regla. Un detector puede ser técnicamente correcto y semánticamente falso. Un `cambio_escena` que captura un giro de cámara sigue siendo técnicamente correcto, porque el porcentaje de píxeles cambiados sí superó 0,35.

### 3.2 `etiqueta_semantica`: ¿ocurrió el evento que la señal describe?

| Valor | Criterio | Ejemplo |
|---|---|---|
| `positivo` | Existe un emparejamiento según la sección 4.6 y el error de cada borde está dentro de la tolerancia del detector (sección 4.3). | Un corte real entre dos planos, con la detección dentro de 1 s del cambio. |
| `parcial` | Existe emparejamiento, pero un borde excede la tolerancia, o el intervalo cubre solo una parte del evento o mezcla dos eventos. | Un silencio de 23 s reportado completo donde solo los primeros 5 s son silencio digital. |
| `negativo` | No existe emparejamiento. El evento no ocurre. | Un giro de cámara marcado como corte. |
| `dudoso` | No se puede decidir con el material. | Un silencio sobre el que no se escuchó el audio. |

**Margen de error temporal.** La versión 1.0 usaba un único margen (IoU ≥ 0,5, o bordes a menos de 500 ms). La versión 1.1 usa la tolerancia propia de cada detector (sección 4.3). Un intervalo sin emparejamiento se marca `negativo`. Si el evento existe en otro intervalo, la detección es un falso positivo y el evento va a la tabla 2.2 como falso negativo.

### 3.3 `relevancia_editorial`: ¿el evento sirve para un clip?

Se asigna solo a eventos reales. La rúbrica depende de la categoría de contenido, porque un silencio en una entrevista y en un juego no tienen el mismo valor.

| Valor | Criterio general |
|---|---|
| `alta` | Un espectador se detendría en el momento. Ejemplo: una reacción fuerte, un disparo decisivo, una frase completa con carga emocional. |
| `media` | Aporta contexto útil, pero no basta por sí solo. |
| `baja` | Ocurre, pero no aporta nada que el clip no tenga. |
| `ninguna` | No sirve para un clip. Ejemplo: una pausa de menú. |

**Decisión pendiente:** la rúbrica concreta por categoría debe escribirse en `backend/app/perfiles/*.json` (AGENTS.md) y no en el código del motor. Este documento define solo el campo y la escala.

### 3.4 Reglas de relación entre detecciones

La relación entre detecciones se decide en la capa de evaluación. Nunca cambia la señal original (sección 3.6).

- **`primario`:** la detección que gana el emparejamiento con un evento real según la sección 4.6.
- **`duplicado`:** otra detección del mismo detector que describe el mismo acontecimiento que una primaria. Un solapamiento o una proximidad temporal no bastan por sí solos. Se decide con estos criterios, que se registran todos:
  1. **Continuidad:** entre las dos detecciones no hay un corte, un cambio de plano o un cambio de escena visible en el fragmento. El revisor lo anota.
  2. **Solapamiento o separación:** los intervalos se solapan, o están separados por menos de la tolerancia del detector (sección 4.3).
  3. **Naturaleza del detector:**
     - `cambio_intensidad` produce varios pares solapados en un salto sostenido (sección 1.1). Ese solapamiento es estructural, y su detección adicional se considera duplicado si el revisor no ve un segundo evento.
     - `cambio_escena` repite cortes dentro de un movimiento sostenido (sección 7.2). Esas repeticiones son duplicados del mismo episodio de movimiento.
     - `silencio` no genera duplicados por diseño. Una segunda detección de silencio es un evento distinto, o un error del detector que se revisa aparte.
  4. **Criterio humano:** si los puntos anteriores no bastan, el revisor decide. Si sigue siendo ambiguo, se marca `ambiguedad = competencia` (sección 4.6).
- **`relacionado`:** detección de un detector distinto que coincide en el tiempo. Se registra para el análisis de integración y no cuenta como acierto de ninguno de los dos.
- **`falso_positivo`:** detección que no tiene emparejamiento y no es duplicado ni relacionado.

**La proximidad de 500 ms ya no define duplicados.** Dos detecciones separadas por poco tiempo pueden pertenecer a acontecimientos distintos, por ejemplo dos disparos. Lo que determina el duplicado son los criterios anteriores.

**Regla práctica para dos detecciones del mismo detector, separadas 200 ms, con un salto que sube y luego sube más:** si el revisor no ve dos eventos, la segunda es `duplicado`.

### 3.5 Cómo registrar casos especiales

- **Evento real no detectado:** se crea una fila en la tabla 2.2 con `detectado_por` vacío. Se registra también en la tabla 2.1 con `senal_id` nulo, para poder contar falsos negativos por detector.
- **Varias detecciones de un mismo evento:** la que gana el emparejamiento (sección 4.6) es `primario`. Las demás son `duplicado` si cumplen la sección 3.4, `relacionado` si son de otro detector, o `falso_positivo` en otro caso. Todas se etiquetan técnicamente. Solo la primaria cuenta para precisión.
- **Señal técnica correcta sin evento interesante:** `etiqueta_tecnica = correcto`, `etiqueta_semantica = positivo`, `relevancia_editorial = ninguna`. Es un acierto técnico con evento real, pero sin valor de clip. No debe confundirse con un falso positivo.
- **Evento interesante sin señal técnica:** es un falso negativo del detector, aunque la escena sea relevante. Se marca en la tabla 2.2 con su relevancia editorial.

### 3.6 Reglas de consistencia entre revisores

- Dos revisores etiquetan independientemente al menos el 20 % del conjunto.
- Se mide el acuerdo con kappa de Cohen por etiqueta. Si el kappa es menor de 0,6 en `etiqueta_semantica`, se revisa la guía antes de seguir.
- Las discrepancias se resuelven con un tercer revisor y se registra la decisión en `observaciones`.
- El audio se escucha con auriculares o altavoces. Un revisor que solo lee un informe escrito marca `dudoso`.
- **Las señales originales no se modifican durante la evaluación.** Las etiquetas, las relaciones, los episodios y las ambigüedades viven en la capa de evaluación y referencian `senal_id`. Borrar esa capa no altera la tabla `senales`.

### 3.7 Ejemplos aplicados a los diez fragmentos revisados

Las etiquetas son **provisionales**. Vienen de un informe externo que no escuchó el audio, así que ninguna se trata como definitiva. Las columnas muestran cómo se aplicarían las tres evaluaciones.

| ID | Detector | Técnica | Semántica (provisional) | Editorial (provisional) | Nota de revisión |
|---|---|---|---|---|---|
| 01 | `cambio_escena` | correcto | negativo | ninguna | Superó 0,35. Movimiento de cámara, no corte. Confirmar en el video. |
| 02 | `cambio_escena` | correcto | negativo | ninguna | Igual que 01. |
| 03 | `cambio_escena` | correcto | negativo (no es corte) | alta (combate) | Caso de disociación: técnicamente correcto, semánticamente falso, y editorialmente interesante. El evento real es el combate, no el corte. Debe ir a la tabla 2.2 como evento distinto. |
| 04 | `silencio` | dudoso | dudoso | ninguna | El informe dice falso positivo, pero no escuchó el audio. No se cuenta hasta escucharlo. |
| 05 | `silencio` | correcto | parcial | ninguna | Caída del audio y silencio digital posterior. Subtipo `silencio_digital` y el intervalo reportado excede el evento. |
| 06 | `silencio` | correcto | parcial | ninguna | Igual que 05. |
| 07 | `cambio_intensidad` | correcto | positivo | baja | Pico real. Relevancia baja según el informe. |
| 08 | `cambio_intensidad` | correcto | parcial | media o baja | El intervalo cubre solo una parte del evento. Medir error de borde. |
| 09 | `cambio_intensidad` | correcto | positivo | baja | Varios picos próximos. Según la regla, los posteriores son `duplicado` si el revisor no ve un segundo evento. |
| 10 | `coincidencia` | — | negativo | — | Coincidencia de dos detectores sin evento combinado real. Es `relacionado`, no un detector. |

**Lo que muestran los ejemplos:**

- En 03, la evaluación técnica y la editorial apuntan en direcciones distintas. Una matriz que las mezclara daría una puntuación ambigua.
- En 05 y 06, el "silencio" real es una pista en cero. Si no se separa `silencio_digital` de una pausa, el detector parece peor de lo que es o mejor de lo que es, según la categoría.
- En 09, sin la regla de duplicados, el detector suma tres aciertos donde hay un evento.

### 3.8 Rúbricas de actividad visual y sonora

Esta sección define las etiquetas humanas que se usan en la sección 4.4 para `movimiento`, `energia_audio` y `brillo`. Hay dos rúbricas independientes. Ninguna mide relevancia ni interés.

**Qué significa "actividad" en esta guía.** Es la intensidad perceptible de un fenómeno. No significa que la escena sea interesante, que el momento sea bueno para un clip, ni que la emoción sea alta. Esa lectura pertenece a la relevancia editorial (sección 3.3).

#### 3.8.1 Actividad visual

El revisor observa el fragmento (o la ventana de 5 s de la sección 4.4) y asigna un nivel según la cantidad y la continuidad del movimiento que aparece en la imagen. No importa si el movimiento es de cámara, de personajes o de interfaz.

| Nivel | Nombre | Qué debe observar el revisor |
|---|---|---|
| 1 | Inactividad | Imagen casi fija. Pantalla de carga, menú sin animación, plano fijo sin personas ni objetos en movimiento. |
| 2 | Actividad baja | Movimientos pequeños y localizados: cursor, texto que se desplaza, una persona que gesticula sin desplazarse, paneo muy lento. |
| 3 | Actividad moderada | Movimiento visible y sostenido en una parte de la imagen, o paneo moderado. Cambios de plano lentos. |
| 4 | Actividad alta | Movimiento amplio y continuo en casi toda la imagen: paneos rápidos, desplazamiento del personaje, acción de juego sin pausas. |
| 5 | Actividad extrema | Cambios bruscos y continuos: giros rápidos, sacudidas de cámara, destellos, transiciones seguidas. |

**Reglas del revisor:**

- Se valora lo que se ve, no la causa. Un giro de cámara y un personaje corriendo pueden tener el mismo nivel.
- Si la imagen cambia de plano dentro de la ventana, el revisor usa el nivel del tramo con más movimiento y lo anota.
- La escala es ordinal. Un nivel 4 no es el doble que un 2.

#### 3.8.2 Sonido: intensidad percibida

El revisor escucha el fragmento con auriculares o altavoces al volumen de reproducción fijado en la guía. El volumen es el mismo para todos los revisores. La escala describe lo que se percibe, no el nivel RMS ni el significado del sonido.

| Nivel | Nombre | Qué debe observar el revisor |
|---|---|---|
| 1 | Silencio o ausencia de sonido perceptible | No se percibe nada. Si el silencio es digital (pista en cero), se anota el subtipo `silencio_digital`. Si hay sonido muy bajo que el revisor apenas distingue, es nivel 2. |
| 2 | Sonido bajo | Se percibe sin esfuerzo, como música de fondo baja o ruido de ambiente. |
| 3 | Sonido moderado | Sonido claramente presente, al nivel de una conversación normal o de música de fondo habitual. |
| 4 | Sonido alto | Sonido fuerte que domina la escena: voz elevada, explosión lejana, música intensa. |
| 5 | Sonido muy alto | Sonido intenso y repentino, incómodo, o que tapa el resto del audio. |

**Regla:** estas etiquetas describen intensidad percibida. No describen emoción, interés ni relevancia editorial. Un grito de sorpresa y un ruido de fondo intenso pueden tener nivel 5 de intensidad, y su relevancia para un clip es distinta.

#### 3.8.3 `energia_audio`: tres capacidades separadas

`energia_audio` se evalúa solo en las dos primeras capacidades. La tercera queda fuera de su alcance.

1. **Exactitud técnica de RMS y dBFS.** Se compara el valor calculado por el detector con una medición independiente de la misma ventana. Es una comprobación numérica. No necesita revisor humano y no usa la rúbrica.
2. **Interpretación perceptiva de la intensidad.** Se compara el nivel medido con la rúbrica de sonido (3.8.2). Un revisor humano asigna el nivel. El dBFS no equivale a sonoridad percibida, porque el oído pondera las frecuencias de forma distinta. Por eso la correlación con la rúbrica es información útil, pero no demuestra que la escala sea exacta.
3. **Reconocimiento semántico del sonido.** Identificar si el sonido es un disparo, una voz o una risa. Esta capacidad no pertenece al detector actual. Requeriría otro detector con su propia evaluación. Queda fuera de la evaluación técnica de `energia_audio`.

---

## 4. Métricas y fórmulas

### 4.1 Convenciones

- **Región evaluada `R`:** tramo de video sobre el que hay etiquetas exhaustivas. Sin esa región no se puede medir recall.
- **Detecciones primarias `D`:** detecciones con `relacion = primario` en `R`, excluidas las `dudoso` y las que tienen `ambiguedad` distinta de `ninguna` hasta que un revisor las resuelva.
- **Eventos reales `E`:** eventos de la tabla 2.2 en `R`, excluidos los de relevancia no evaluada.
- **TP:** número de eventos reales emparejados con una detección primaria de un detector dado.
- **Emparejamiento:** se rige por la sección 4.6. La versión 1.0 usaba un emparejamiento por IoU ≥ 0,2 o por distancia de centros. Esa regla queda sustituida.

### 4.2 Métricas de detección de eventos

| Métrica | Fórmula | Cuándo es válida |
|---|---|---|
| **Precisión estricta** | `P = TP_positivo / |D_evaluadas|` | Con |D| ≥ 30. Si no, se reporta como insuficiente. |
| **Precisión amplia** | `P_amplia = (TP_positivo + TP_parcial) / |D_evaluadas|` | Igual. Muestra cuánto del error es de borde. |
| **Recall** | `R = |E emparejados| / |E|` | Solo con etiquetado exhaustivo de `R` o con muestreo aleatorio que cumpla la sección 5.6. Con una muestra de conveniencia no se reporta. |
| **F1** | `F1 = 2PR / (P + R)` | Con P y R válidos. |
| **Falsos positivos por hora** | `FP/h = FP / horas(R)` | Siempre que la región esté definida. |
| **Tasa de falsos negativos** | `FN = 1 − R` | Igual que recall. |
| **Tasa de duplicados** | `Dup = |duplicados| / |todas las detecciones|` | Siempre. Se calcula sobre la capa de evaluación, sin borrar señales. |
| **Error de borde** | Para cada par emparejado: `e_inicio = inicio_det − inicio_real`, `e_fin = fin_det − fin_real`. Se reportan mediana y p90 de `|e|`. | Con al menos 10 pares. |
| **IoU medio** | Media de IoU de los pares emparejados con evento de duración. | Igual. |
| **Ratio de duración** | `r = dur_det / dur_real`, mediana y rango intercuartílico. | Igual. |

**Advertencias de validez:**

- Un falso positivo sin etiquetado exhaustivo puede ser un evento real no etiquetado. Por eso las FP se reportan junto con la región etiquetada.
- Los eventos de un mismo video no son independientes. Los intervalos de confianza deben calcularse agrupando por video (bootstrap por contenido).
- Con menos de 30 eventos por estrato, las métricas se reportan como "insuficientes" y no como valor.
- Las detecciones con `ambiguedad` pendiente se reportan aparte, con su número, y no entran en precisión ni en recall.

### 4.3 Tolerancias temporales por detector

Cada detector tiene su propia tolerancia. Ninguna tolerancia es común a todos. La tolerancia se aplica solo a eventos (sección 4.6, paso 5), no a señales continuas.

| Detector | Clase de evento | Tolerancia | Razón |
|---|---|---|---|
| `silencio` | Con duración | 500 ms en cada borde, evaluados por separado (inicio y fin). | La duración mínima es 500 ms. |
| `cambio_intensidad` | Puntual | 400 ms sobre el centro. | El intervalo abarca dos ventanas de 200 ms. |
| `cambio_escena` | Puntual | 1000 ms sobre el centro. | La muestra es de 1 s, así que un corte puede caer hasta una muestra de distancia. |
| `movimiento`, `brillo`, `energia_audio` | No aplica | No aplica como evento. | Son señales continuas (sección 4.4). |

**Por qué no hay una tolerancia única.** Un silencio se mide por sus bordes con una resolución de 200 ms, mientras que un corte solo tiene resolución de 1 s. Una tolerancia común de 500 ms penalizaría los cortes sin motivo y permitiría demasiado error en los silencios. Cualquier cambio de tolerancia debe registrarse en la guía con su versión.

### 4.4 Señales continuas: `energia_audio`, `brillo`, `movimiento`

Estas señales no son eventos, así que las métricas de la sección 4.2 no aplican directamente.

- **Por ventanas:** se divide `R` en ventanas de 5 s. Cada ventana recibe una etiqueta humana de actividad en escala ordinal de 1 a 5, según la rúbrica de la sección 3.8. Para `energia_audio` se usa la rúbrica de sonido (3.8.2). Para `movimiento`, la de actividad visual (3.8.1). Se mide:
  - **Correlación de Spearman** entre el valor medio de la señal en la ventana y la etiqueta.
  - **AUC** de la curva ROC, con la etiqueta binarizada. La binarización se fija antes de medir: "alta" son los niveles 4 y 5, y "baja" los niveles 1 a 3. Cambiar el corte después de ver los resultados invalida la métrica.
- **Condiciones de uso de Spearman:**
  - Es adecuado porque la etiqueta es ordinal y se espera una relación monótona. Trabaja con rangos, así que no exige una distribución normal.
  - No es adecuado si la relación no es monótona. Por ejemplo, la música alta puede tener nivel de sonido 4 y no ser actividad, o la actividad visual puede ser alta sin que el movimiento de píxeles sea alto si hay un bloque de color uniforme.
  - Requiere al menos tres niveles presentes en `R`. Con empates, se usa la versión que corrige empates.
- **Condiciones de uso de AUC:**
  - Requiere etiqueta binaria, fijada antes de medir.
  - Requiere ventanas de ambas clases. Con pocas ventanas de la clase positiva, el intervalo de confianza es muy amplio, y la métrica se reporta como insuficiente.
  - Mide la capacidad de ordenar, no un umbral. Un AUC alto no indica qué valor de la señal conviene usar como corte.
- **Por eventos agrupados:** cuando el revisor marca un evento, se toma el máximo de la señal en su intervalo y se compara con el máximo fuera de él.
- **No válido** si la etiqueta tiene menos de dos valores usados o si el 95 % de las ventanas tienen la misma etiqueta.

**Para `energia_audio` específicamente:** su calidad se evalúa en tres capacidades separadas (sección 3.8.3). La exactitud técnica de RMS y dBFS se verifica con una medición independiente. La interpretación perceptiva se compara con la rúbrica de sonido. El reconocimiento semántico queda fuera de su evaluación. Como es la base de `silencio` y `cambio_intensidad`, sus errores también se ven a través de esos dos detectores.

### 4.5 Métricas de acuerdo entre revisores

- Kappa de Cohen por etiqueta, sobre el subconjunto doblemente etiquetado.
- Porcentaje de acuerdo de intervalos: `IoU ≥ 0,5` entre los dos revisores para el mismo evento de duración. Para eventos puntuales, se usa la tolerancia de la sección 4.3.

### 4.6 Emparejamiento, empates y casos ambiguos

**Alcance.** Esta regla se aplica a los eventos con intervalo de `silencio`, `cambio_intensidad` y `cambio_escena`. Las señales continuas de la sección 4.4 no se emparejan.

**Paso 1. Candidatos.** Un par (detección, evento real) es candidato si cumple todo lo siguiente:

- Tiene el mismo `id_contenido` y está dentro de la región `R`.
- Tiene el mismo detector.
- La detección se solapa con el evento, o su centro cae dentro de la tolerancia del detector (sección 4.3).

**Paso 2. Prioridad.** Los candidatos se ordenan por estos criterios, en este orden:

1. **Solapamiento temporal.** Un par con solapamiento va antes que uno sin solapamiento. Entre pares solapados, va antes el de mayor IoU.
2. **Distancia entre centros**, normalizada por la tolerancia del detector. Menor distancia, mayor prioridad.
3. **`id_evaluacion`**, solo para que el orden sea reproducible. No refleja calidad.

**Paso 3. Asignación uno a uno.** Se recorren los pares en orden de prioridad. Un par se acepta solo si ni la detección ni el evento tienen ya un par aceptado. Con esta regla:

- Un evento real nunca cuenta más de un acierto del mismo detector.
- Una detección nunca acierta más de un evento.

El método es voraz y su resultado es reproducible. En casos raros, una asignación voraz no maximiza el número de pares. Esos casos se detectan en el paso 4, porque cambian el resultado. Se marcan para revisión y no se resuelven en silencio.

**Paso 4. Empates y competencias.**

- **Empate.** Dos pares tienen la misma prioridad (mismo solapamiento y misma distancia normalizada). El sistema no decide. Se marca `ambiguedad = empate` en las detecciones implicadas, y un revisor decide.
- **Competencia.** Dos detecciones del mismo detector compiten por el mismo evento. La de mayor prioridad es `primario`. La otra se clasifica así:
  - Si el revisor ve un segundo evento, pasa a ser `primario` de ese evento, con su propio `evento_id`.
  - Si no hay segundo evento y se solapa con la primaria, es `duplicado` (sección 3.4).
  - Si el revisor no puede decidir, se marca `ambiguedad = competencia`.
- **Competencia entre detectores distintos.** No se resuelve por prioridad entre detectores. Cada detector se empareja por separado, y el cruce se registra como `relacionado`.

**Paso 5. Eventos puntuales y eventos con duración.** La tabla 2.2 indica la clase de cada evento (`duracion_clase`).

- **Puntual** (duración menor o igual a la tolerancia del detector): se empareja por distancia entre centros dentro de la tolerancia. El IoU no aplica.
- **Con duración** (por ejemplo, un silencio): se empareja por IoU ≥ 0,2. El error de cada borde se mide aparte, con la tolerancia del detector. Un borde fuera de tolerancia da `parcial` (sección 3.2), no `negativo`.

**Paso 6. Registro de casos ambiguos.** Los casos con `ambiguedad` distinta de `ninguna` se listan con su motivo. Hay cuatro motivos:

- `empate`: dos pares con la misma prioridad.
- `competencia`: dos detecciones del mismo detector compiten por el mismo evento y el revisor no decide.
- `borde`: la distancia del centro está dentro de un 10 % por encima o por debajo de la tolerancia. Un pequeño cambio en la tolerancia cambiaría el resultado.
- Sin motivo: `ninguna`.

Los casos ambiguos no entran en precisión ni en recall hasta que se resuelven. Se reporta su número por detector. Si su número es alto, las métricas se consideran insuficientes.

### 4.7 Brillo: medición, variación de iluminación y fundidos

`brillo` mide luminancia media. No detecta por sí mismo un fundido. La evaluación separa tres capacidades:

1. **Medición de luminancia (evaluable hoy).** El valor es la media de la imagen en gris dividida entre 255. Se compara con una medición independiente sobre los mismos fotogramas. No necesita revisor humano.
2. **Detección de variaciones de iluminación (no evaluable como evento hoy).** La serie de `brillo` permite ver cambios de iluminación, pero el detector no emite eventos de variación. Solo puede evaluarse como serie continua, con correlación frente a una rúbrica de iluminación. Esa rúbrica aún no existe, así que no hay métrica que reportar.
3. **Detección de fundidos de entrada y de salida (no evaluable con este detector).** Un fundido es una rampa sostenida de brillo, a veces hacia negro. El detector actual no busca rampas. Además, muestrea cada 1 s, así que un fundido corto puede no dejar ninguna muestra intermedia. Tampoco distingue un fundido de un cambio de escena o de un cambio de iluminación.

**Qué requeriría un detector futuro.** Un perfil temporal que busque rampas sostenidas de brillo (similar a la alternativa D de la sección 7.3). Ese detector se evaluaría contra eventos de tipo `fundido` de la tabla 2.2, con su propia tolerancia y sus propias etiquetas. No se evalúa con el detector de brillo actual.

**Consecuencia para la matriz.** Los umbrales de recall de fundidos que figuraban en la versión 1.0 se retiran. Ningún resultado de `brillo` se presenta como detección de fundidos.

---

## 5. Diseño del conjunto de validación

### 5.1 Principios

1. **No evaluar solo lo que el detector ya encontró.** Si solo se etiquetan detecciones, no se puede medir recall ni detectar eventos perdidos.
2. **Separar desarrollo y prueba.** El conjunto de prueba no se usa para elegir umbrales. Se congela antes de evaluarlo.
3. **Cubrir los tipos de error esperados.** Falsos positivos por movimiento, falsos negativos en eventos cortos, duplicados en eventos sostenidos.
4. **Empezar por gaming y ampliar.** Los otros tipos se añaden cuando el primero esté estable.

### 5.2 Estratos de muestreo

Para cada detector se seleccionan fragmentos de 10 s, en tres grupos:

| Grupo | Cómo se elige | Objetivo | Tamaño inicial propuesto | Qué puede concluirse |
|---|---|---|---|---|
| **A. Detecciones estratificadas** | Por quintil del valor, por posición en el video (inicio, medio, final), y por cercanía al umbral (valor a ±10 % del umbral). | Medir precisión y error de borde. | 60 por detector y por categoría. | Precisión y error de borde. **No mide recall.** |
| **B. Ventanas aleatorias** | Ventanas de 10 s elegidas uniformemente en el video. Se estratifica por nivel de energía y movimiento (cuartiles) para no dejar fuera las zonas silenciosas o estáticas. | Estimar recall y falsos negativos. | Se fija por condición de suficiencia, no por número fijo (ver 5.6). El valor de 100 por categoría es orientativo. | Recall, solo si se cumple la sección 5.6. |
| **C. Casos difíciles** | Movimiento de cámara, giros rápidos, menús y pantallas de carga, escenas cinematográficas, música sin voz, voz sin juego. | Probar falsos positivos específicos. | 30 por categoría. | Falsos positivos en esos casos. **No mide recall ni precisión global.** |

**Estimación de esfuerzo (orientativa, no medida):** unos 190 fragmentos por categoría. Con revisión de 1 a 2 minutos por fragmento, son de 3 a 6 horas por categoría y revisor. Este número debe confirmarse con la primera ronda. Si el grupo B necesita más ventanas para cumplir la sección 5.6, el esfuerzo sube.

### 5.3 Cobertura de casos que el conjunto debe incluir

| Caso | Cómo se asegura |
|---|---|
| Falsos positivos | Grupo A con detecciones de valor medio, y grupo C. |
| Falsos negativos | Grupo B, y revisión de eventos que el revisor encuentra fuera de las detecciones. |
| Eventos repetidos | Seleccionar fragmentos con varias detecciones dentro de 5 s. |
| Duraciones distintas | Estratificar los eventos reales en corto (< 1 s), medio (1 a 5 s) y largo (> 5 s). |
| Cambios graduales | Incluir fundidos, cambios de iluminación lentos y bajadas de volumen. |
| Ruido y variación normal | Grupo B en zonas de bajo movimiento y de música de fondo. |
| Bordes entre segmentos | Verificación automática: los eventos cuyo intervalo cruza un múltiplo de 60 s se marcan y se revisan aparte. |
| Silencio digital frente a pausa | Subtipo explícito en el etiquetado. |

### 5.4 Estrategia progresiva por tipo de contenido

| Fase | Contenido | Propósito |
|---|---|---|
| 1 | Gaming (FPS con movimiento de cámara continuo, y un segundo juego con menos movimiento) | Caso de partida. Se hizo la validación inicial con un solo video. |
| 2 | Podcast (dos personas, música de fondo, pausas de conversación) | Probar `silencio` frente a pausas de habla. |
| 3 | Entrevista (cortes entre cámaras, voz continua) | Probar `cambio_escena` con cortes reales de cámara. |
| 4 | Educación (captura de pantalla o diapositivas, poco movimiento) | Probar falsos positivos cuando casi no hay movimiento. |
| 5 | Humor (risas, público, música) | Probar `cambio_intensidad` en picos no verbales. |

**Restricción:** cada fase necesita su propio conjunto de prueba. No se reutiliza el de gaming para validar podcasts. Las métricas se reportan por tipo de contenido y nunca se agregan entre tipos.

### 5.5 Material y privacidad

- Los videos se quedan en el equipo del usuario, en `data/` o en una carpeta de revisión fuera del repositorio (AGENTS.md: no enviar contenido a terceros).
- En el repositorio solo viven las etiquetas, con `id_contenido` y tiempos, sin rutas ni nombres de archivo.
- Las etiquetas de personas identificables no incluyen descripciones físicas.
- Este documento tampoco incluye rutas locales. Las incidencias de archivos (sección 9.2) se describen sin rutas.

### 5.6 Muestreo, recall y tamaño de muestra

**Principio.** Una muestra no es válida solo por tener un número de fragmentos. Lo que importa es cuántos eventos reales contiene y si la muestra es representativa. Una muestra de 100 ventanas aleatorias puede tener pocos eventos positivos, y entonces no mide recall.

**Registro obligatorio por categoría y detector:**

- Número total de ventanas revisadas.
- Número de eventos reales identificados en esas ventanas (`E`).
- Número de eventos detectados (`TP`) y no detectados (`FN`).
- Número de falsos positivos y de casos ambiguos.
- Origen de cada fragmento: muestreo aleatorio (grupo B) o selección de detecciones (grupos A y C).

**Condiciones de suficiencia:**

- Una muestra es **insuficiente** para medir recall si el número de eventos reales `E` en el grupo B es menor de 30. Hay que ampliar la muestra y no reportar recall.
- Una muestra es **insuficiente** para medir precisión si hay menos de 30 detecciones primarias evaluadas.
- Una muestra es **insuficiente** si el número de casos ambiguos supera un tercio de las detecciones. Una resolución que cambie el resultado hace que la métrica no sea fiable.
- Cuando una muestra es insuficiente, la métrica se reporta como "insuficiente" con sus conteos. Nunca se reporta como valor de prueba.

**Muestreo secuencial para el grupo B.** El tamaño no se fija de antemano. Se añaden ventanas aleatorias en tandas, y se comprueba la suficiencia tras cada tanda. Así se evita revisar fragmentos de más, o usar una muestra que no llega a eventos suficientes. El valor de 100 ventanas por categoría es un punto de partida, no una garantía.

**Estimación de recall con muestra aleatoria.** Para cada ventana aleatoria se cuentan `E_v` (eventos reales) y `TP_v` (eventos reales emparejados con una primaria). El recall es:

`R = Σ TP_v / Σ E_v`

Es un estimador de razón. Sus incertidumbres se calculan con bootstrap por contenido, es decir, remuestreando videos y no ventanas, porque las ventanas de un mismo video no son independientes.

**Diferencia entre muestra aleatoria y muestra de conveniencia.**

- Una **muestra aleatoria** (grupo B) puede estimar recall, porque cada evento tiene probabilidad conocida de entrar en la muestra. Su resultado se puede generalizar a la región `R` de la que se extrajo.
- Una **muestra de conveniencia** (grupos A y C, o detecciones seleccionadas) no puede estimar recall. Las detecciones seleccionadas por quintil o por cercanía al umbral no representan los eventos que el detector no encontró. Un recall calculado sobre esa muestra sería optimista y no debe presentarse.
- Los resultados de la muestra aleatoria y los de la muestra de detecciones seleccionadas se reportan en tablas separadas, con su origen indicado.
- La precisión sí puede medirse sobre el grupo A, siempre que se indique que es precisión de detecciones seleccionadas. No se presenta como precisión general del detector.

---

## 6. Criterios de aceptación propuestos

**Estos umbrales son propuestas iniciales para discutir. No están validados y no deben presentarse como resultados de ningún detector.** Se fijan antes de medir, para que no se ajusten a los resultados.

**Cómo leer estos criterios:**

- Los valores de esta sección no son resultados medidos.
- Deben revisarse según el tamaño de la muestra. Un umbral de precisión con 30 detecciones tiene un intervalo de confianza muy amplio.
- No se puede aprobar un detector solo por alcanzar un valor puntual. Hay que comprobar el intervalo de confianza, calculado por contenido.
- Se necesitan intervalos de confianza adecuados para cada métrica. Un intervalo que incluye el umbral no permite aprobar.
- Los resultados se separan por tipo de contenido (sección 5.4). Un umbral cumplido en gaming no vale para podcast.
- Una métrica sin evidencia suficiente (sección 5.6) se reporta como **insuficiente**, no como valor.

### 6.1 Prioridades por detector

La métrica que más importa depende de lo que el detector debe servir.

| Detector | Función prevista | Métrica prioritaria | Métricas secundarias |
|---|---|---|---|
| `silencio` | Marcar pausas candidatas para cortes o transiciones. | Precisión de borde (error mediano de inicio y fin ≤ 300 ms) y precisión estricta. | Separación de silencio digital frente a pausa. |
| `cambio_escena` | Marcar cortes candidatos en contenido con cámara en movimiento. | Precisión estricta y falsos positivos por hora. | Duplicados y tasa de repetición en movimiento sostenido. |
| `cambio_intensidad` | Marcar picos sonoros como apoyo para momentos. | Tasa de duplicados y error de borde. | Precisión amplia. |
| `movimiento` | Medir actividad visual como contexto. | AUC frente a la etiqueta binarizada de actividad visual (3.8.1). | Correlación de Spearman con la escala ordinal. |
| `brillo` | Medir luminancia media. **No detecta fundidos ni variaciones de iluminación como evento** (sección 4.7). | Error de la medida frente a una referencia independiente sobre los mismos fotogramas. | Correlación de la serie con la rúbrica de iluminación, solo cuando exista una rúbrica aprobada. |
| `energia_audio` | Base de los otros detectores de audio. | Exactitud técnica de RMS y dBFS (3.8.3, punto 1). | Interpretación perceptiva frente a la rúbrica de sonido (3.8.3, punto 2). El reconocimiento semántico queda fuera. |

### 6.2 Umbrales iniciales propuestos

| Detector | Precisión | Recall | Falsos positivos | Duplicados | Error de borde | Acuerdo entre revisores |
|---|---|---|---|---|---|---|
| `silencio` (≥ 1 s) | ≥ 0,80 | ≥ 0,70 | ≤ 2 por hora | ≤ 5 % | mediana ≤ 300 ms | κ ≥ 0,6 |
| `cambio_escena` | ≥ 0,80 | ≥ 0,70 | ≤ 1 por hora en gaming | ≤ 5 % | mediana ≤ 1 s | κ ≥ 0,6 |
| `cambio_intensidad` | ≥ 0,60 | ≥ 0,60 | — | ≤ 10 % | mediana ≤ 200 ms | κ ≥ 0,6 |
| `movimiento` | AUC ≥ 0,70 | — | — | — | — | Spearman ≥ 0,5 |
| `brillo` | No aplica. No hay evento que medir. | — | — | — | — | — |
| `energia_audio` | Exactitud técnica: a definir con la medición independiente. | — | — | — | — | Spearman ≥ 0,5 frente a la rúbrica de sonido |

**Justificación de los valores:**

- Precisión alta en `cambio_escena`, porque cada corte falso ensucia la lista de candidatos, y la evidencia de la sección 7 muestra que hoy el problema es de falsos positivos.
- Duplicados bajos en `cambio_intensidad`, porque el detector se usará como apoyo y la duplicación infla el conteo.
- Error de borde en `silencio` alineado con la duración mínima de 500 ms y la resolución de ventana de 200 ms.
- Los valores son propuestas. Ninguno tiene un intervalo de confianza calculado todavía.

### 6.3 Condiciones de paso

Un detector pasa a la siguiente etapa solo si cumple:

1. Todas sus métricas prioritarias con intervalos de confianza calculados por contenido.
2. Un conjunto de prueba que no se usó para elegir ningún parámetro.
3. Acuerdo entre revisores dentro de lo propuesto.
4. Sin fallos en las pruebas automatizadas existentes ni en los casos de regresión nuevos.
5. Sin métricas marcadas como insuficientes (sección 5.6) entre las prioritarias.
6. Resultados separados por tipo de contenido, sin agregarlos entre tipos.

### 6.4 Lo que no se aprueba por valor puntual

Un detector no pasa porque una métrica quede por encima de su umbral en una sola muestra. Tampoco pasa si el intervalo de confianza incluye el umbral, si el resultado proviene de una muestra de conveniencia, o si la muestra es insuficiente. En esos casos el resultado se reporta como no concluyente.

---

## 7. Análisis específico de `cambio_escena`

### 7.1 Evidencia disponible

Los datos del video completo de 57 minutos, leídos desde la copia de `senales.json` restaurada en la carpeta de trabajo de la Fase 5 (ver sección 9.2), muestran:

- **957 detecciones** en 56,9 minutos, unas 17 por minuto.
- **Separación entre detecciones:** 69,5 % de las separaciones son exactamente 2000 ms, y el 86,4 % son de 4000 ms o menos. Ese valor coincide con el periodo de bloqueo del código.
- **Movimiento previo alto:** en 725 de las 957 detecciones (76 %), el movimiento del segundo anterior ya era ≥ 0,35.
- **Movimiento global:** el 61 % de todos los segundos del video tiene movimiento ≥ 0,35. El umbral de escena no es selectivo para este contenido.
- **Brillo:** el salto mediano de brillo alrededor de una escena es 0,026. Los cortes no se ven como cambios de luminosidad.

### 7.2 Causa probable de la repetición

El código bloquea nuevas detecciones durante 2 s después de una detección, pero no exige que el movimiento haya bajado. Si el movimiento se mantiene alto, el detector puede volver a disparar cada 2 s. El 69,5 % de las separaciones de exactamente 2000 ms encaja con ese mecanismo. Este razonamiento sale del código, y los datos son consistentes con él, pero no se ha confirmado con etiquetas humanas.

Hay dos problemas distintos que conviene separar:

- **Repetición:** un mismo movimiento sostenido produce varias detecciones. Es un problema de agrupación de eventos, y se trata en la capa de evaluación (sección 7.7).
- **Confusión entre corte y movimiento:** un corte real y un giro de cámara producen la misma firma en esta métrica. Es un problema de la medida, y ninguna agrupación lo resuelve por completo.

### 7.3 Alternativas

| Alternativa | Funcionamiento | Ventajas | Desventajas | Coste de CPU (estimado, no medido) | Riesgo principal |
|---|---|---|---|---|---|
| **A. Agrupación en episodios** | Agrupar en un episodio las detecciones consecutivas con movimiento alto. Se evalúa en una capa posterior, sin alterar las señales originales (sección 7.7). | No modifica la señal original. Reduce la repetición. No requiere decodificar más. | No distingue corte de giro. Un corte dentro de movimiento continuo puede perderse al agrupar. | Despreciable. | Falsos negativos introducidos por la agrupación. |
| **B. Histograma de color entre muestras** | Comparar la distribución de color de dos muestras separadas por 1 s. Un cambio de entorno produce una distancia alta. | Robusto a paneos dentro de la misma zona. Separa cambios de ambiente. | Cortes entre escenas parecidas no se detectan. Requiere color, y hoy el análisis es en gris. Cambia el procesamiento de `ancho_analisis`. | Bajo. | Falsos negativos en escenas parecidas. |
| **C. Compensación de cámara con flujo óptico** | Estimar el movimiento global de la cámara entre muestras (homografía con puntos característicos) y medir el residuo. Un corte deja residuo alto. | Ataca directamente el movimiento de cámara. OpenCV ya es dependencia. | Falla con giros rápidos, zoom de mira y objetos en movimiento. Entre muestras de 1 s el movimiento es grande y el seguimiento se rompe. Necesita muestras más frecuentes. | Medio. No medido. | Falsos positivos en giros complejos. |
| **D. Muestreo a 4 fps con perfil temporal** | Muestrear a 4 fps y clasificar la forma de la señal: pico único (corte), meseta (giro sostenido), rampa (fundido). | Usa la forma en el tiempo, no un umbral fijo. Distingue los tres casos. Cortes de menos de 1 s se capturan. | Decodifica más muestras por segundo. D-058 eligió 1 fps, así que cambia una decisión aprobada. Nueva versión del analizador. | Medio a alto. Debe medirse en el hardware objetivo. | Umbrales de forma por calibrar. |
| **E. Combinación** | Agrupación en episodios (A) como base, con histograma (B) como verificación y perfil de forma (D) para clasificar. Flujo óptico (C) solo si los falsos positivos persisten. | Cada parte corrige la debilidad de la anterior. | Más parámetros. Más pruebas. | Medio. | Sobreajuste al conjunto de desarrollo. |

### 7.4 Recomendación de orden

1. **Primero, la matriz de etiquetado** (secciones 3 a 5). Sin etiquetas no se puede decidir entre alternativas, solo especular.
2. **Después, la alternativa A**, evaluada como capa posterior según la sección 7.7. Es barata y es la primera opción a probar. No es la solución definitiva: no distingue por sí sola un corte de un giro de cámara.
3. **Si los falsos positivos siguen altos, la alternativa D**, porque requiere 4 fps y ese es un cambio de decisión aprobada que necesita aprobación.
4. **Flujo óptico (C) como último recurso.** Tiene más riesgo técnico y coste, y no hay evidencia de que sea necesario hasta medir A y D.

### 7.5 Pruebas necesarias antes de cambiar el detector

1. **Casos sintéticos con FFmpeg:** cortes entre fuentes de colores distintos y entre escenas parecidas, paneos a distintas velocidades, fundidos de 0,5 a 3 s, giros rápidos, movimiento continuo de 10 s sin corte. El `conftest.py` ya genera video de prueba con `testsrc`.
2. **Regresión:** las pruebas `test_vision_*` existentes deben seguir pasando. La prueba de distancia mínima entre cortes a través del borde de segmento debe mantenerse.
3. **Conjunto etiquetado de gaming** (sección 5), con métricas de la sección 4.
4. **Medición de CPU** sobre un fragmento de 5 minutos, con el mismo protocolo que la Fase 5 (muestreo de árbol de procesos).
5. **Determinismo:** dos ejecuciones independientes deben dar las mismas señales.
6. **Versionado:** cualquier cambio de regla dentro del detector sube la versión del analizador, porque invalida los resultados previos (D-051, D-057, D-058). La agrupación de la sección 7.7, si se hace como capa posterior, no cambia el detector y no exige nueva versión del analizador, pero sí una versión de la capa de evaluación.

### 7.6 Coste en el hardware disponible

El equipo de referencia es un Intel Core i7-1165G7 con 16 GB de RAM e Intel Iris Xe, sin CUDA. Las alternativas A, B y D usan CPU con OpenCV y FFmpeg, sin aceleración. No se propone depender de OpenCL ni de GPU: el proyecto apunta también a macOS (D-017), y una dependencia de hardware específico rompería la compatibilidad. Los costes indicados son estimaciones, y ninguno está medido.

### 7.7 Agrupación en episodios sin pérdida de información (alternativa A)

**Principio.** La agrupación no modifica el detector ni las señales. Es una operación de evaluación posterior que lee las señales originales y produce una vista agrupada.

**Reglas:**

1. **Las señales originales permanecen intactas.** La tabla `senales` no cambia. Los episodios se guardan en la capa de evaluación, referenciando `senal_id`, con el campo `episodio_id` (sección 2.1).
2. **La agrupación se realiza en una capa posterior.** Si se implementa dentro del detector, cambia su comportamiento y exige una nueva versión del analizador (sección 7.5, punto 6). Por eso se empieza fuera del detector.
3. **Un episodio agrupado no es un cambio de escena.** Un episodio es un intervalo de movimiento alto. No se etiqueta como corte por el mero hecho de agrupar detecciones.
4. **El fin del movimiento no significa necesariamente que haya ocurrido un corte.** Un movimiento puede terminar porque el giro acabó, porque la cámara se detuvo o porque el personaje dejó de moverse. Un corte exige una ruptura de continuidad visible. Esa ruptura la confirma el revisor en el fragmento (sección 3.2), no la caída de la señal.
5. **La evaluación compara detecciones originales y episodios agrupados.** Se usa el mismo conjunto de etiquetas y la misma región `R`. Se miden:
   - **Reducción de duplicados:** la tasa de duplicados de las señales originales frente a la de los episodios.
   - **Falsos negativos introducidos:** eventos de corte que tenían una detección primaria en la señal original y que, tras agrupar, no tienen episodio emparejado. Se cuentan de forma explícita.
   - **Falsos positivos eliminados o creados** por la agrupación.
6. **Ambas medidas se reportan juntas.** Una reducción de duplicados con más falsos negativos no es una mejora. Un resultado que solo muestre la primera no se presenta como válido.
7. **La muestra debe ser representativa.** Estas métricas se calculan sobre el grupo B (sección 5.6), porque el recall depende de ello. Los grupos A y C no sirven para medir falsos negativos.

**Qué no resuelve la alternativa A:** la diferencia entre corte y giro de cámara. Esa diferencia requiere una señal distinta, como la de histograma (B) o la de forma temporal (D), y se evaluaría por separado.

---

## 8. Separación entre detección técnica y relevancia editorial

### 8.1 Principio

Un detector técnico produce señales. Dice qué midió y dónde. No dice si el momento es bueno para un clip. Un sistema futuro de puntuación de momentos consume esas señales y produce un juicio editorial, con su propia versión y configuración.

Ninguna señal técnica recibe una puntuación editorial por sí sola. Un movimiento alto, una pausa o un pico de volumen son datos. Su valor editorial depende del contexto y del perfil de contenido. Una señal técnica no es un momento interesante.

### 8.2 Capas

| Capa | Responsabilidad | Qué produce | Qué no puede hacer |
|---|---|---|---|
| **1. Detectores técnicos** (existentes) | Medir señales de audio y video según reglas fijas y versionadas. | Señales: tipo, intervalo, valor, confianza, versión. | Calcular relevancia, leer perfiles, importar la capa 3. |
| **2. Evidencia humana** (matriz de este documento) | Registrar etiquetas técnicas, semánticas y editoriales, y las relaciones entre señales. | Etiquetas por señal y por evento real. Episodios de la evaluación (7.7). | Modificar señales o parámetros. |
| **3. Puntuación de momentos** (futura) | Combinar señales de la capa 1 con un perfil de contenido para proponer ventanas candidatas. | Ventanas con puntuación, versión del perfil y lista de señales que contribuyen. | Escribir en las tablas de señales. Importar código de detectores. |

### 8.3 Contrato conceptual entre capas

Propuesta de contrato, sin implementar:

- **`SenalLeida`** (capa 1 → capa 3): `id`, `analizador`, `tipo`, `inicio_ms`, `fin_ms`, `valor`, `confianza`, `version_analizador`, `config_id`. La capa 3 solo lee; no recibe la lógica de cálculo.
- **`VentanaCandidata`** (capa 3 → usuario): `inicio_ms`, `fin_ms`, `puntuacion`, `perfil_id`, `version_perfil`, `senales_que_contribuyen` (lista de `id`), `razones` (texto corto generado por reglas). Cada candidata debe poder explicarse por sus señales.
- **Regla de combinación:** una ventana solo puede superar un umbral editorial si combina al menos dos fuentes independientes, o si el perfil lo permite explícitamente. Una sola señal técnica no basta.

### 8.4 Dónde viven los pesos editoriales

Según AGENTS.md, los perfiles son archivos JSON en `backend/app/perfiles/`, y no se codifican pesos en el motor. La capa 3 lee esos JSON. Así un cambio de criterio para gaming o para podcast no requiere tocar código ni detectores.

### 8.5 Consecuencias para la matriz

- La matriz registra las dos evaluaciones por separado, y la capa 3 se evalúa después, con sus propias métricas (por ejemplo, qué proporción de ventanas candidatas tienen relevancia alta según los revisores).
- Un detector no se valida por su impacto en la capa 3, sino por su acierto técnico y semántico. Así un cambio en el perfil no oculta un problema del detector.

---

## 9. Riesgos, decisiones pendientes y recomendaciones

### 9.1 Riesgos

| Riesgo | Impacto | Mitigación |
|---|---|---|
| Las etiquetas humanas son subjetivas, sobre todo en relevancia editorial. | Métricas poco fiables. | Dos revisores, kappa, guía versionada. |
| El audio no se escucha y se etiqueta a partir de descripciones. | Errores en silencios y picos. | Regla de `dudoso`. No contar hasta escuchar. |
| El conjunto de desarrollo se usa para ajustar y también para medir. | Sobreajuste y métricas optimistas. | Separación desarrollo/prueba congelada. |
| No hay registro de parámetros por análisis. | Resultados no reproducibles si cambia la configuración. | Añadir `config_id` antes de comparar versiones. |
| El umbral de silencio no se guarda. | No se puede explicar un silencio solo desde la base. | Guardar el umbral del video con el análisis. |
| La identidad del contenido es débil (tamaño y duración). | Dos videos distintos podrían confundirse. | SHA-256 completo como identidad (sección 1.4). Pendiente de decisión de almacenamiento. |
| Muestras con pocos eventos positivos. | Recall calculado sobre una base insuficiente. | Condiciones de suficiencia y muestreo secuencial (sección 5.6). |
| Muestra de conveniencia presentada como representativa. | Recall optimista. | Separación de resultados por origen de muestra (sección 5.6). |
| El material de gaming tiene un estilo específico. | Un detector ajustado a gaming puede fallar en podcasts. | Estrategia progresiva (sección 5.4). |
| Incidencia de la carpeta de trabajo de la Fase 5. | Pérdida de evidencia de la Fase 5. | **Cerrado.** Restaurada y verificada (sección 9.2). |

### 9.2 Incidencia de la carpeta de trabajo de la Fase 5 (cerrada)

**Estado:** cerrada. La carpeta temporal de trabajo de la Fase 5 había aparecido casi vacía. Se restauró desde la papelera de reciclaje. El resultado verificado es:

- Se recuperaron 459 archivos, con 124.097.160 bytes. La restauración coincidió por completo con el manifiesto previo, incluido el SHA-256 de cada archivo.
- Los diez MP4 de revisión están presentes. FFprobe confirma audio, video y una duración de 10 segundos en cada uno.
- Las doce copias de la carpeta de revisión fuera del repositorio permanecen intactas y verificadas.
- El script `gaps_escena.py` se movió a la carpeta de trabajo restaurada, conservando su SHA-256.
- Se eliminó la carpeta temporal vacía auxiliar.
- Se eliminaron los archivos auxiliares `verificar_organizacion.py` y `verificar_restauracion.py`.
- Los manifiestos y los scripts principales de verificación se conservaron.
- El video original y la base de datos real no se modificaron durante estas operaciones.

Las rutas concretas se omiten en este documento, según la sección 5.5.

### 9.3 Inconsistencias en la documentación

- `docs/senales.md` cita D-015 como la regla de subir versión al cambiar parámetros. D-015 trata de recuperación por segmentos. La regla de versión aparece en D-044, D-051, D-057 y D-058. Hay que corregir la referencia.
- D-048 y D-051 tienen valores distintos para el silencio (400 ms frente a 500 ms y 10 dB frente a 12 dB). El código y `docs/senales.md` siguen D-051, que es la versión aprobada. Conviene marcar D-048 como reemplazada en el propio texto, ya lo indica su estado.

### 9.4 Decisiones pendientes

Ninguna de estas decisiones está tomada. La versión 1.1 es un borrador. Si se aprueban reglas nuevas, cada una se registra como decisión nueva en `docs/decisiones.md`, como exige AGENTS.md.

1. Aprobar la matriz versión 1.1, el diccionario de etiquetas y el conjunto inicial de gaming.
2. Confirmar quién etiqueta, con cuánto tiempo, y si los revisores deben escuchar el audio con auriculares.
3. Definir la rúbrica de relevancia editorial para gaming en `backend/app/perfiles/`.
4. Aprobar el SHA-256 completo como identidad del contenido (sección 1.4) y decidir dónde se guarda. Puede ser una migración, con su decisión, o un archivo de evaluación fuera del repositorio. Igual para `config_id` y el umbral de silencio. Esto exige una migración. No se propone aún.
5. Elegir la primera alternativa de `cambio_escena` a probar (recomendada: A, como capa posterior según la sección 7.7).
6. Confirmar los umbrales de la sección 6, que son propuestas.
7. Aprobar las rúbricas de actividad visual y sonora (sección 3.8), y la binarización fijada antes de medir para AUC.
8. Aprobar las reglas de emparejamiento, empates y duplicados (secciones 3.4 y 4.6), y las tolerancias por detector (sección 4.3).
9. Aprobar las condiciones de suficiencia y el muestreo secuencial del grupo B (sección 5.6).
10. Decidir el tamaño de muestra inicial del grupo B, que hoy es orientativo.

### 9.5 Recomendaciones

- No cambiar ningún detector hasta tener etiquetas del conjunto de desarrollo.
- Registrar `config_id` y el umbral de silencio antes de comparar cualquier versión. Sin eso, una comparación entre versiones no es válida.
- Tratar `confianza` como un campo descriptivo, no como medida de calidad, hasta que tenga un significado medible.
- Guardar la dirección del `cambio_intensidad` (subida o bajada). No requiere cambiar el cálculo de la intensidad, solo registrar el signo.
- Añadir pruebas de caso real (grabación pequeña y etiquetada, con licencia clara) cuando exista el conjunto de desarrollo. Los tests sintéticos no detectan los problemas de esta fase.
- Medir el coste del hash completo en el hardware objetivo antes de planificar el lote de identidad (sección 1.4).

---

## 10. Etapas futuras propuestas (no ejecutadas)

| Etapa | Contenido | Entregable | Requiere aprobación |
|---|---|---|---|
| **M0. Matriz y etiquetas** | Aprobar este diseño (versión 1.1), calcular el SHA-256 completo de los videos del conjunto, crear la carpeta de etiquetas, etiquetar el conjunto de desarrollo de gaming. | Etiquetas en CSV con `id_contenido` y tiempos. Kappa de la primera ronda. | Sí. |
| **M1. Registro de parámetros e identidad** | Añadir `config_id`, el umbral de silencio y el `id_contenido` (SHA-256) al almacenamiento. | Migración y pruebas. | Sí, por migración y decisión nueva. |
| **M2. Evaluador offline** | Script que calcula las métricas de la sección 4 desde las etiquetas y la base, sin ejecutar analizadores. Aplica las reglas de emparejamiento de la sección 4.6. | Informe de métricas por detector y categoría, con conteos y estado de suficiencia. | Sí. |
| **M3. Línea base** | Medir los detectores actuales con el conjunto de prueba congelado. | Tabla de métricas de referencia. | No, si M0 y M2 están aprobados. |
| **M4. Prototipo de escena A** | Agrupación en episodios como capa posterior (sección 7.7), sin cambiar la captura ni las señales originales. Evaluar en desarrollo. | Métricas comparadas con la línea base, con falsos negativos introducidos. | Sí, por decisión de la capa de evaluación. |
| **M5. Prototipo de escena D** | Muestreo a 4 fps y perfil temporal, solo si A no alcanza los criterios. | Medición de CPU y métricas. | Sí, por cambio de decisión D-058. |
| **M6. Ampliación de contenido** | Podcast, entrevista, educación y humor, en ese orden. | Un conjunto de prueba por tipo. | Sí, por cada tipo. |
| **M7. Capa de relevancia** | Contrato `SenalLeida` y `VentanaCandidata`, perfiles en JSON. | Diseño y pruebas de contrato. | Sí. |

**Cada etapa cierra con evidencia medida.** Ninguna etapa cambia el comportamiento de los detectores sin pasar por M3.

---

## Anexo A. Glosario

- **IoU (intersección sobre unión):** solapamiento entre dos intervalos, entre 0 y 1.
- **Kappa de Cohen:** acuerdo entre dos revisores corregido por azar, entre -1 y 1.
- **AUC (área bajo la curva ROC):** capacidad de una señal continua para separar dos clases. 0,5 equivale a azar.
- **Spearman (correlación de rangos):** relación monótona entre dos variables, calculada sobre sus rangos. Válida con etiquetas ordinales.
- **SHA-256:** función de resumen criptográfico. Dos archivos con el mismo SHA-256 tienen el mismo contenido, en la práctica.
- **Bootstrap por contenido:** remuestreo de videos completos con reemplazo, para estimar la incertidumbre sin tratar las ventanas de un mismo video como independientes.
- **Precisión:** fracción de detecciones que corresponden a un evento real.
- **Recall (exhaustividad):** fracción de eventos reales que el detector encuentra.
- **dBFS:** decibelios relativos al máximo digital posible.

---

## Historial de versiones

### Versión 1.1 (borrador, pendiente de revisión humana)

Corrige los problemas metodológicos detectados en la revisión arquitectónica. Es exclusivamente documental. No cambia código, datos ni detectores, y no aprueba la matriz.

- **Identidad del contenido (sección 1.4, 2.1, 9.1):** se sustituye la identidad por tamaño, duración y hash parcial por el SHA-256 completo. El hash parcial queda como filtro, no como garantía. Se describe su coste, cuándo calcularlo y cómo conservarlo sin rutas.
- **Emparejamiento (sección 4.1, 4.3, 4.6, 2.1, 2.2):** emparejamiento uno a uno, con prioridad por solapamiento. Empates y competencias se marcan como ambiguos para revisión humana. Tolerancias específicas por detector. Eventos puntuales y con duración se tratan por separado.
- **Duplicados (sección 3.4, 3.5, 3.6):** se retira la regla de 500 ms. Un duplicado requiere continuidad, solapamiento o separación según el detector, y el criterio humano en caso de duda. Se separan primario, duplicado, relacionado y falso positivo. La agrupación no modifica las señales originales.
- **Recall y tamaño de muestra (sección 5.2, 5.6, 4.2):** se registran ventanas revisadas, eventos reales, detectados y no detectados. Hay condiciones de suficiencia. El grupo B se amplía de forma secuencial. Se separan muestras aleatorias de muestras de conveniencia, y el recall solo se estima con las primeras.
- **Actividad visual, sonora y `energia_audio` (sección 3.8, 4.4, 6.1):** dos rúbricas independientes de cinco niveles, con criterios de observación. `energia_audio` se evalúa en tres capacidades separadas. Spearman y AUC tienen condiciones de uso explícitas y la binarización se fija antes de medir.
- **Brillo (sección 4.7, 6.1, 6.2):** `brillo` se evalúa solo como medición de luminancia. La detección de variaciones y de fundidos se separa y queda para un detector futuro.
- **Contexto de los fragmentos (sección 2.1, 2.4):** el fragmento de 10 s se mantiene. La ampliación de reproducción no modifica los tiempos. Los intervalos reales se etiquetan sobre el video original, con trazabilidad entre detección, fragmento y evento.
- **Agrupación de `cambio_escena` (sección 7.3, 7.4, 7.5, 7.7):** la alternativa A se evalúa como capa posterior. Un episodio no es un corte, y el fin del movimiento no implica un corte. Se miden la reducción de duplicados y los falsos negativos introducidos. La alternativa A sigue siendo la primera opción, pero no se presenta como solución definitiva.
- **Criterios de aceptación (sección 6):** se aclara que los umbrales son propuestas, no resultados. Deben revisarse según el tamaño de muestra, con intervalos de confianza, separados por contenido. Una métrica sin evidencia suficiente se reporta como insuficiente.
- **Incidencia de la Fase 5 (sección 9.2, 9.1, 9.4):** se actualiza al estado real. La carpeta se restauró y verificó. Se retiran las rutas locales del documento.
- **Decisiones pendientes y etapas (sección 9.4, 10):** se añaden las decisiones que quedan por aprobar. M0, M1 y M4 reflejan los cambios.
- **Decisiones arquitectónicas:** no cambian D-044, D-048, D-051, D-052 ni D-058 a D-062. Se mantienen la separación de capas, la confianza no usada como medida de acierto, la separación entre desarrollo y prueba, el versionado, el procesamiento local y la regla de no asumir que una señal técnica es un momento interesante.
