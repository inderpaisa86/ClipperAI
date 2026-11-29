# ClipperAI: rediseño de navegación y base visual

**Fecha:** 2026-11-29
**Alcance:** base visual del frontend: navegación, layout general e Inicio. Proyectos y Revisión solo heredan el nuevo layout y los colores; su disposición interna no se rediseñó (sección 5).
**Estado:** implementado. Typecheck, lint y build pasan. Las pantallas se comprobaron en el navegador por estructura, enlaces y consola. **No se ha validado visualmente el diseño**: la herramienta del navegador no permite ver las capturas ni medir el layout.
**Commits:** ninguno.

## 1. Diseño implementado

**Navegación.** La cabecera horizontal se sustituye por una barra lateral compacta de 84 px a la izquierda: logo arriba, y debajo Inicio, Proyectos, Análisis y Exportación. Cada opción tiene un icono y una etiqueta pequeña. La sección activa tiene fondo violeta suave y una línea de acento a la izquierda, y se marca con `aria-current`. Inicio está activo solo en `/`; Proyectos, en `/proyectos` y todas sus subrutas (revisión y exportación de un video incluidas).

Las secciones sin pantalla (Análisis y Exportación en el menú) siguen deshabilitadas y muestran "Próximamente" al pasar el cursor o al recibir el foco.

En pantallas de 860 px o menos, la barra pasa a una franja superior con iconos y texto en horizontal.

**Layout.** El `body` pasa a ser una rejilla de dos columnas: barra lateral y contenido. Las páginas no cambiaron su estructura: siguen renderizando `<Cabecera />` y `<main>`.

**Color.** El fondo pasa de `#0b0d12` a `#0f1219`, y las tarjetas de `#151821` a `#171b25`. Aparece un tono de barra lateral `#121620`. Los acentos violeta y cian se mantienen.

**Inicio como centro de trabajo.** El orden del panel cambia para priorizar la acción:
1. Cabecera compacta con el título, la descripción y el botón principal "Nuevo análisis" (lleva a Proyectos, donde se importa un video).
2. **Continuar trabajando:** tarjeta con el proyecto más reciente, su estado de análisis, sus candidatos, y los botones "Revisar candidatos" (si hay candidatos propuestos) y "Abrir proyecto".
3. Proyectos recientes, con los cinco más recientes.
4. Resumen con las cuatro cifras, ahora por debajo de la actividad.
5. Flujo de trabajo en cuatro pasos.
6. Estado del sistema.

El paso 4, "Exportar clips", pasa de deshabilitado a enlace real hacia la pantalla de exportación, que ya existe. Su enlace aparece cuando hay candidatos propuestos, igual que el de revisión.

**Iconos.** Un módulo compartido, `components/Iconos.tsx`, con iconos de trazo y sin dependencias. Lo usan la barra lateral y el Inicio. Antes, los iconos estaban duplicados dentro del panel de Inicio.

## 2. Archivos

**Modificados**
- `frontend/src/components/Cabecera.tsx`: de cabecera horizontal a barra lateral. Mismo nombre de componente, así que las páginas no cambian.
- `frontend/src/components/inicio/PanelInicio.tsx`: nuevo orden, tarjeta de continuar y enlace real de exportación.
- `frontend/src/app/globals.css`: rejilla del `body`, estilos de la barra lateral, colores, tarjeta de continuar y ajustes móviles. Se eliminaron las reglas de la cabecera antigua y del hero anterior.

**Nuevos**
- `frontend/src/components/Iconos.tsx`

**Sin cambios**
- Backend, base de datos, migraciones, scoring, detectores, generaciones, revisiones, exportación, rutas, proxy y lógica de datos.

## 3. Funcionalidades preservadas

Comprobado en el navegador tras el cambio:
- `/` carga con el resumen, el continuar, la actividad y los pasos. Sin errores de consola.
- Los enlaces de Inicio llevan a Proyectos, a la revisión y a la exportación de Warzone.
- `/proyectos` muestra el formulario de creación y la lista de proyectos.
- `/proyectos/1/videos/1/revision` muestra la lista de candidatos con sus estados y sus decisiones.
- `/proyectos/1/videos/1/exportacion` muestra los candidatos aceptados y los clips completados con sus botones de descarga.

No se volvieron a probar las acciones de aceptar, exportar o descargar tras el cambio de estilos. El cambio no toca su código, pero no lo he verificado en esta etapa.

## 4. Pruebas

| Prueba | Resultado |
|---|---|
| `npm run typecheck` | Pasa |
| `npm run lint` | Pasa |
| `npm run build` | Pasa. Rutas: `/`, `/proyectos`, `/proyectos/[id]`, revisión y exportación |
| Navegador: carga de `/` y consola | Carga, sin errores (solo el aviso de recarga en caliente) |
| Navegador: enlaces de Inicio y de la barra lateral | Llevan a las rutas correctas |
| Navegador: revisión y exportación tras el cambio de layout | Cargan con sus datos |
| Visual (colores, espaciados, aspecto de la barra lateral) | **No verificado** |
| Responsive (móvil y tabletas) | **No verificado** |

## 5. Limitaciones

1. **No hay validación visual.** La herramienta del navegador no muestra capturas al agente ni permite medir el layout. Lo que se ha comprobado es estructura, enlaces y consola. Hace falta mirar la pantalla.
2. **Proyectos y Revisión no tienen su rediseño.** Solo heredan la barra lateral y los colores. La biblioteca visual de proyectos con miniaturas y la pantalla de revisión con el reproductor protagonista siguen pendientes.
3. **La barra lateral no se puede expandir.** El encargo la marcaba como posible, no obligatoria. Con 84 px y etiquetas bajo los iconos, las etiquetas caben, pero no hay modo ampliado.
4. **"Estado de los trabajos" es limitado.** No hay un endpoint que liste los trabajos en curso. El Inicio muestra el estado de análisis de cada proyecto, no una lista de trabajos.
5. **La tipografía sigue siendo la del sistema.** No añadí fuentes externas para no cargar recursos de red ni añadir dependencias.
6. **Miniaturas en la biblioteca de proyectos.** El backend no expone una miniatura por proyecto. Habría que generar una o usar un fotograma existente del análisis.
7. **Los clips de exportación no se muestran en el Inicio.** No hay un resumen de exportaciones en el backend. La tarjeta de "Clips exportados" sigue con "—".

## 6. Pendientes recomendados

1. Revisar la pantalla en el navegador del usuario y ajustar espaciados y contraste.
2. Rediseñar Revisión: reproductor protagonista, lista de candidatos lateral y acciones visibles.
3. Rediseñar Proyectos como biblioteca, cuando haya miniaturas disponibles.
4. Probar el layout en pantalla estrecha.
5. Si se quiere, añadir el modo de barra lateral ampliado con su preferencia guardada.
