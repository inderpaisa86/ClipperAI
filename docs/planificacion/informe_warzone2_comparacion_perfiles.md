# Informe: Warzone2, análisis y comparación de `gaming` y `gaming_exp1`

**Fecha:** 2026-12-14. Entorno aislado `data/warzone2_aislado/`. Sin transcripción, sin commits, sin cambios en código, scoring ni perfiles. `data/clipperai.db` y `Warzone2.mp4` conservan el mismo SHA-256 antes y después.
Archivos: `resultados/` (JSON de candidatos, logs, ZIP), `revision_visual/` (hojas de 4 fotogramas por candidato).

## 1. Tiempos
| Paso | Tiempo |
|---|---|
| Análisis de audio | 18,3 s |
| Análisis de video | 240,6 s (corre en paralelo con el de audio) |
| Análisis total | 240,6 s (2,7 s por minuto de video) |
| Generación `gaming` | 2,3 s |
| Generación `gaming_exp1` | 2,3 s |
| Exportación (6 originales, 2 verticales) | 16 a 30 s por original, 36 y 71 s por vertical; 245 s en total |
| Paquete ZIP (117,6 MB, 15 entradas) | 4 s |

## 2. Memoria
Pico del árbol de procesos del backend durante el análisis: 250 MB (backend, trabajos y FFmpeg). Memoria libre del equipo: mínimo 3,4 GB, sobre unos 3,9 GB al inicio. El análisis lee en flujo y no crece con la duración.

## 3. Señales y cobertura (0 a 5350 s en ambas)
Audio: 26.750 muestras de energía (200 ms), 971 cambios de intensidad, 1.208 silencios. Video: 5.350 de brillo, 5.349 de movimiento, 1.438 cambios de escena. Sin errores ni advertencias.

## 4. Resultados por perfil
| | `gaming` | `gaming_exp1` |
|---|---|---|
| Propuestos | 10 | 20 |
| Rechazados | 363 | 353 |
| Puntuación | 41,6 a 51,9 (media 46,3) | 39,4 a 51,9 (media 43,9) |
| Niveles | 2 medios, 8 bajos | 2 medios, 18 bajos |
| Distribución por tercio del video | 4 / 3 / 3 | 10 / 6 / 4 |
| Separación mediana entre clips | 390 s | 122 s |

- Los 10 de `gaming` están incluidos en los 20 de `gaming_exp1`. 7 de los 10 mejores de `exp1` son idénticos a los de `gaming`.
- Los puestos 11 a 20 de `exp1` tienen puntuaciones entre 42,8 y 39,4. Entre el puesto 10 (43,0) y el 11 (42,8) no hay salto. Ninguna puntuación llega al nivel "alta".
- `exp1` añade 6 candidatos solo con la familia de audio activa.

## 5. Revisión visual (4 fotogramas por candidato; no es evaluación humana)
Cada candidato se vio en una hoja de 4 fotogramas (10 %, 37 %, 63 % y 90 % del clip). Pueden perderse eventos entre fotogramas.

| Clasificación | `gaming` (10) | `gaming_exp1` (20) |
|---|---|---|
| Combate con bajas visibles | 4 (4:45, 25:22, 34:10, 1:20:00) | 10 |
| Parcial (combate más menú, victoria o saqueo) | 3 | 7 |
| Sin interés publicable | 3 | 3 |

Falsos positivos (están en ambos perfiles, puestos 5, 6 y 9 de `gaming`): menú y selección de clase (1:21:36), vuelo en helicóptero antes del despliegue (18:30) y modo espectador con redespliegue (38:33).
Candidatos parciales: pantalla de victoria o menús tras un combate (47:55, 8:39, 19:36), saqueo con una baja al final (22:37, 36:40), tensión que termina en pantalla negra (32:45), saqueo con compañeros caídos (1:18:36).
Los 10 candidatos añadidos por `exp1` (puestos 7, 8, 10, 13, 14, 16 a 20): 6 con combate claro (0:28 doble baja, 2:02, 1:00:55, 57:40, 6:18, 2:59), 4 parciales, ninguno falso positivo.

## 6. Exportación
Aceptados: `gaming` ids 2, 3, 4; `gaming_exp1` ids 33, 34, 46. 6 originales y 2 verticales, todos completados, más ZIP (117,6 MB, integridad OK, 15 entradas). Con ffprobe, las 8 duraciones coinciden con las de los candidatos (20 a 29 s). Originales 1280×720 H.264/AAC; verticales 1080×1920. Sin subtítulos (no se transcribió). Los títulos son neutros ("Fragmento de 20 s (04:45–05:05)").

## 7. Problemas encontrados
1. Menús, helicóptero y modo espectador puntúan alto (todos en `gaming` puestos 5, 6 y 9). Son transiciones con audio y movimiento fuertes.
2. Ninguna puntuación llega al nivel "alta" y el puesto 10 y el 11 casi empatan: la puntuación no separa lo publicable de lo que no.
3. Los clips terminan o empiezan en pantalla de victoria o menús (3 candidatos).
4. Las listas de rechazados de la API devuelven 16 y 25 elementos, frente a 363 y 353 contados. No se investigó.

## 8. Comparación con el Warzone anterior
| | Warzone (57 min) | Warzone2 (89 min) |
|---|---|---|
| Análisis | 154 s (2,7 s/min) | 240,6 s (2,7 s/min) |
| `gaming` | 10 propuestos, 225 rechazos | 10 propuestos, 363 rechazos |
| `gaming_exp1` | 20 propuestos | 20 propuestos |
| Voz | unas 1.000 palabras | 14 s |

El tiempo de análisis escala linealmente. `gaming` alcanza su tope de 10 en ambos videos y `exp1` el suyo de 20.

## 9. No verificado
Pantalla en navegador, `next build`, y la reproducción completa de los clips (solo 4 fotogramas por clip).
