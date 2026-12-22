# Análisis de contexto visual (D-103): informe

**Fecha:** 2026-12-22. **Sin commits, sin dependencias ni modelos nuevos.** El scoring, los detectores y los perfiles no cambiaron: `git status` no muestra cambios en `scoring`, `perfiles`, `vision`, `audio`, `candidates` ni `plugins`.

## Qué puede hacer ahora el usuario

1. Pulsar "Analizar contexto visual" en el editor o en el detalle de un clip de la biblioteca. El análisis corre en la cola de trabajos y la pantalla sigue respondiendo.
2. Ver en cada tarjeta de la biblioteca el contexto predominante, el porcentaje de gameplay y las advertencias (⚠) y sugerencias (✂) que haya.
3. Ver en el editor una banda de colores bajo la línea de tiempo: verde gameplay, naranja menú, amarillo resultados, cian transición, negro pantalla negra. El rayado indica confianza baja.
4. Aplicar o ignorar las sugerencias de recorte por contexto en la lista de sugerencias que ya tenía el editor. Nada se guarda hasta pulsar Guardar.

## Archivos

**Creados**
- `backend/app/db/migraciones/0015_contexto_visual.sql`
- `backend/app/modules/contexto_visual/`:
  - `parametros.py`
  - `muestreo.py`
  - `clasificador.py`
  - `relacion.py`
  - `repository.py`
  - `service.py`
  - `tarea.py`
  - `router.py`
- `backend/tests/test_contexto_visual.py`
- `frontend/src/lib/api/contexto.ts`
- `frontend/src/components/contexto/BandaContexto.tsx`
- `frontend/src/components/contexto/EstadoContextoVideo.tsx`

**Modificados**
- `composicion.py` (registra el tipo de trabajo) y `main.py` (registra el router).
- `videos/service.py`: no deja borrar un video mientras se analiza.
- `ajustes/sugerencias.py`: suma las sugerencias de contexto y quita la limitación "menús por minimapa".
- `biblioteca/service.py`: añade el resumen de contexto a cada clip.
- 9 archivos de pruebas: la versión esperada del esquema pasa de 14 a 15. Era una expectativa obsoleta, no una regresión.
- Frontend: `EditorClip.tsx`, `TarjetaClip.tsx`, `DetalleClip.tsx`, `lib/api/ajustes.ts`, `lib/api/biblioteca.ts`, `proxy/destinos.ts` (3 rutas) y `globals.css`.
- `docs/decisiones.md`: la decisión D-103.

## Arquitectura

- **Muestreo:** 1 imagen por segundo a 320 px, leída por bloques de 5 minutos con la captura por tubería que ya usa la visión. Nunca hay más de una imagen en memoria y no se escriben archivos.
- **Clasificador:** reglas en una función pura. Convierte las medidas en intervalos con categoría, confianza, una marca de incertidumbre, las señales que lo justifican y la versión.
- **Relación con candidatos:** otra función pura. Para los límites vigentes de cada clip calcula la composición, el contexto predominante, las advertencias y las sugerencias.
- **Persistencia en una tabla nueva (`contextos_visuales`, migración 0015):**
  - **Por qué no se reutilizó `analisis`/`senales`:** su lista de tipos de señal es cerrada y la usan los candidatos y el proxy, así que cambiarla habría tocado el scoring.
  - **Qué guarda:** las medidas por muestra. Si cambia el clasificador, se reclasifica al leer, sin volver a abrir el video.
- **Lectura:** la biblioteca y el editor leen lo guardado; abrirlos no analiza nada.

## Categorías y señales

**Señales:** densidad de bordes en las 4 esquinas y en el centro, brillo, contraste y movimiento.

**Esquina del HUD:** se elige la que muestra HUD en más muestras. En los dos videos fue la superior izquierda, donde está el minimapa.

**Video sin HUD:** si no hay HUD persistente con movimiento de juego (por ejemplo, un podcast), solo se clasifica el negro y todo lo demás queda como desconocido.

| Categoría | Regla | Confianza |
|---|---|---|
| Pantalla negra | brillo < 0,05 y contraste < 0,04 | alta |
| Gameplay | HUD ≥ 0,18 | alta si ≥ 0,22 |
| Menú | sin HUD y casi fijo durante 4 s o más; o interfaz en la esquina sin minimapa durante 5 s o más | alta / media |
| Resultados o repetición final | sin HUD, oscuro, 3 s o más | media si termina en negro; si no, baja |
| Transporte o vista aérea | sin HUD, claro, con detalle central | baja |
| Cinemática o transición | sin HUD durante 6 s o más | baja |
| Desconocido | todo lo demás, incluidas las pérdidas breves del HUD | baja |

**No reconocidos:** espectador y redespliegue, porque conservan el HUD y cuentan como gameplay. El helicóptero no se distingue como tal: aparece como transporte.

## Resultados con videos REALES (copias aisladas; los videos solo se leyeron)

| Video | Duración | Tiempo | Pico de memoria | Gameplay | Candidatos con advertencia | Con sugerencia | Datos de candidatos sin cambios |
|---|---|---|---|---|---|---|---|
| Warzone2 | 89 min | 304 s | 77 MB | 83 % | 10 de 30 | 6 | Sí |
| Warzone | 57 min | 190 s | 76 MB | 80 % | 16 de 30 | 8 | Sí |

- **Tiempo de proceso:** unos 3,4 s por minuto de video. El pico de memoria de Python fue de 2,5 MB.
- **Warzone2:** las advertencias coinciden con los falsos positivos que el diagnóstico del 14-12 había visto a ojo:
  - **#45:** menú al inicio. Sugiere empezar en 19:45, que es el "+9 s" que había recomendado el diagnóstico.
  - **#41:** victoria al final. Sugiere terminar en 08:58.
  - **#30:** el clip entero es menú.
  - **#32:** helicóptero.
  - **#42:** negro y "Conectando" al final.
  - **#38:** resultados.
  - **#35:** el espectador no se detecta, como se esperaba.
- **Warzone:** cruzado con los 30 fragmentos de la evaluación humana (`cruce_evaluacion_humana.csv`).
  - **Aciertos:**
    - Los fragmentos de menú, carga o lobby (M06, M09, M15, M25, M26) y las pantallas posteriores a la partida (M24) salen entre un 86 % y un 100 % como no gameplay.
    - Ningún fragmento de juego sin acción tuvo un menú falso.
  - **Fallos:**
    - **M27 y M19:** son repeticiones de la baja final que el evaluador marcó como interesantes, y salen como "resultados". Por eso esa categoría se llama "resultados o repetición final" y sus sugerencias tienen siempre confianza baja, con un aviso.
    - **M11:** combate en una nave industrial, sale un 42 % como transporte, con confianza baja y sin sugerencia.

## Pruebas

**Sintéticas** (`test_contexto_visual.py`, 18 pasan):
- Clasificación y límites exactos.
- Confianza e incertidumbre.
- Video sin HUD.
- Recortes que respetan la zona protegida, incluido el recorte parcial.
- Medidas sobre imágenes generadas.
- Video FFmpeg sintético (negro, menú y "gameplay" con una cuadrícula como HUD) pasando por el trabajo real, la persistencia y la API.
- Que no se crea un segundo análisis activo.
- Reclasificación al cambiar de versión.
- Que el candidato y sus ajustes no cambian.
- Que un ajuste manual no se sobrescribe.
- Errores 404 y 401.

**Suite completa del backend:** 790 pasan, 2 omitidas, 0 fallan (`logs/suite_backend.txt`).

**Frontend:** `tsc`, ESLint y `next build` sin errores (`logs/next_build.txt`).

**Interfaz** (`validar_interfaz.mjs`, Chrome headless con ratón y teclado reales, sobre la copia de Warzone2): **13 de 13**.
- **Biblioteca:** la tarjeta coincide con el backend.
- **Detalle:** sección de contexto con la banda, la advertencia y la sugerencia.
- **Editor:**
  - La banda aparece con su leyenda.
  - La sugerencia de contexto sale primero, con su confianza.
  - Al aplicarla, el borrador pasa a 19:45 y el backend no cambia.
  - Al ignorarla (recargar sin guardar), el inicio vuelve al original.
- **Análisis desde la interfaz:** muestra el avance y la pantalla sigue respondiendo. Al cancelarlo, el resultado anterior sigue disponible.
- **Errores:** 0 excepciones. Los 404 son miniaturas que faltaban en mi copia de prueba (copié mal la carpeta `work`) y el `favicon.ico`.
- **Capturas:** no hay. Quedan para ti.

## Limitaciones conocidas

- **Umbrales:** salen de un solo juego (Warzone, 720p, interfaz en español). Con otro juego o con el HUD oculto, el resultado será sobre todo desconocido.
- **Victoria o repetición:** la pantalla de victoria y la repetición de la baja final no se distinguen.
- **No reconocidos:** espectador y redespliegue. El helicóptero solo aparece como transporte, con confianza baja.
- **Análisis completo:** siempre se analiza el video entero, unos 5 minutos para 89 minutos de video.
- **Contenido sin HUD:** no se probó con un video real sin HUD, como un podcast, porque no hay ninguno en el proyecto. Solo se probó con casos sintéticos.

## Estado

- **Implementado y verificado:**
  - Análisis, persistencia, API, advertencias y sugerencias.
  - Integración en la biblioteca, el detalle y el editor.
  - Aplicar o ignorar las sugerencias, y protección de los límites.
  - Pruebas con los dos videos reales.
- **No verificado:**
  - Videos reales que no sean de juego.
  - Videos de varias horas. Solo se probaron 57 y 89 minutos; por diseño, el consumo de memoria no crece con la duración.
  - Revisión visual de la banda: no hay capturas.
- **Pendiente:**
  - Ajustar los umbrales con más juegos.
  - Distinguir la repetición final de la victoria.
  - Detectar el espectador.
