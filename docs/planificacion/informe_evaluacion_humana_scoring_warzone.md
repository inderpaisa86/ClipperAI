# Informe de la evaluación humana del scoring (Warzone)

Fecha: 2026-12-14. Fase de análisis. No se modificó scoring, pesos, umbrales, detectores, perfiles, Whisper, código de producción ni la base de datos. No se hicieron commits ni se instalaron dependencias. No se cambió ninguna etiqueta humana.

Documentos relacionados: `auditoria_calidad_seleccion_warzone.md` (auditoría visual previa) y `plan_evaluacion_humana_scoring.md` (diseño de la muestra y del protocolo).

Datos de trabajo: `data/auditoria_calidad_warzone/evaluacion_humana/respuestas/` (originales, copias de trabajo, validación y resultados). Script: `scripts/analizar_evaluaciones.py`. Resultados completos: `respuestas/analisis/resultados_analisis.txt`.

Convención de evidencia:

- **Comprobado**: dato leído de los archivos o calculado con el script.
- **Evaluación humana**: lo que dicen JuanJo (E1, 30 fragmentos) o Diego (E2, 12 fragmentos). Es opinión de personas con audio e imagen, no un hecho medido.
- **Hipótesis**: explicación posible que falta probar.
- **Pendiente** y **No verificado**: lo que falta o no se pudo comprobar.

## 1. Resumen ejecutivo

1. **Los dos CSV son válidos en formato** (30 y 12 filas, 0 errores). Los originales están protegidos con hash. Hay 67 advertencias de coherencia, la más importante: el campo `observaciones` repite la etiqueta en las 42 filas, así que no explica ningún razonamiento.
2. **Los evaluadores coinciden bastante en lo básico y menos en la frontera entre Interesante y Ambiguo.** En los 12 fragmentos compartidos coinciden en la etiqueta 9 de 12 (75 %), con kappa de 0,59 (intervalo muy amplio: 0,25 a 1,00). No hay ningún caso en que uno diga Interesante y el otro No interesante.
3. **De los 10 propuestos por el sistema, 5 son Interesantes según JuanJo.** Los otros: 3 No interesantes, 1 Ambiguo y 1 No evaluable. Todos los propuestos son de nivel `baja`, y aun así la mitad son buenos. El nivel `baja` no significa "poco valioso".
4. **El sistema deja fuera momentos buenos.** En esta muestra hay 8 fragmentos no propuestos que JuanJo marca Interesante, y 3 de ellos también los marca Diego. Dos son ventanas elegidas al azar en zonas de puntuación baja.
5. **Lo que sí falla con claridad:** pantallas que no son juego (menús, cinemáticas, resultados). 7 de los 21 fragmentos que fueron candidatos son de ese tipo y ninguno es Interesante.
6. **Evidencia suficiente para pasar a pruebas offline con perfiles experimentales. No es suficiente para cambiar el valor por defecto del scoring.** La muestra es pequeña, estratificada a propósito y evaluada por una sola persona en 18 de los 30 fragmentos.

## 2. Integridad y validación de los CSV

| Archivo | Bytes | SHA-256 | `validar_evaluacion.py` |
|---|---|---|---|
| `evaluacion_E1_JuanJo_2026-12-14.csv` | 3097 | `b215a953521f4ee56b74f3a874dd2a474b92e0f20858128d848b35f79571fb91` | 30 filas, 0 errores |
| `evaluacion_E2_Diego_2026-12-14.csv` | 1378 | `8335482d74fce82fab725fb3c076677b085c8915e6ddb617c6d1ccf6dc9add87` | 12 filas, 0 errores |

**Comprobado.**

- Los hashes de los archivos en `Downloads`, en `respuestas/originales/` (solo lectura) y en `respuestas/trabajo/` son iguales, y se repitieron al terminar. El análisis usó solo las copias de trabajo.
- E1 cubre M01 a M30 sin duplicados. E2 tiene los 12 identificadores asignados, sin duplicados y en un orden distinto al de E1.
- Un evaluador por archivo (JuanJo y Diego, personas distintas) y una sola fecha (2026-12-14).
- Hashes de `muestra_metadatos.csv`, la base `clipperai.db`, el archivo de scoring y `Warzone.mp4`: sin cambios.

**Errores de formato:** ninguno.

**Advertencias de coherencia: 67.** No son errores. No se corrigió nada. Detalle en `respuestas/analisis/advertencias_coherencia.csv`.

| Advertencia | Cantidad | Fragmentos |
|---|---|---|
| `observaciones` repite una etiqueta, sin describir | 42 (todas las filas) | todos |
| `observaciones` contradice la etiqueta | 2 | E1 M09 ("No interesante" con etiqueta No evaluable); E2 M17 ("Interesante" con etiqueta Ambiguo) |
| `es_cinematica` = sí con otro tipo de situación | 6 | E1 M01, M18, M24, M26; E2 M11, M16 |
| disparos = sí con combate = no | 6 | E1 M02, M03, M04; E2 M04, M06, M26 |
| tipo menú, cinemática o resultados con combate = sí | 4 | E1 M06, M09, M25; E2 M25 |
| `es_menu_o_carga` = sí con tipo combate real | 2 | E1 M20, M21 (puede ser un menú en parte del clip) |
| Tipo sin su campo correspondiente | 2 | E1 M08 (cinemática, `es_cinematica` = no); E2 M08 (menú, `es_menu_o_carga` = no) |
| No evaluable con campos de contenido rellenos | 1 | E1 M09 |
| Interesante sin `hay_momento_interesante` = sí | 1 | E1 M27 |
| Espacio sobrante al inicio de `observaciones` | 1 | E1 M19 |

**Lo que significa.**

- **No se puede auditar el razonamiento.** Ninguna observación describe lo que se ve u oye. El formulario las exigía no vacías; que se hayan completado con la etiqueta es una **hipótesis** (no hay evidencia de la causa).
- **M09 (E1).** Etiqueta No evaluable con confianza baja, pero la observación dice "No interesante", el tipo es menú y a la vez marca combate, disparos y eliminación. Las respuestas se contradicen entre sí. Se conserva la etiqueta tal como se registró.
- **M27 (E1).** Etiqueta Interesante con confianza alta, combate, disparos, eliminación, reacción y audio relevante, pero `hay_momento_interesante` = no. Es el único Interesante de los 13 sin momento interesante marcado.
- **M17 (E2).** Etiqueta Ambiguo con todos los campos de contenido iguales a los de E1, pero la observación dice "Interesante".
- Estas dudas solo las pueden aclarar sus autores. Si alguno quiere cambiar una respuesta, debe entregar un archivo nuevo. Los originales no se tocan.
- **Independencia:** los archivos no permiten comprobar que trabajaran sin contacto ni que desconocieran la auditoría. Queda pendiente de confirmación por el coordinador.

## 3. Concordancia entre evaluadores

**Aviso:** son 12 fragmentos. Estas cifras describen este caso, no son una validación estadística definitiva. El kappa es una medida de acuerdo que descuenta lo que se esperaría por azar (1 es acuerdo perfecto, 0 es lo esperable por azar). Con 12 casos se mueve mucho.

### Etiqueta (`etiqueta_humana`)

| Medida | Resultado | Intervalo 95 % (remuestreo, orientativo) |
|---|---|---|
| Coincidencia | 9 de 12 (75 %) | |
| Kappa, 4 categorías (solo aparecen 3 en los 12) | 0,59 | 0,25 a 1,00 |
| Kappa estricto (Interesante frente al resto) | 0,67 (10 de 12 coinciden) | 0,23 a 1,00 |
| Kappa amplio (Interesante o Ambiguo frente a No interesante) | 0,83 (11 de 12 coinciden) | 0,44 a 1,00 |

Matriz de confusión (filas = JuanJo, columnas = Diego):

| E1 \ E2 | Interesante | Ambiguo | No interesante | No evaluable |
|---|---|---|---|---|
| Interesante | 4 | 2 | 0 | 0 |
| Ambiguo | 0 | 0 | 1 | 0 |
| No interesante | 0 | 0 | 5 | 0 |
| No evaluable | 0 | 0 | 0 | 0 |

**Comprobado:** los 3 desacuerdos son de un escalón (Interesante frente a Ambiguo, o Ambiguo frente a No interesante) y en los 3 Diego puso la etiqueta más baja. Eso apunta a un criterio algo más exigente de E2. **Hipótesis:** con 3 casos no se puede distinguir un criterio distinto de la casualidad. La etiqueta **Ambiguo** está presente en los 3 desacuerdos, así que es la categoría que genera más discrepancia.

### Casos pedidos

| Fragmento | JuanJo | Diego | Qué se observa en los datos |
|---|---|---|---|
| M08 | Ambiguo, cinemática | No interesante, menú o carga | Ambos dicen que no hay combate, disparos, eliminación ni momento interesante. Discrepan en la etiqueta y en el tipo. Cada uno tiene una incoherencia interna (E1 `tipo` cinemática con `es_cinematica` = no; E2 `tipo` menú con `es_menu_o_carga` = no). Fragmento de baja información que la propia guía no define bien. |
| M10 | Interesante, combate real | Ambiguo, combate real | Coinciden en combate y disparos. JuanJo marca momento interesante = sí; Diego, no sé; reacción: no frente a sí; audio relevante: no frente a sí. |
| M17 | Interesante, combate real | Ambiguo, combate real | **Todos los campos de contenido son iguales**, incluido momento interesante = sí. La única diferencia es la etiqueta, y la observación de Diego dice "Interesante". Posible diferencia de umbral o un error de marcado de E2; no se puede saber sin preguntarle. |

### Campos

Coincidencia sobre los 12 pares (kappa sin los pares con "no sé"):

| Campo | Coincidencia | Kappa | Comentario |
|---|---|---|---|
| `etiqueta_humana` | 75 % | 0,59 | |
| `tipo_situacion` | 75 % | 0,64 | Difieren en M06, M08 y M25 (menú, cinemática, resultados entre sí) |
| `hay_combate` | 92 % | 0,82 | Difieren en M06 |
| `hay_intercambio_disparos` | 92 % | 0,75 | Difieren en M26 |
| `hay_eliminacion` | 92 % (10 pares sin "no sé") | 1,00 | |
| `hay_momento_interesante` | 83 % (10 pares sin "no sé") | 1,00 | Difieren M10 y M26, ambos por un "no sé" |
| `es_menu_o_carga` | 100 % | 1,00 | |
| `hay_reaccion` | 75 % | 0,53 | M05, M10, M25 |
| `hay_audio_relevante` | 67 % | 0,38 | Diego marca "sí" más a menudo |
| `es_cinematica` | 67 % | **-0,20** | Los evaluadores usan este campo de forma opuesta |
| `confianza_evaluador` | 100 % | no definido | Los dos responden casi siempre "alta" |

**Lectura.** Los campos objetivos (combate, disparos, eliminación, menú) coinciden en 92 % a 100 %. Los campos más subjetivos o mal definidos (`es_cinematica`, `hay_audio_relevante`, `hay_reaccion`) coinciden poco. `es_cinematica` no es utilizable como está.

**Sin desacuerdo alguno** en etiqueta, tipo ni campos: M04, M28 y M29.

Desacuerdos completos: `respuestas/analisis/desacuerdos_E1_E2.csv`.

## 4. Resultados de los 30 fragmentos (E1, JuanJo)

| Etiqueta | Cantidad |
|---|---|
| Interesante | 13 |
| Ambiguo | 4 (M08, M13, M23, M30) |
| No interesante | 12 |
| No evaluable | 1 (M09) |

Confianza: 28 alta, 1 media (M01), 1 baja (M09). Un campo casi constante aporta poca información.

| Contenido marcado "sí" | Cantidad (de 30) |
|---|---|
| Combate | 18 |
| Intercambio de disparos | 22 |
| Eliminación | 17 |
| Momento interesante | 12 (3 "no sé") |
| Reacción | 14 |
| Menú o carga | 8 |
| Cinemática | 5 (campo poco fiable, ver sección 3) |
| Audio relevante | 12 |

| Tipo de situación | Cantidad | Etiquetas |
|---|---|---|
| Combate real | 14 | 13 Interesante, 1 Ambiguo |
| Movimiento sin acción | 8 | 7 No interesante, 1 Ambiguo |
| Menú, lobby o carga | 3 | 2 No interesante, 1 No evaluable |
| Cámara de muerte o resultados | 2 | 2 No interesante |
| Cinemática | 2 | 1 Ambiguo, 1 No interesante |
| Mixto | 1 | 1 Ambiguo |

**Evaluación humana.** En esta muestra los 13 Interesantes son todos "combate real", y 13 de los 14 combates reales son Interesantes. Este resultado es propio de un video de disparos en primera persona. No dice qué hace interesante un clip en otro tipo de contenido.

**Combate con "disparos = sí" pero "combate = no":** 6 casos en total (3 en E1, 3 en E2). La definición era "disparos entre partes", así que o se oyen disparos lejanos o el campo se interpretó de otra forma. No se corrigió.

## 5. Comparación con el scoring

Esta muestra **no es aleatoria**. Se compuso a propósito con 10 propuestos, 11 rechazados guardados y 9 ventanas sin candidato (6 picos de la curva que ningún candidato cubría y 3 controles al azar). Las proporciones de abajo describen la muestra, no el video entero.

### Propuestos (10)

| Fragmento | Candidato | Puntuación | E1 (JuanJo) | E2 (Diego) | Tipo (E1) |
|---|---|---|---|---|---|
| M21 | 1 | 49,48 | Interesante | | combate real |
| M07 | 3 | 44,77 | Interesante | | combate real |
| M16 | 2 | 44,77 | Interesante | Interesante | combate real |
| M22 | 4 | 44,67 | No interesante | | movimiento sin acción |
| M06 | 5 | 44,40 | No interesante | No interesante | cámara de muerte o resultados |
| M10 | 6 | 43,97 | Interesante | Ambiguo | combate real |
| M19 | 7 | 43,15 | Interesante | | combate real |
| M05 | 8 | 42,52 | No interesante | No interesante | movimiento sin acción |
| M09 | 9 | 42,45 | No evaluable (ver sección 2) | | menú |
| M30 | 10 | 42,31 | Ambiguo | | mixto |

| Medida (E1 como evaluación principal) | Resultado |
|---|---|
| Precisión estricta (Interesante) | **5 de 10 (50 %)**, intervalo de Wilson 24 % a 76 % |
| Precisión amplia (Interesante + Ambiguo) | 6 de 10 (60 %) |
| Falsos positivos confirmados (No interesante) | 3 de 10 (30 %) |
| No evaluable | 1 |
| Precisión estricta sin el No evaluable | 5 de 9 (56 %) |

**Sensibilidad (no cambia la medida principal).**

- Si M10 se tomara con la etiqueta de Diego (Ambiguo): precisión estricta 4 de 10 (40 %).
- Si M09 se leyera según su observación ("No interesante"): falsos positivos 4 de 10 (40 %).
- **Rango razonable de precisión estricta: 40 % a 50 %**, con un intervalo de confianza muy amplio por n = 10.

**Nivel.** Los 10 propuestos son nivel `baja`, así que no se pueden comparar niveles. Lo comprobable es que `baja` incluye clips que la persona considera Interesantes (5 de 10).

### Rechazados guardados (11 de los 15 guardados)

| Fragmento | Candidato | Puntuación | Motivo | E1 | E2 |
|---|---|---|---|---|---|
| M27 | 16 | 41,95 | límite de cupo | Interesante (con advertencia) | |
| M24 | 19 | 41,58 | separación | No interesante | |
| M02 | 20 | 40,53 | separación | No interesante | |
| M29 | 17 | 40,42 | límite de cupo | Interesante | Interesante |
| M25 | 21 | 39,74 | umbral mínimo | No interesante | No interesante |
| M12 | 22 | 39,05 | umbral mínimo | Interesante | |
| M04 | 23 | 38,62 | umbral mínimo | No interesante | No interesante |
| M26 | 24 | 38,18 | umbral mínimo | No interesante | No interesante |
| M15 | 25 | 37,76 | umbral mínimo | No interesante | |
| M18 | 11 | 35,12 | diversidad | Interesante | |
| M08 | 13 | 32,83 | diversidad | Ambiguo | No interesante |

Resultado: 4 Interesantes, 1 Ambiguo, 6 No interesantes.

### Sin candidato (9)

La "puntuación" de estas ventanas es el máximo de la curva suavizada. **No es comparable** con la de un candidato.

| Fragmento | Tipo | Máx. curva | E1 | E2 |
|---|---|---|---|---|
| M11 | pico no cubierto (48:36) | 34,86 | Interesante | Interesante |
| M17 | pico no cubierto (45:47) | 37,17 | Interesante | Ambiguo |
| M13 | pico no cubierto (53:50) | 36,68 | Ambiguo | |
| M23 | pico no cubierto (40:53) | 34,27 | Ambiguo | |
| M01 | pico no cubierto (24:39) | 34,51 | No interesante | |
| M14 | pico no cubierto (55:14) | 33,04 | No interesante | |
| M28 | control al azar | 24,24 | Interesante | Interesante |
| M20 | control al azar | 27,10 | Interesante | |
| M03 | control al azar | 12,33 | No interesante | |

### Puntuación y etiqueta (21 fragmentos que fueron candidatos)

| Banda de puntuación | n | Interesante | Ambiguo | No interesante | No evaluable |
|---|---|---|---|---|---|
| 44 o más | 5 | 3 | 0 | 2 | 0 |
| 42 a 44 | 5 | 2 | 1 | 1 | 1 |
| 40 a 42 | 4 | 2 | 0 | 2 | 0 |
| menos de 40 | 7 | 2 | 1 | 4 | 0 |

- Mediana de puntuación: Interesante 43,1 (n = 9), No interesante 40,5 (n = 9).
- Probabilidad de que un candidato Interesante tenga más puntuación que uno No interesante: 0,67 (0,5 sería ningún poder de separación). **Exploratorio, con 9 contra 9.**
- La puntuación ordena algo, pero poco. En la banda más alta, 2 de 5 son No interesantes.

### Auditoría visual frente a evaluación humana

La auditoría previa (8 fotogramas, sin audio) coincide exactamente con JuanJo en 8 de los 24 fragmentos que revisó.

- 7 fragmentos que la auditoría llamó "Ambiguo" son Interesantes para JuanJo.
- El único candidato que la auditoría marcó Interesante entre los propuestos (M22) es No interesante para JuanJo.
- M17 (45:47), que la auditoría consideró "muerte y espectador, no interesante", es Interesante para JuanJo y Ambiguo para Diego.

**Lectura.** La revisión sin audio ni video en movimiento infraestimó el valor de los combates. Los resultados de la auditoría deben tomarse como provisionales, como ya indicaba.

## 6. Falsos positivos y posibles falsos negativos

### Falsos positivos (propuestos que no merecen publicarse)

| Fragmento | Candidato | Qué es (E1) | Origen del puntaje | Observación |
|---|---|---|---|---|
| M22 | 4 | movimiento sin acción | 40 % audio, 38 % movimiento | Era el único "interesante" de los propuestos en la auditoría |
| M06 | 5 | cámara de muerte o resultados | 79 % audio | E1 y E2 coinciden en No interesante |
| M05 | 8 | movimiento sin acción | 68 % audio | E1 y E2 coinciden |
| M09 | 9 | menú o carga | 80 % audio | No evaluable según su etiqueta; la observación y el tipo apuntan a No interesante |

Más un Ambiguo (M30, mixto).

### Posibles falsos negativos (no propuestos que JuanJo marca Interesante): 8

| Fragmento | Qué pasó en el sistema | E1 | E2 | Confirmado por 2 evaluadores |
|---|---|---|---|---|
| M29 (cand. 17, 56:04) | Rechazado por límite de cupo, con 40,4 (sobre el umbral de 40) | Interesante | Interesante | Sí |
| M11 (pico 48:36) | Ningún candidato lo cubrió | Interesante | Interesante | Sí |
| M28 (control al azar, 19:30) | Sin candidato, máx. 24,2 | Interesante | Interesante | Sí |
| M17 (pico 45:47) | Ningún candidato lo cubrió | Interesante | Ambiguo | Parcial |
| M27 (cand. 16, 25:32) | Rechazado por límite de cupo, con 42,0 | Interesante (advertencia) | | No |
| M12 (cand. 22, 51:50) | Rechazado por umbral mínimo (39,05) | Interesante | | No |
| M18 (cand. 11, 50:16) | Rechazado por diversidad (solo audio) | Interesante | | No |
| M20 (control al azar, 20:50) | Sin candidato, máx. 27,1 | Interesante | | No |

**Los tres casos de la auditoría:**

- **#11 (M18):** Interesante según E1. No estaba en la muestra de E2.
- **#17 (M29):** Interesante según ambos. Falso negativo confirmado.
- **#23 (M04):** No interesante según ambos. **No es un falso negativo.** La impresión de la auditoría no se confirma.

**Qué los dejó fuera, entre los 5 rechazados que JuanJo marca Interesante y que sí fueron candidatos:**

- 2 por límite de cupo (M27 y M29). Ambos superaban el umbral de 40. Pasaron todas las reglas 12 ventanas y el límite de 10 dejó fuera justo a estas 2. Entre las 10 que entraron, 5 no eran Interesantes (3 No interesantes, 1 Ambiguo y 1 No evaluable). **Hipótesis:** con 2 casos no se puede generalizar, pero muestra que cortar por cupo puede sacar clips buenos.
- 1 por umbral mínimo (M12, a 0,95 puntos del umbral).
- 1 por diversidad (M18).

Entre los 5 rechazados por umbral mínimo con mayor puntuación, 1 es Interesante; entre los propuestos, 5 de 10. No hay evidencia de que el umbral actual separe bien.

**Controles al azar.** Eran ventanas de 25 s elegidas al azar entre las que tienen puntuación máxima menor de 30, condición que cumple el 68 % de las posiciones posibles de una ventana de 25 s (cálculo sobre la curva del scoring). 2 de 3 son Interesantes para JuanJo y 1 de ellos (M28) también para Diego. Los dos Interesantes (19:30 y 20:50) están separados por menos de un minuto, así que pueden pertenecer al mismo tramo de juego y no ser independientes. Con n = 3 no se puede estimar qué fracción de ese 68 % es interesante, pero sí **descarta que las zonas de puntuación baja carezcan de combate**. Los cuatro Interesantes sin candidato (M11, M17, M20, M28) tienen contraste de audio máximo de 11 a 17 dB y movimiento máximo de 1,3 a 1,7; los candidatos Interesantes tienen una mediana de 19,4 dB de contraste.

**Proporción detectada.** De los 13 Interesantes de la muestra, 5 fueron propuestos (38 %). Esta cifra **no es una medida de recall**: la muestra incluye a propósito ventanas rechazadas sospechosas de ser buenas, por lo que está sesgada a favor de los falsos negativos.

## 7. Qué señales se asocian a las etiquetas

Comprobado en los 21 candidatos (exploratorio, n pequeño):

- Los 9 candidatos Interesantes tienen todos al menos un 62 % de su puntuación proveniente del contraste de audio.
- Los 5 candidatos con menos de 60 % de audio (M26 18 %, M04 29 %, M22 40 %, M24 41 %, M02 56 %) son los 5 No interesantes. Los de mayor peso de movimiento (M26 58 %, M04 47 %, M24 44 %, M22 38 %) son No interesantes, y M04 y M26 lo son para ambos evaluadores.
- Los candidatos con mucho audio no se separan solos: entre los 16 con 60 % o más de audio hay 9 Interesantes, 4 No interesantes, 2 Ambiguos y 1 No evaluable. Los No interesantes con mucho audio son menús, resultados, cinemáticas o interiores sin acción (M06, M15, M25, M05).
- Los 7 candidatos que son menú, lobby, cinemática, cámara de muerte o resultados (M06, M09, M15, M26, M08, M25, M24) no incluyen ningún Interesante: 5 No interesantes, 1 Ambiguo y 1 No evaluable. 2 de ellos fueron propuestos (M06, M09).
- Transcripción: la mediana de palabras en la ventana es 0 tanto en Interesantes como en No interesantes. No separa los casos en esta muestra.
- La duración no muestra diferencia útil (mediana 26 s frente a 22 s).

## 8. Limitaciones metodológicas

- **Muestra estratificada, no aleatoria.** Sirve para diagnosticar tipos de error, no para estimar precisión o recall del sistema en general.
- **Un solo video, un solo juego (disparos en primera persona).** No hay evidencia sobre podcasts, entrevistas ni streams.
- **Segundo evaluador con 12 de 30 fragmentos.** Los 18 restantes dependen de una sola persona, incluidos varios casos clave (M12, M18, M20, M27, M21, M07, M19, M22).
- **Kappa con 12 casos.** El intervalo del 95 % va de 0,25 a 1,00. Es una indicación, no un valor.
- **Observaciones sin contenido.** No se puede auditar el motivo de ninguna etiqueta.
- **Incoherencias internas** (M09, M27, M17 de E2, M08 en ambos). Se conservaron las etiquetas tal como se registraron.
- **Campos poco fiables:** `es_cinematica` (kappa -0,20), `hay_audio_relevante` (0,38) y `confianza_evaluador` (casi siempre "alta").
- **Independencia no verificada.** No se puede comprobar con los archivos si los evaluadores conocían la auditoría o hablaron entre sí.
- **Fugas residuales aceptadas** del plan (duración del fragmento como pista indirecta; reconocimiento del contenido por quien conoce la auditoría).
- **Solo 15 de 225 rechazos están guardados.** No se pueden revisar los demás.
- **Sin audio en los fotogramas de la auditoría.** Ya comparado en la sección 5.

## 9. Recomendaciones

El orden refleja el respaldo que tiene cada una. Ninguna se implementó.

### Con evidencia suficiente para actuar (probar offline en una copia)

1. **Descartar escenas que no son juego (Mejora 1 del plan).** Los 7 candidatos de menú, cinemática, cámara de muerte o resultados no incluyen ningún Interesante, y 2 de los 10 propuestos son de ese tipo. Probar offline un descriptor genérico de "baja información" como puerta configurable en un perfil experimental. Medir con las etiquetas de `tipo_situacion` (no con `es_cinematica`) cuántos de esos 7 detecta y cuántos Interesantes pierde (debe ser cero o casi). Riesgo conocido: la cámara de muerte se parece visualmente al juego.
2. **No endurecer el umbral como forma de mejorar la calidad.** Subir el umbral a 50 (nivel `media`) dejaría sin propuestos y descartaría los 5 Interesantes. Mediana de puntuación Interesante 43,1 frente a No interesante 40,5. La Mejora 2 del plan, tal como estaba formulada (una puerta de calidad por nivel), **no está respaldada** por estos resultados. Hay que reformularla: que el número de candidatos dependa de una señal de calidad mejor, no del nivel actual.

### Con indicios que necesitan más validación

3. **Cupo y reglas de rechazo.** El límite de 10 dejó fuera 2 de 2 clips Interesantes que superaban el umbral, y el umbral y la diversidad dejaron fuera otros 2. Probar offline un cupo flexible (por ejemplo, proponer todas las ventanas que superen el umbral hasta un máximo mayor) y relajar `minimo_familias` en un perfil experimental, y medirlo con etiquetas. Con n pequeño, no basta para cambiar los valores actuales.
4. **Peso del movimiento.** Los 4 candidatos dominados por movimiento (38 % a 58 %) son No interesantes. Probar una ablación (bajar o quitar el peso del movimiento) en un perfil experimental. No se debe cambiar el peso por defecto con 4 casos.
5. **Combates que el sistema no ve.** Hay combate interesante en zonas de puntuación baja (M20, M28, M11, M17) con contraste de audio de 11 a 17 dB. Pendiente: **no hay datos para estimar qué fracción del video**. Para medirlo hace falta etiquetar un tramo continuo completo del video (por ejemplo, 15 a 20 minutos consecutivos) y ver cuántos de sus momentos interesantes detectaría el sistema.

### Mejoras del proceso de evaluación (no del algoritmo)

6. **Confirmar las respuestas dudosas con sus autores** (M09 en E1, M17 en E2, M27 en E1) y cualquier cambio entregarlo en un archivo nuevo.
7. **Ampliar el segundo evaluador a los otros 18 fragmentos** (unos 25 minutos), empezando por los que deciden las conclusiones: M12, M18, M20, M27, M21, M07, M19, M22. Requeriría un paquete nuevo para ese evaluador. No se creó.
8. **En la próxima ronda, definir mejor o quitar `es_cinematica`**, y pedir observaciones de una frase que describan lo visto. No se cambian ahora las categorías, como se acordó.

### Qué decidir

La evidencia respalda pasar a **pruebas offline con perfiles experimentales** de las recomendaciones 1, 3 y 4, comparadas contra la ejecución original con el protocolo de la sección 8 del plan. **No respalda cambiar el scoring por defecto.** Las métricas de precisión y recall de esas pruebas solo serán fiables cuando haya etiquetas de más fragmentos y de al menos otro video.

## 10. Archivos

En `data/auditoria_calidad_warzone/`:

- `evaluacion_humana/respuestas/originales/`: los dos CSV (solo lectura) y `SHA256.txt`.
- `evaluacion_humana/respuestas/trabajo/`: copias de trabajo.
- `evaluacion_humana/respuestas/validacion_formal.txt`: registro de la validación.
- `evaluacion_humana/respuestas/analisis/`: `cruce_E1_con_scoring.csv`, `advertencias_coherencia.csv`, `desacuerdos_E1_E2.csv`, `resultados_analisis.txt`.
- `scripts/analizar_evaluaciones.py`.
