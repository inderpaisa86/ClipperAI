# ClipperAI: rediseño del Inicio como dashboard

**Fecha:** 2026-11-29
**Estado:** implementado. Typecheck, lint y build pasan. La lógica de cálculo tiene pruebas. La página se abrió en el navegador y se comprobaron su estructura, sus enlaces y que no hay errores de consola. **Las cifras no se pudieron leer en pantalla** y el diseño visual no se verificó; ver sección 4.
**Commits:** ninguno.

## 1. Qué cambió

- **`/` (Inicio)** pasa de una bienvenida a un dashboard:
  - Encabezado de navegación (sin cambios en la cabecera: Inicio y Proyectos activos; Análisis y Exportación siguen deshabilitados con "Próximamente" porque no tienen pantalla).
  - Hero con el título y la descripción pedidos, y dos botones: "Nuevo análisis" y "Ver proyectos". Ambos llevan a `/proyectos`, que es donde se crea un proyecto e se importa el video. No hay un flujo de análisis separado.
  - Resumen de actividad con cuatro tarjetas: Proyectos, Videos analizados, Candidatos encontrados y Clips exportados.
  - Flujo de trabajo con cuatro pasos. Solo enlazan los que tienen pantalla.
  - Actividad reciente: los cinco proyectos más recientes, con nombre, fecha, estado del análisis, videos, candidatos y acceso directo "Continuar". Si no hay proyectos, un estado vacío con el botón "Crear el primer proyecto".
  - El estado del sistema existente (`EstadoBackend`) se conserva al final.
- **`/proyectos`** no cambia. Sigue creando, listando y abriendo proyectos.
- **Rutas, backend, base de datos, migraciones, scoring y revisión** no se tocaron.

## 2. Datos y cómo se obtienen

No hay un endpoint de resumen. `cargarResumenInicio` usa solo endpoints existentes:
- `GET /proyectos` para la lista.
- `GET /videos?proyecto_id=` por proyecto.
- `GET /videos/{id}/analisis` y `GET /videos/{id}/generaciones` por video, en paralelo.

Reglas de cálculo (`lib/inicio/resumen.ts`):
- **Videos analizados:** el video tiene audio y video con estado `completado`.
- **Candidatos encontrados:** suma de `candidatos_propuestos` de la última generación de cada perfil de cada video. Así no se cuentan dos veces las generaciones que se reemplazan.
- **Estado de un proyecto:** sin videos, analizado (todos), análisis pendiente (alguno no), o sin datos (alguna consulta falló).
- **Si una consulta falla,** la cifra no se inventa: aparece "No disponible" o un aviso de que las cifras pueden estar incompletas. Sin datos no equivale a cero.
- **Clips exportados:** no hay backend de exportación. Se muestra "—" con la nota "La exportación todavía no está disponible". No hay cifra inventada.

Con los datos actuales de la copia de validación, el resultado esperado es: 1 proyecto, 1 de 1 video analizado y 17 candidatos (10 de gaming y 7 de automático). Esto se comprobó consultando la API, no leyendo la pantalla.

## 3. Archivos

- `frontend/src/app/page.tsx`: usa el nuevo panel.
- `frontend/src/components/inicio/PanelInicio.tsx` (nuevo): dashboard, pasos, actividad y estados.
- `frontend/src/lib/inicio/resumen.ts` (nuevo): lógica pura de cálculo.
- `frontend/src/lib/api/inicio.ts` (nuevo): carga de datos con los endpoints existentes.
- `frontend/src/lib/api/tipos.ts`: tipo `Analisis`.
- `frontend/src/app/globals.css`: estilos del dashboard al final del archivo, con reglas responsive y de movimiento reducido.

No se añadieron dependencias. Los iconos son SVG en línea.

## 4. Pruebas

| Prueba | Resultado |
|---|---|
| `npm run typecheck` | Pasa |
| `npm run lint` | Pasa |
| `npm run build` | Pasa. Las rutas `/` y `/proyectos` siguen en la lista |
| Lógica de `resumen.ts` con Node (análisis completo, última generación por perfil, candidatos, revisable, estados de proyecto, métricas con datos ausentes, orden de proyectos) | Todas las comprobaciones pasan |
| Navegador: carga de `/` | Carga, sin errores de consola |
| Navegador: estructura (títulos, botones, pasos, actividad, estado del sistema) | Presente |
| Navegador: enlace "Abrir revisión" | Lleva a `/proyectos/1/videos/1/revision`, que carga |
| Navegador: `/proyectos` | Sin cambios: crear proyecto, lista "medicion" con su enlace |

## 5. No comprobado

1. **Cifras en pantalla.** La herramienta del navegador no permite leer el texto de las tarjetas (la operación de lectura no está disponible). Las cifras están verificadas en la API, no en pantalla.
2. **Diseño visual** en escritorio y en pantalla estrecha. No pude ver las capturas, así que no afirmo nada sobre su aspecto.
3. **Estado vacío** (sin proyectos) en el navegador. Requiere una base vacía. Solo está cubierto por el código.
4. **Estado de error** (una consulta que falla). Solo cubierto por la lógica.
5. **Rendimiento con muchos proyectos.** La carga hace una consulta de videos por proyecto y dos por video. Con pocos proyectos es razonable; con cientos habría que añadir un endpoint de resumen.

## 6. Incidencia sin resolver en la copia de validación

Al revisar los datos del inicio aparecieron cinco decisiones de revisión que no hice en esta sesión: candidatos 28, 29, 30, 32 aceptados y 31 descartado, entre 02:51:24 y 02:52:11, sin comentario. Mis decisiones fueron las del 02:48 (candidatos 26 y 27, con comentario). Las decisiones nuevas tienen el patrón de los atajos A y D de la página, que avanzan al siguiente pendiente. No sé quién las generó. Puede haber sido una pulsación de teclas en la vista en vivo del navegador. Afecta solo a la copia `data/mediciones/warzone_completo/validacion_navegador/`, no a la base de desarrollo. Como el historial es inmutable, no se borró nada; si se quiere devolver esos candidatos a pendiente, hay que hacerlo con nuevas decisiones.

Esto invalida lo que en el informe de flujo de revisión (sección 11) figura como estado de la copia de validación. Hay que corregir esa sección antes de dar la etapa de revisión por validada.

## 7. Pendientes

1. Confirmar las cifras y el diseño en la pantalla de Inicio.
2. Probar el estado vacío y el de error en un entorno sin datos.
3. Decidir qué hacer con las decisiones no reconocidas de la copia de validación.
4. Cuando exista exportación o un flujo de análisis en la interfaz, enlazar los pasos 2 y 4 y las tarjetas correspondientes.

## 8. Actualización: distinción entre comprobado y pendiente

Sustituye a la sección 6 en lo que respecta a las decisiones de revisión. Las siete decisiones de la copia de validación (candidatos 26 a 32) son revisiones humanas del usuario, confirmadas por él. Véase `informe_flujo_revision.md`, sección 11.6. No se modificó ningún registro.

**Comprobado**
- Implementación de Inicio.
- Typecheck, lint y build.
- Lógica de cálculo de métricas, con comprobaciones en Node.
- Navegación de enlaces (botón "Abrir revisión" lleva a la revisión de Warzone; Proyectos sin cambios).
- Carga de la página sin errores de consola.
- Datos de métricas contrastados con la API: 1 proyecto, 1 de 1 video analizado, 17 candidatos.

**Pendiente**
- Verificación visual de las cifras en pantalla. La herramienta del navegador no permite leer el texto de las tarjetas.
- Evaluación visual completa del diseño.
- Estado vacío (sin proyectos).
- Estado de error (una consulta falla).

No se modificó el dashboard porque no hay defectos reproducibles.
