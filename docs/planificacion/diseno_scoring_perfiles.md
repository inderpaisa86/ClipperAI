# ClipperAI: Diseño del scoring, perfiles y selección de candidatos

**Fecha:** 2026-11-28
**Estado:** Propuesta de diseño. Pendiente de revisión y aprobación. No hay código nuevo en este documento.
**Alcance:** bloque posterior al Hito A (Etapa 1). Cubre el scoring, los perfiles, la generación de candidatos y la trazabilidad. No cubre transcripción, interfaz de revisión ni exportación.
**Documentos base:** `docs/planificacion/plan_definitivo_mvp.md`, `docs/arquitectura.md`, `docs/senales.md`, `docs/decisiones.md` (hasta D-064).

---

## 0. Resumen y datos medidos

El diseño sigue el plan: un puntaje por segundo, calculado como suma ponderada de ocho características normalizadas con percentiles del propio video, más puertas mínimas de actividad. El resultado son candidatos con razón y desglose.

Antes de fijar las reglas, medí las señales que ya existen en el fragmento de Warzone de 5 minutos (`warzone_fragmento_5min.mp4`), analizado con el worker real en una base temporal. Son datos de un solo fragmento. Sirven para dimensionar reglas, no para calibrarlas (decisión D3 del usuario).

| Señal | Medida en el fragmento | Consecuencia para el diseño |
|---|---|---|
| `cambio_escena` | 83 detecciones, 16,6 por minuto. Mediana entre detecciones: 2,0 s. Percentil 90: 4,9 s. El 89 % de las separaciones es ≤ 4 s. | Con la regla de 4 s del plan, las detecciones se encadenan. |
| Episodios con regla de 4 s | 10 episodios. Duración mediana 12,5 s, percentil 90 de 53,4 s, máximo 57 s. Mediana de 5,5 detecciones por episodio. | Un episodio puede ser un tramo entero de movimiento sostenido. Ver sección 2. |
| `movimiento` | Mediana 0,468. Percentil 90: 0,728. Percentil 99: 0,878. El 64 % de los segundos es ≥ 0,35. | Un umbral absoluto no sirve. La versión relativa sí separa: el percentil 90 equivale a 1,56 veces la mediana. |
| `brillo` | Mediana 0,314. Percentil 99: 0,506. | Variación pequeña. Peso bajo, como propone el plan. |
| `energia_audio` (en dB) | Percentiles 10, 50, 90 y 99: −44,8, −29,3, −17,4 y −9,9. | Rango amplio entre segundos. La normalización por video tiene sentido. |
| `silencio` | 52 intervalos. Mediana 1,2 s, máximo 7,4 s. Ocupan el 26,6 % del tiempo. | El umbral del video es −35,0 dB, que es el tope superior del rango permitido. Ver sección 11, riesgo R3. |
| `cambio_intensidad` | 93 eventos. Valor medio 0,69, equivalente a unos 16,7 dB. | Útil como salto de volumen. Su dirección se recupera de `energia_audio`. |

Conclusión principal: el detector de escena tiene un bloqueo de 2 s, y por eso sus detecciones forman cadenas regulares. Con esta señal no se puede separar un corte de un movimiento sostenido solo por el tiempo entre detecciones. El diseño lo resuelve de dos formas: contando episodios por su inicio y marcando los episodios largos como movimiento sostenido (sección 2).

---

## 1. Arquitectura propuesta

### 1.1 Flujo

```
analisis (audio y video, versiones y parámetros ya guardados)
        │  lectura por el servicio de analisis, nunca por tabla
        ▼
  entradas.py      → series por segundo: A(s) dB, M(s), B(s), silencios, episodios de escena
        │
  caracteristicas.py → 8 características por segundo (sección 3), sin normalizar
        │
  normalizacion.py   → percentiles por video (P50 y P99) y f_k(s) entre 0 y 1 (sección 4)
        │
  puntuacion.py      → S(s) = 100 · Σ w_k · f_k(s), suavizada a 5 s; puertas por pico (sección 6)
        │
  candidates/generador.py → picos, expansión, límites, redundancia, controles (sección 8 del plan)
        │
  candidates/ (persistencia) → generación inmutable con sus entradas, pesos y desglose
```

### 1.2 Módulos y reglas del repositorio (AGENTS.md)

| Módulo | Tipo | Depende de |
|---|---|---|
| `modules/scoring/` | Funciones puras, sin base de datos ni disco | Nada del repositorio, salvo las constantes del contrato |
| `perfiles/` | Modelo Pydantic y cargador de JSON | `pydantic` (ya es dependencia de FastAPI) |
| `modules/candidates/` | Servicio, repositorio, trabajo y API | `analisis.service`, `videos.service`, `jobs.service` |

Reglas que se cumplen:
- `scoring` no lee tablas. Recibe series ya cargadas, así puede probarse con datos sintéticos.
- `candidates` no lee las tablas de `analisis`. Pide las series al servicio de análisis (sección 8.1).
- El motor no contiene lógica de un juego. Todo lo específico va en los pesos, las puertas y las palabras del perfil.
- No se añade ninguna dependencia nueva.

### 1.3 Versión del algoritmo

`modules/scoring/puntuacion.py` define `ALGORITMO_VERSION = "1.0.0"`. Se sube cuando cambia cualquier regla de cálculo (no la configuración). Cada generación guarda esta versión (sección 8).

---

## 2. Definición de episodios

### 2.1 Regla del plan

Las detecciones de `cambio_escena` con separación ≤ 4 s forman un episodio. Es la regla del plan. Sobre el fragmento medido produce 10 episodios: la mediana dura 12,5 s y el máximo 57 s. Es decir, la regla une cualquier tramo de movimiento sostenido en un solo episodio.

### 2.2 Regla propuesta

1. **Encadenado.** Igual que el plan: detecciones consecutivas con separación ≤ 4 s forman una cadena.
2. **Cadena corta (≤ 10 s).** Es un episodio de escena. Su **inicio** (el primer segundo de la cadena) vale 1 en la característica `episodios_escena`. El resto de la cadena vale 0. Así una cadena cuenta una sola vez.
3. **Cadena larga (> 10 s).** Se marca como `movimiento_sostenido`. No suma en `episodios_escena`. Su actividad sigue contando en `movimiento_relativo`, que es la señal adecuada para ella.
4. **Registro.** Cada episodio se guarda con inicio, fin, número de detecciones y su tipo (`escena` o `movimiento_sostenido`). Así la decisión es visible.

El límite de 10 s es una hipótesis. El fragmento tiene episodios de 12,5 s de mediana, así que la regla descarta cerca de la mitad de los episodios de este video. Esto se decide con etiquetas humanas, no con este fragmento (sección 11, D-E1).

### 2.3 Lo que no resuelve

Un corte real dentro de un movimiento continuo queda absorbido por la cadena larga. La mejora posible está en la matriz de validación (sección 7.3 de ese documento): comparar el histograma de color entre muestras. Queda fuera de este bloque.

---

## 3. Las ocho características del scoring

Todas se calculan sobre una rejilla de un segundo: el segundo `s` cubre `[s·1000, (s+1)·1000)` ms. Las señales de 200 ms de audio se toman por su máximo dentro del segundo. Las de 1 s de video, por su valor.

Notación: `A(s)` nivel máximo de audio en dB; `M(s)` movimiento; `B(s)` brillo; `med(x, a, b)` mediana de `x` entre los segundos `a` y `b`.

| # | Característica | Definición | Fuente | Activa en este bloque |
|---|---|---|---|---|
| 1 | `contraste_audio` | `max(0, A(s) − med(A, s−45, s+45))`, en dB. | `energia_audio` | Sí |
| 2 | `salto_audio` | `max(0, A(s) − A(s−2))`, en dB. Solo subidas. | `energia_audio` | Sí |
| 3 | `movimiento_relativo` | `M(s) / med(M, s−60, s+60)`. Si la mediana es 0, el valor es 0. | `movimiento` | Sí |
| 4 | `episodios_escena` | 1 si el segundo `s` es el inicio de un episodio de escena (sección 2.2). Si no, 0. | `cambio_escena` | Sí |
| 5 | `cambio_brillo` | `|B(s) − B(s−1)|`. | `brillo` | Sí |
| 6 | `contraste_tras_silencio` | Si existe un silencio de al menos 1,5 s que termina en un segundo `e` con `e ≤ s ≤ e+3`, vale `contraste_audio(s)`. Si no, 0. | `silencio` + `energia_audio` | Sí |
| 7 | `densidad_habla` | Palabras por segundo, suavizadas con 5 s. | Transcripción | **No** (hito C) |
| 8 | `palabras_clave` | Coincidencias con la lista del perfil en el segundo, sin mayúsculas ni tildes. | Transcripción | **No** (hito C) |

**Efecto de las características inactivas.** Sin transcripción, las características 7 y 8 no tienen datos. Los pesos se renormalizan sobre las seis activas. La generación registra cuáles estaban activas, para que nadie crea que el puntaje incluye habla.

**Los silencios usan el umbral del video.** Desde el Hito A, el umbral de cada análisis está en `metricas_json.umbral_silencio_db`. La característica 6 lo usa a través de los intervalos `silencio` ya calculados, así que no recalcula nada.

---

## 4. Normalización

Cada característica continua `x_k(s)` se lleva a `[0, 1]` con los percentiles del propio video:

```
f_k(s) = clip( (x_k(s) − P50_k) / (P99_k − P50_k), 0, 1 )
```

- `P50_k` y `P99_k` se calculan sobre todos los segundos del video, después de quitar los valores no definidos (por ejemplo, el primer segundo de `A(s−2)`).
- **Caso degenerado.** Si `P99_k − P50_k < 1e−6`, la característica no varía en el video. Se fija `f_k = 0` y la generación lo registra en `advertencias`. Así un video sin variación de brillo no genera ruido.
- Las características binarias (`episodios_escena`) no se normalizan. Valen 0 o 1.
- `contraste_tras_silencio` toma la normalización de `contraste_audio`.
- Los percentiles usados se guardan en la generación (`normalizacion_json`). Así cada puntaje se puede reconstruir sin repetir el cálculo.

**Limitación que se acepta.** Con percentiles por video, cualquier video tiene segundos con puntuación alta. Por eso existen las puertas absolutas (sección 6). Sin ellas, el sistema forzaría candidatos.

---

## 5. Pesos iniciales

Los pesos del plan se mantienen tal cual. Son hipótesis sin calibrar (riesgo R3 del plan).

| Característica | `gaming` (peso) | `automatico` (peso) | `gaming` activo sin transcripción | `automatico` activo sin transcripción |
|---|---|---|---|---|
| `contraste_audio` | 0,28 | 0,20 | 0,373 | 0,364 |
| `salto_audio` | 0,12 | 0,05 | 0,160 | 0,091 |
| `movimiento_relativo` | 0,18 | 0,05 | 0,240 | 0,091 |
| `episodios_escena` | 0,07 | 0,10 | 0,093 | 0,182 |
| `cambio_brillo` | 0,05 | 0,05 | 0,067 | 0,091 |
| `contraste_tras_silencio` | 0,05 | 0,10 | 0,067 | 0,182 |
| `densidad_habla` | 0,12 | 0,30 | — | — |
| `palabras_clave` | 0,13 | 0,15 | — | — |
| **Suma** | **1,00** | **1,00** | **1,00** | **1,00** |

Los pesos efectivos de la última columna de cada perfil son `w_k / Σ(w de las activas)`.

**Hallazgo de diseño.** Sin transcripción, `automatico` y `gaming` difieren solo en dos características: `episodios_escena` y `contraste_tras_silencio` pesan más en `automatico`. Por eso el perfil `automatico` no se distingue de `gaming` en este bloque. Propongo aceptarlo y aclararlo en la descripción del perfil, en lugar de inventar pesos. Ver sección 11, D-E2.

**Puntuación.** Para cada segundo: `S(s) = 100 · Σ w_k,efectivo · f_k(s)`. Se suaviza con media móvil de 5 s. La puntuación de un candidato es la media de `S` dentro de su intervalo. La contribución de cada característica al candidato es `100 · w_k,efectivo · media(f_k)` dentro del intervalo. La suma de las contribuciones da la puntuación, así el desglose es exacto y no aproximado.

---

## 6. Puertas mínimas de actividad

Una puerta es una condición absoluta que debe cumplir un candidato. Sirven para que el sistema no fuerce clips cuando el contenido no tiene momentos.

Corrección al plan. En el plan, la condición de actividad es "audio **o** movimiento". Dos problemas:

- Con `automatico` el umbral de movimiento vale 0, así que la condición siempre se cumple y la puerta de audio queda vacía.
- Con la condición "o", un pico de movimiento basta por sí solo. Eso contradice el requisito de que el movimiento no domine la selección.

Propongo una **regla de diversidad**:

- Hay tres familias de señal: **audio** (`contraste_audio` en el pico), **movimiento** (`movimiento_relativo` en el pico) y **escena** (un episodio de escena en el pico, sección 2.2).
- Un pico debe superar el umbral de **al menos dos familias** de las activas en el perfil.
- La familia **audio** siempre está activa: `contraste_audio_minimo_db` no puede ser `null`.
- La familia **movimiento** está activa si `movimiento_relativo_minimo` no es `null`.
- La familia **escena** está activa si `pesos.episodios_escena` es mayor que 0.
- Un perfil necesita al menos dos familias activas. Si no, es inválido. Así `automatico` (movimiento `null`, escena con peso 0,10) cumple la regla con audio y escena.

Puertas adicionales (se cumplen siempre):

1. `A(pico) ≥ nivel_audio_minimo_dbfs`. Descarta silencios, menús y pistas en cero.
2. Fracción de silencio dentro del candidato ≤ `fraccion_silencio_maxima`.

Un pico que no cumple una puerta no es candidato. Se guarda en la generación con su motivo (`descartado_por`), para poder revisarlo.

---

## 7. Diseño de perfiles JSON

### 7.1 Esquema (`schema_version: 1`)

Campos del plan (sección 6.2), con estas precisiones:

- Validación con Pydantic `extra="forbid"`. Un campo desconocido es un error.
- `puertas.contraste_audio_minimo_db` y `puertas.movimiento_relativo_minimo` admiten `null`. Al menos uno debe tener valor (sección 6).
- `pesos` admite solo las claves de la sección 3. Un peso negativo o una clave desconocida es un error.
- `config_hash` = SHA-256 del JSON canónico (claves ordenadas, sin espacios), igual que `parametros_hash` de la Etapa 1.
- `version` sube cuando cambia cualquier valor. `config_hash` identifica el contenido exacto.

### 7.2 Carga

- Se cargan y validan todos los archivos de `backend/app/perfiles/` al arrancar. Un perfil inválido impide arrancar con un mensaje que nombra el archivo y el campo.
- Un perfil válido se identifica por `id`. Debe coincidir con el nombre del archivo.
- La API lista solo los perfiles válidos.

### 7.3 Valores iniciales

Los de `plan_definitivo_mvp.md`, sección 6.3. Duración objetivo de `gaming`: 30 s, entre 15 y 45 s. Duración de `automatico`: 45 s, entre 20 y 75 s. Ambos están documentados como hipótesis.

El perfil `gaming` no contiene palabras ni reglas de Warzone. Sus palabras clave (`clutch`, `eliminado`, `qué locura`) son genéricas, y son ejemplos que el usuario puede reemplazar.

---

---

## 8. Persistencia y trazabilidad

### 8.1 Lectura de entradas

`candidates` no lee las tablas de `analisis`. Necesita una función nueva en `modules/analisis/service.py`, de uso interno, parecida a `serie_senales`:

`entradas_para_scoring(conexion, video_id) -> EntradasScoring`

Devuelve, para `audio` y `video`:
- `analisis_id`, `version_analizador`, `parametros_hash`, `estado`.
- `umbral_silencio_db` tomado de `metricas_json` (audio).
- Las señales de los tipos necesarios, ordenadas por `inicio_ms`.
- `entradas_digest`: SHA-256 del listado ordenado de `(analizador, tipo, inicio_ms, fin_ms, valor, confianza)`.

Si un análisis requerido no está `completado`, la función lanza un error con el nombre del análisis que falta. No devuelve datos parciales.

La función no se expone en la API. Sigue el patrón de `serie_senales`, que ya es interna.

### 8.2 Generación de candidatos

Sobre la curva `S(s)` de la sección 5, ya suavizada:

1. **Picos.** Máximos locales de `S` separados al menos 10 s, con `S ≥ umbral_minimo`.
2. **Puertas.** Se aplica la regla de diversidad y las puertas de audio y silencio (sección 6). Los picos descartados quedan registrados con su motivo.
3. **Expansión.** Desde el pico, el candidato crece mientras `S(s)` siga sobre el 50 % de la altura del pico. Después se añade `antes_s` y `despues_s` del perfil.
4. **Duración.** Se ajusta a `[minima_s, maxima_s]`. Si el evento es más largo, se recorta alrededor del pico. Si es más corto, se amplía con contexto.
5. **Límites naturales.** El inicio retrocede hasta 3 s hacia el silencio o la pausa más cercana. Con transcripción, también hacia el inicio de frase (hito C). El final avanza hasta una pausa o final de frase, sin cortar una palabra. La duración final nunca sale del rango del perfil.
6. **Redundancia.** Se ordenan por puntuación. Un candidato se descarta si se solapa más del 30 % con uno de mayor puntuación, o si está a menos de `separacion_minima_s` de uno ya elegido.
7. **Selección.** Hasta `maximo_candidatos`, por puntuación. Desempate por menor `inicio_ms`. Si hay menos candidatos válidos, se devuelven menos. No se fuerza el número.
8. **Niveles.** `alta` si la puntuación es ≥ 70, `media` si es ≥ 50, `baja` si es ≥ `umbral_minimo`. La interfaz muestra `alta` y `media` por defecto.
9. **Controles de publicabilidad.** Se registran sin descartar: duración en rango, inicio y fin en pausa, silencio excesivo, existencia de audio y de transcripción. Un control fallido es una advertencia, no una exclusión.

La razón de selección sale de las contribuciones más altas del desglose, con una plantilla de texto. Por ejemplo: "contraste de audio alto; movimiento 2 veces la mediana; episodio de escena al inicio".

Ninguna de estas reglas es una evaluación editorial. Un candidato de nivel `alta` solo indica actividad audiovisual fuerte. Debe revisarse antes de considerarlo publicable.

### 8.3 Tablas y archivos

Migración nueva. El plan la nombraba `0008_candidatos`. Propongo `0007_candidatos`, porque la transcripción llegará después. Así la numeración sigue el orden de implementación. Es una decisión pendiente (D-E4).

**`generaciones`** (una fila por ejecución, inmutable):

| Campo | Contenido |
|---|---|
| `id`, `video_id`, `trabajo_id`, `creado`, `estado` | Identificación. |
| `perfil_id`, `perfil_version`, `config_hash`, `config_json` | Perfil usado, completo. |
| `algoritmo_version` | `ALGORITMO_VERSION` del código que calculó la generación. |
| `analisis_audio_id`, `version_audio`, `parametros_hash_audio` | Procedencia del audio. |
| `analisis_video_id`, `version_video`, `parametros_hash_video` | Procedencia del video. |
| `entradas_digest` | Huella de las señales usadas. |
| `caracteristicas_activas_json` | Las características que sí tenían datos. |
| `pesos_efectivos_json` | Pesos después de renormalizar. |
| `normalizacion_json` | P50 y P99 usados por cada característica, y las advertencias de caso degenerado. |
| `archivo_caracteristicas` | Ruta relativa a `data/`: `work/<video_id>/scoring/<generacion_id>.json`. |
| `archivo_sha256` | Huella del archivo, para detectar cambios. |

**`candidatos`** (filas que pertenecen a una generación):

| Campo | Contenido |
|---|---|
| `id`, `generacion_id`, `video_id` | Identificación. |
| `inicio_ms`, `fin_ms` | Límites propuestos. |
| `inicio_ajustado_ms`, `fin_ajustado_ms` | Límites ajustados por el usuario (nulos si no los tocó). |
| `puntuacion`, `nivel` | Puntuación de 0 a 100, y `alta`, `media` o `baja`. |
| `razon`, `desglose_json` | Razón y contribución de cada característica. La suma del desglose es la puntuación. |
| `eventos_json` | Hasta 20 señales del intervalo, con tipo, tiempo y valor. |
| `controles_json`, `advertencias_json` | Controles de publicabilidad y advertencias. |
| `estado_revision`, `revisado_en` | `pendiente`, `aceptado` o `descartado`. |
| `titulo_sugerido`, `descripcion_sugerida`, `titulo`, `descripcion` | Textos sugeridos y editados. |

**Archivo de características** (`data/work/<video_id>/scoring/<generacion_id>.json`). Guarda las ocho series por segundo ya normalizadas, con las series sin normalizar. Para una hora son unas 3 600 filas por característica, del orden de cientos de kilobytes. Se escribe en `*.tmp` y se renombra con `os.replace`, como el resto del proyecto. Su huella queda en `archivo_sha256`.

El archivo es necesario porque `reservar_para_trabajo` borra las señales cuando cambia la versión del analizador (sección 8.4). Sin ese archivo, una generación anterior no podría reconstruirse.

### 8.4 Historial cuando un análisis se repite

Comportamiento actual del código, verificado en `analisis/service.py`:

| Caso | Qué pasa hoy | Riesgo para el scoring |
|---|---|---|
| Completado con la misma versión | `sin_cambios`. No se vuelve a analizar. | **Riesgo R1.** No compara `parametros_hash`. Si el código cambia sin subir la versión, el resultado viejo se mantiene sin aviso. |
| Versión distinta | Se borran señales y fotogramas, y se reanaliza. | Las generaciones anteriores pierden sus entradas. Se conservan por el archivo de características. |
| Cancelado | Se borran las señales parciales (D-057). | Igual que el caso anterior. Las generaciones no se ven afectadas. |
| Fallido | Se conservan los segmentos confirmados. El análisis se reintenta. | Sin efecto sobre generaciones ya creadas. |

Reglas propuestas para el scoring:
- Las generaciones **nunca se borran** por reanalizar. Solo las borra el borrado del video.
- Antes de mostrar una generación, se compara `entradas_digest` con el digest actual. Si no coincide, la generación aparece como `entradas_cambiadas`. Sigue siendo reproducible desde su archivo.
- Las decisiones de revisión (`estado_revision`) viven en la generación. Una nueva generación empieza sin decisiones. Las decisiones anteriores se conservan y se pueden consultar.

---

## 9. Compatibilidad con el código actual

| Elemento | Cambio | Impacto |
|---|---|---|
| `plugins/contrato.py` | Ninguno. | Los analizadores no cambian. |
| `modules/audio/`, `modules/vision/` | Ninguno en este bloque. | Sus resultados y versiones (`1.0.0`) siguen igual. |
| `modules/analisis/service.py` | Una función interna nueva (`entradas_para_scoring`). | La respuesta de la API no cambia. `test_analisis_api` lo verifica con el conjunto exacto de claves. |
| `modules/analisis/service.py`, `_iniciar_uno` | Propuesta opcional para R1: comparar `parametros_hash` además de la versión. Requiere autorización. | Cambia el comportamiento de `POST /analisis` solo si el hash difiere. |
| `db/migraciones/` | Migración aditiva `0007_candidatos`: dos tablas nuevas, sin alterar `analisis`. | Compatible con las filas existentes. |
| `jobs/` | Ninguno en el núcleo. Un tipo de trabajo nuevo `generar_candidatos`, registrado en `composicion.py`. | Igual que el análisis de audio y video. |
| `modules/videos/service.py` | `eliminar` debe llamar a un paso nuevo de `candidates` para comprobar trabajos activos y borrar los archivos de características. | Modifica el borrado de videos. Requiere cuidado con la prueba `test_videos_eliminacion_y_seleccion`. |
| `frontend/src/lib/proxy/destinos.ts` | Se agregan rutas en el bloque de la interfaz, no en este. | Ninguno en este bloque. |
| `data/clipperai.db` (viva) | Versión 4. Al arrancar se aplican 0005 y 0006 (ya probado en copia). La 0007 se aplicará después. | Respaldo previo obligatorio, como en el Hito A. |

Dependencias nuevas: ninguna.

---

## 10. Pruebas

Las pruebas comprueban reglas y comportamiento. No comprueban calidad editorial: ninguna de ellas dice que un clip sea publicable.

### 10.1 Pruebas sintéticas (funciones puras)

| Área | Caso | Resultado esperado |
|---|---|---|
| Episodios | Cuatro detecciones separadas 2 s | Un episodio. Solo su inicio vale 1 en `episodios_escena`. |
| Episodios | Detecciones durante 12 s seguidos | Episodio `movimiento_sostenido`. Vale 0 en `episodios_escena`. |
| Episodios | Dos detecciones separadas 5 s | Dos episodios. |
| Normalización | Serie lineal entre P50 y P99 | Valores entre 0 y 1, con los extremos en 0 y 1. |
| Normalización | Serie constante (P99 = P50) | `f = 0` y una advertencia `caso_degenerado`. |
| Pesos | Renormalización sin transcripción | Los pesos efectivos suman 1 y `densidad_habla` y `palabras_clave` valen 0. |
| Desglose | Cualquier candidato | La suma de contribuciones iguala la puntuación (tolerancia 1e-9). |
| Puertas | Pico solo de movimiento alto, audio plano | No es candidato. |
| Puertas | Pico de audio y escena | Pasa la regla de diversidad. |
| Puertas | Pico con nivel de audio bajo el mínimo | Descartado con motivo `nivel_audio`. |
| Redundancia | Dos picos separados 5 s | Un solo candidato. |
| Redundancia | Dos candidatos con solape del 40 % | Se conserva el de mayor puntuación. |
| Sin momentos | Serie plana en todas las características | Cero candidatos. No se fuerza ninguno. |
| Actividad sostenida | 60 s de movimiento continuo con audio constante | Como mucho un candidato en ese tramo. |
| Movimiento | Movimiento máximo durante todo el video, audio bajo | Cero candidatos. |
| Límites | Pico al inicio del video | `inicio_ms ≥ 0`, y el candidato no sale del video. |
| Límites | Pico al final del video | `fin_ms ≤ duración`. |

### 10.2 Pruebas de perfiles JSON

- `gaming` y `automatico` se cargan y validan.
- Campo desconocido, peso negativo, clave de peso no reconocida, duración inconsistente y `id` distinto del nombre del archivo: error con el archivo y el campo.
- Solo una familia activa: error.
- `contraste_audio_minimo_db` en `null`: error.

### 10.3 Pruebas de reproducibilidad

- El mismo JSON con las claves en otro orden produce el mismo `config_hash`.
- Un cambio de un valor produce otro `config_hash`.
- Dos ejecuciones con las mismas entradas producen los mismos candidatos, en el mismo orden y con las mismas puntuaciones.
- `entradas_digest` cambia si cambia una sola señal.
- Tras una reejecución que cambia la versión de un analizador, la generación anterior sigue leyéndose desde su archivo de características, con la misma huella.

### 10.4 Integración con el fragmento de 5 minutos

Entrada: los análisis de audio y video ya completados en la base temporal (sección 0).

Se comprueba:
- La generación se crea y su estado final es `completado`.
- Todos los candidatos cumplen `0 ≤ inicio < fin ≤ duración` y su duración está en el rango del perfil.
- El número de candidatos no supera `maximo_candidatos`.
- Dos ejecuciones dan el mismo resultado.
- El archivo de características existe y su huella coincide con `archivo_sha256`.
- El original no cambia (tamaño, fecha y SHA-256).

No se comprueba que los candidatos sean buenos. Eso lo decide la revisión humana del usuario.

### 10.5 Migración

- `0007_candidatos` se aplica sobre una copia de la base en versión 6 con datos. Los conteos previos no cambian.
- La migración se puede repetir sin efecto.

---

## 11. Riesgos y decisiones pendientes

### 11.1 Riesgos

| # | Riesgo | Efecto | Propuesta de mitigación |
|---|---|---|---|
| R1 | Un análisis completado con la misma versión no se vuelve a ejecutar, aunque sus parámetros hayan cambiado. | Un cambio de código sin subir la versión deja resultados obsoletos sin aviso. | Comparar `parametros_hash` en `_iniciar_uno`. Requiere autorización (D-E6). |
| R2 | El límite de 10 s para episodios de escena es una hipótesis. | Puede descartar episodios de escena reales de más de 10 s. | Decidir con etiquetas humanas. Mientras tanto, el episodio sigue visible con su tipo (D-E1). |
| R3 | En el fragmento, el umbral de silencio llega al tope de −35 dB y el silencio ocupa el 26,6 % del tiempo. | Silencios de contenido normal se marcan como silencio. Afecta a `contraste_tras_silencio` y a la puerta de silencio. | Revisar `UMBRAL_MAXIMO_DB` con más videos. Cambiarlo implica cambiar el analizador y, por tanto, su versión (D-E7). |
| R4 | Sin transcripción, `automatico` y `gaming` casi no se distinguen. | El perfil `automatico` no aporta una diferencia real hasta el hito C. | Aceptarlo y dejarlo documentado (D-E2). |
| R5 | Los percentiles por video amplifican el ruido en videos casi planos. | Candidatos falsos en videos sin actividad. | Caso degenerado, puertas absolutas y revisión humana. |
| R6 | La señal de escena no separa un corte de un movimiento sostenido. | Algunos episodios de movimiento se toman por cortes. | Regla de episodios largos (sección 2). Mejora posterior con histograma de color, fuera de este bloque. |
| R7 | Los pesos y umbrales son hipótesis. Nada demuestra que los clips resultantes sean publicables. | El sistema puede proponer candidatos flojos. | Revisión humana obligatoria, registro de decisiones y calibración posterior con uso real (criterio A9 del plan). |
| R8 | El análisis de una hora completa no se ha medido. | El scoring en memoria (unas 3 600 filas por característica) es pequeño, pero el tiempo total no se conoce. | Medir con el video completo cuando se disponga de la ruta (ver D-E8). |
| R9 | Borrar un video debe eliminar también los archivos de características. | Archivos huérfanos si no se hace. | Paso nuevo en `videos.eliminar`, con la misma política que las miniaturas (sección 9). |

### 11.2 Decisiones pendientes

| # | Decisión | Propuesta |
|---|---|---|
| D-E1 | Límite de 10 s para episodios de escena (sección 2.2). | Aprobar 10 s como hipótesis. Calibrar con etiquetas. |
| D-E2 | `automatico` y `gaming` sin transcripción. | Aceptar que son casi iguales hasta el hito C. Documentarlo en la descripción de `automatico`. |
| D-E3 | Regla de diversidad (dos familias) en lugar de la condición "audio o movimiento" del plan (sección 6). | Aprobar. Es un cambio del plan. |
| D-E4 | Número de migración: `0007_candidatos` en lugar de `0008`. | Aprobar. La transcripción tomará `0008`. |
| D-E5 | Guardar un archivo de características por generación, además de la huella. | Aprobar. Sin él, las generaciones no sobreviven a un reanálisis. |
| D-E6 | Comparar `parametros_hash` al decidir si reanalizar (R1). | Autorizar el cambio pequeño en `_iniciar_uno` y sus pruebas, o aceptar el riesgo por ahora. |
| D-E7 | Subir la versión de los analizadores. | No subirla ahora. Subirla solo si cambia la lógica de un analizador, porque invalida los análisis existentes. |
| D-E8 | Ruta de `Warzone.mp4` (56,9 min). | Necesaria para medir el caso de una hora. Hasta tenerla, las pruebas usan el fragmento de 5 minutos. |

### 11.3 Orden de implementación propuesto (tras aprobar)

1. `entradas_para_scoring` en el servicio de análisis, con pruebas.
2. Funciones puras de `scoring`: características, normalización, puntuación, puertas. Con pruebas sintéticas de la sección 10.1.
3. Perfiles: modelo, cargador y los dos JSON. Con pruebas de la sección 10.2.
4. Migración `0007_candidatos` y repositorio, con pruebas de la sección 10.5.
5. Generador de candidatos y textos por plantilla, con pruebas de la sección 10.1.
6. Servicio, trabajo `generar_candidatos`, API y registro en `composicion.py`.
7. Integración con el fragmento (sección 10.4).

Me detendré después de cada paso que tenga pruebas para mostrarte los resultados. No empiezo transcripción, exportación ni interfaz en este bloque.
