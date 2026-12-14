# Informe: verificación real de la confianza de Whisper y preparación de Warzone2

**Fecha:** 2026-12-14. Sin commits. Sin cambios en código de producción en esta iteración. No se tocaron scoring, detectores ni perfiles.

## 1. Comprobado con Whisper real (modelo `base`)

Entorno aislado: `data/validacion_confianza_real/datos/` (copia de la base del experimento Warzone, versión 13). Video: `Warzone.mp4` (57 min). La transcripción pasó por la API y la cola de trabajos reales (`POST /videos/1/transcripciones`).

| Comprobación | Resultado |
|---|---|
| Whisper devuelve métricas y se guardan | 227 de 227 segmentos con `avg_logprob` y `no_speech_prob`. 1066 de 1066 palabras con `probabilidad`. |
| Rangos guardados | `avg_logprob` de -1,48 a -0,56. `no_speech_prob` de 0,007 a 0,385. `probabilidad` de palabra de 0,000002 a 0,999. |
| Palabras dentro de su segmento | 0 palabras sin segmento contenedor. |
| Texto del segmento igual a sus palabras unidas | 213 de 227 (las 14 restantes difieren en signos o espacios). |
| La transcripción anterior no se altera | La transcripción 1 (223 segmentos, 1020 palabras) conserva todos sus valores en NULL. |
| El generador recibe las métricas | Sí. Los 5 candidatos aceptados generaron contenido con `generador 1.3.0`. |
| Historial conservado | Cada candidato pasó de 1 a 2 versiones. La versión anterior sigue intacta. |
| El generador usa la transcripción nueva | Sí. Entre dos transcripciones completas que cubren el clip, se usa la más reciente. |

### Resultado del generador sobre los 5 candidatos aceptados (datos reales)
| Candidato | Texto en el clip | Título generado |
|---|---|---|
| 26 (10:06) | Sin texto | Neutro |
| 27 (33:09) | 7 segmentos, 2 fiables | "El enemigo sabe tu posición vuelve lo tombo loca" |
| 28 (01:07) | Sin texto | Neutro |
| 29 (34:39) | 2 segmentos, ninguno fiable | Neutro, con aviso de poca confianza |
| 30 (42:39) | Sin texto | Neutro |

- **El texto poco fiable no llegó a títulos ni a textos para redes.** En el candidato 29, el reconocimiento ("no, le puedo creer, marica") quedó fuera de título, texto para redes y descripción.
- En el candidato 27, el texto de los segmentos dudosos tampoco aparece, salvo "lo suelo es tan lejos". Esa frase se repitió en otro segmento sí fiable, así que su presencia no es una fuga.
- **Calidad de ese título:** el único título desde el audio tiene un error evidente ("vuelve lo tombo loca"). Los dos segmentos eran fiables según el criterio (probabilidad media de palabras 0,78 y 0,63). Además, el título une dos segmentos seguidos sin puntuación en una sola frase. Es evidencia de que el criterio provisional es permisivo. No se cambió ningún umbral.
- Lectura de segmentos: revisé a mano 14 segmentos al azar. Los 14 quedaron como dudosos y todos tenían errores evidentes ("Comenciando de la cándula", "Pues se ha riado"). No calculé tasa de error de palabras.
- Solo el 22 % de los segmentos (49 de 227) es fiable con el criterio actual. La mediana de `avg_logprob` es -0,95.

## 2. Hallazgos nuevos con Warzone2
1. **Alucinación que pasa el criterio.** En Warzone2, `base` produjo un segmento "Nangali, Nangali, … ×56". Sus métricas son `avg_logprob` -0,10, `no_speech_prob` 0,45 y probabilidad media de palabras 0,96. El criterio actual lo marca como **fiable**.
   - **Efecto comprobado:** el título y el texto para redes salen neutros, porque el filtro de repetición de frases lo descarta. La **descripción** sí cita el extracto («Nangali, Nangali, …», hasta 300 caracteres).
   - **Arreglo propuesto (pequeño, sin umbral nuevo):** reutilizar la misma guarda de repetición (`PROPORCION_MIN_PALABRAS_DISTINTAS`) para tratar un segmento repetitivo como no fiable. No lo implementé porque pediste no cambiar criterios en esta fase.
2. **Warzone2 casi no tiene voz.** El detector de voz (VAD) halló 14 s de voz en 5350 s (0,3 %), en 8 tramos. En Warzone había unas 1000 palabras. Con el idioma forzado a español, esos tramos dieron `avg_logprob` -4,95 y texto sin sentido. Con detección automática, el idioma salió "yo" (yoruba, probabilidad 0,21) y el texto fue la alucinación anterior.
   - **Consecuencia:** para Warzone2 la transcripción no aporta nada. Conviene desmarcar "Transcribir también".
   - **Riesgo general:** el idioma se detecta con los primeros tramos de voz y no hay ajuste de idioma. Un video sin voz clara puede decodificarse en un idioma erróneo. Un ajuste de idioma por configuración sería un cambio pequeño, pero no lo implementé: requiere decidir el valor por defecto.

## 3. Transcripciones anteriores: cómo volver a transcribir
- **El sistema ya lo permite.** El índice único solo impide dos transcripciones *activas* (en cola o procesando) por video. Las completadas se conservan como historial. `POST /videos/{id}/transcripciones` sobre un video ya transcrito creó la transcripción 2 sin tocar la 1 (comprobado).
- No se borra ni se sobrescribe nada. Las generaciones de contenido existentes se conservan: regenerar el texto añade una versión nueva.
- **Limitación en la interfaz:** el botón "Solo transcribir" se desactiva cuando ya hay una transcripción completa. Desde la interfaz no se puede pedir una segunda.
- **Cambio mínimo propuesto (no implementado):**
  1. Backend: añadir `con_confianza` (verdadero si algún segmento tiene `avg_logprob`) a la respuesta de transcripciones. Sin cambio de base de datos.
  2. Frontend: si la transcripción completa más reciente no tiene confianza, mostrar "Volver a transcribir (con confianza)" y activar el botón.
- Mientras tanto se puede usar la API directamente, como hicieron estas pruebas.

## 4. Warzone2: estado de preparación
**Archivo:** `C:\Users\inder\OneDrive\Desktop\warzone\Warzone2.mp4` (junto a `Warzone.mp4`).

| Dato | Valor |
|---|---|
| Duración | 5350,040091 s (1 h 29 min 10,04 s) |
| Tamaño | 1.188.814.481 bytes (1133,7 MiB) |
| SHA-256 | `8BACCE97DBF66AE3FDE188A9389E17C4FA047F3C804FE0F937109FF15DC8F09B` |
| Contenedor | MP4 (mov,mp4,m4a,3gp,3g2,mj2) |
| Video | H.264 High, 1280×720, yuv420p, 30 fps constantes, 1,65 Mb/s |
| Audio | 1 pista AAC LC, estéreo, 44,1 kHz, 128 kb/s |

**Entorno aislado (listo):** `C:\Jose\ClipperAI\data\warzone2_aislado\`
- `datos/clipperai.db`: proyecto "Warzone2 aislado" y el video importado por referencia (el original no se copia ni se modifica). Contiene además dos transcripciones de prueba, ambas sin valor (ver sección 2).
- `iniciar.ps1`: arranca backend (puerto 8000) y frontend con `CLIPPERAI_DATA_DIR` apuntando a ese entorno. No toca `data/clipperai.db`.
- **Pendiente de ejecutar:** análisis y candidatos con `gaming` y `gaming_exp1`.

**Pasos para la comparación (en el navegador):**
1. Asegurar que no hay otro backend en el puerto 8000 ni otro frontend en el 3000.
2. Ejecutar `data\warzone2_aislado\iniciar.ps1`.
3. Abrir el proyecto "Warzone2 aislado" y la revisión del video.
4. En "Procesar video", elegir `gaming`, **desmarcar "Transcribir también"** y pulsar "Procesar video completo".
5. Cuando termine, elegir `gaming_exp1`, pulsar "Generar candidatos". El análisis ya estará hecho.
6. Comparar ambas generaciones con el filtro de perfil de la revisión.

## 5. Videos largos: recursos para 89 minutos
- **Memoria medida en Warzone2 (89 min):** lectura de audio 327 MB. Pico del proceso de transcripción 1395 MB (medición directa). Con el árbol de procesos del trabajo, el pico fue 1417 MB, con un mínimo de memoria libre del equipo de 2,5 GB.
- El modelo lineal anterior (281 MB + 13,5 MB por minuto) predecía 1483 MB: se confirma con un tercer punto. Sigue siendo una estimación para videos más largos: 3 h unos 2,7 GB, 6 h unos 5,1 GB.
- **Se completa en este equipo.** Pero en Warzone2 el trabajo decodificó muy poco audio (0,3 % de voz), así que **el tiempo de 46 a 50 s no sirve para estimar el tiempo de un video con mucha voz**. Para referencia, Warzone (57 min, 1000 palabras) tardó 291 s.
- **No medido:** análisis de audio y video de 89 min. En Warzone (57 min) tardó 154 s. Está en la ejecución pendiente.
- **Riesgos sin resolver (no se implementó transcripción por bloques):** consumo de memoria proporcional a la duración y pérdida de todo el avance si se interrumpe.

## 6. Pendiente
- Ejecutar el análisis y la comparación `gaming` / `gaming_exp1` en Warzone2.
- Decidir si se aplica el arreglo de repetición a la descripción.
- Decidir el ajuste de idioma y el botón "Volver a transcribir".
- Revisar los criterios de confianza con más videos que tengan voz. El criterio actual dejó pasar un título con un error evidente.
- Una prueba con un video de voz (podcast o entrevista).

## 7. No verificado
- La pantalla en un navegador, y `next build`.
- La tasa de error de palabras de `base`.
