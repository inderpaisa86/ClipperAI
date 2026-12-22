# Biblioteca de clips (D-102): informe

**Fecha:** 2026-12-21. **Sin commits, sin dependencias nuevas, sin migraciones.**

## Qué puede hacer ahora el usuario

Desde **Biblioteca** en la navegación principal ve en una sola pantalla todos los candidatos del proyecto, con miniatura, duración vigente, puntuación y el estado real de cada etapa. Además:

- Los indicadores del proyecto se pueden pulsar y filtran la lista.
- Puede buscar por número, filtrar con condiciones combinables y ordenar.
- Desde cada tarjeta puede revisar (la revisión se abre ya en ese candidato), abrir el editor, preparar la publicación, ir a las exportaciones y descargar el ZIP.

Antes tenía que entrar video por video y pantalla por pantalla para saber qué faltaba.

## Implementado

**Backend: módulo `app/modules/biblioteca` (`repository.py`, `service.py`, `router.py`)**

- `GET /api/v1/proyectos/{id}/biblioteca`. Es de solo lectura y no crea otra fuente de verdad.
- Consultas agrupadas por video. Con los 30 candidatos de Warzone2 tarda 39 ms. No puntúa, no analiza y no abre ningún video.
- **Estados por etapa:** `completado`, `en_progreso`, `no_iniciado`, `no_disponible` y `atencion`. Un clip puede tener varios a la vez.
- **Exportado:** solo si hay un MP4 en disco con los límites vigentes. Si el MP4 es de otros límites, el estado es `atencion`.
- **Contenido preparado:** solo si la versión vigente guardada tiene título.
- **En un paquete:** solo si un ZIP lo incluye con los límites vigentes. Para saberlo se leen los `metadatos/*.json` del ZIP.
- **Miniatura:** el fotograma del análisis más cercano al centro del núcleo.
- **Filtros (se combinan):** revisión, editado, exportado, contenido, subtítulos, paquete, video, perfil y búsqueda por número.
- **Orden:** identificador, duración, puntuación, última modificación y estado.
- **Paginación:** 24 por página, máximo 100.
- **Indicadores:** del proyecto entero; cada candidato cuenta una sola vez.

**Frontend**

- Ruta `/biblioteca?proyecto=ID` (`app/biblioteca/page.tsx`).
- `components/biblioteca/PanelBiblioteca.tsx`, `TarjetaClip.tsx` y `DetalleClip.tsx`.
- `lib/api/biblioteca.ts` y `lib/biblioteca/estado.ts`.
- Enlace "Biblioteca" en el menú, migas de navegación y su icono.
- **Detalle lateral:**
  - Muestra el estado, los límites originales y vigentes, el historial de ajustes, la revisión, las exportaciones (con descarga del MP4), el contenido por plataforma, los subtítulos (con descarga del SRT) y el paquete.
  - Ofrece "Abrir en el editor" y "Preparar publicación".
  - Se cierra con Escape.
- **Mientras se actualiza:** sigue mostrando la página anterior, marcada como "Actualizando…".
- **Búsqueda:** espera 300 ms tras la última tecla antes de consultar.

## Reutilizado (sin duplicar)

- **Backend:** `ajustes.limites_vigentes`/`anotar`, `contenido.estado_de_candidatos` (SRT), `paquetes.estado_exportacion` (antes privada; ahora es pública y su lógica no cambia), `exportaciones.listar_de_video`, `candidato_a_dict` y los fotogramas del análisis.
- **Frontend:**
  - `PanelContenido` sin cambios: es la preparación de publicación dentro del detalle.
  - Los endpoints existentes `preparacion`, `ajuste` y `revisiones` para el detalle.
  - Las clases `.insignia`, `.boton`, `.datos-clip` y `.miniatura-vacia`.
  - Las funciones `formatearTiempoMs`, `formatearDuracion` y `formatearFecha`.
  - Las pantallas de editor, revisión y exportación, a las que se navega.

## Cambios en archivos existentes

- **`PanelRevision.tsx`, `VistaRevision.tsx` y `revision/page.tsx`:** parámetros opcionales `?generacion=&candidato=` para abrir un candidato concreto. Sin parámetros, la revisión se comporta igual que antes.
- **`paquetes/service.py`:** renombrado de `_estado_exportacion` a `estado_exportacion`.
- **`main.py`:** registro del router nuevo.
- **`proxy/destinos.ts`:** la ruta nueva y 5 validadores cerrados de parámetros.
- **`Cabecera.tsx`, `Iconos.tsx` y `ruta.ts`:** el enlace del menú, su icono y las migas.
- **`globals.css`:** el bloque D-102.
- **`docs/decisiones.md`:** la decisión D-102.

No se modificaron el scoring, los detectores, los perfiles, el editor, la lógica de exportación ni el esquema de la base.

## Pruebas y resultados

**Backend (verificado)**

- `tests/test_biblioteca.py`: 10 pruebas.
  - Estados reales de cada clip.
  - Indicadores sin duplicados.
  - Límites editados: exportación en "requiere atención" y no contados como exportados.
  - Paquete solo con los límites vigentes.
  - SRT disponible.
  - Filtros combinados, orden, paginación y fecha de modificación.
  - Errores: 404, 422 y 401.
  - Comprobación de que la biblioteca no escribe en la base.
- Suite completa: **772 pasan, 2 omitidas, 0 fallan** (`logs/suite_backend.txt`).

**Frontend (verificado)**

- `tsc`, ESLint y `next build` sin errores (`logs/next_build.txt`).

**Interfaz en Chrome headless, con ratón y teclado reales: 41 de 41** (`logs/validacion.txt`, `resultados.json`)

- **Datos de prueba:** copia aislada de Warzone2 en el scratch (`w2_biblio`). Los estados variados se crearon con la API real mediante `preparar_estados.py`:
  - #5 y #35 descartados.
  - #6 aceptado sin trabajar.
  - #2 con texto escrito a mano.
  - Un ZIP nuevo.
  - #4 ajustado después del ZIP.
  - #34 con una transcripción **sintética**: Warzone2 no tiene voz en los intervalos de los candidatos.
- **Navegación:** el enlace "Biblioteca" del menú abre la biblioteca, queda marcado como activo y selecciona el proyecto con videos.
- **Indicadores:** los valores en pantalla coinciden con el backend, y el backend coincide con un conteo SQL independiente: 30 candidatos, 21 pendientes, 7 aceptados, 2 descartados, 1 editado, 5 exportados, 6 con publicación preparada y 5 en un paquete.
- **Miniaturas:**
  - Las 24 de la primera página cargan.
  - La carga es diferida: al abrir solo se piden las 4 visibles.
- **Estados en las tarjetas:**
  - #4: "Requiere atención" en exportación y paquete.
  - #6: "No iniciado".
  - #5: "No disponible".
  - #2: exportado "Original + 9:16", contenido "Versión 2" y paquete "Completado".
  - El botón ZIP solo aparece con paquete vigente.
  - "Preparar" está deshabilitado en los no aceptados.
- **Paginación:** la página 2 muestra los 6 clips restantes.
- **Búsqueda:** al teclear "34" solo queda el #34. "Quitar filtros" deja todo como al principio.
- **Filtros:**
  - "Aceptados": 7 clips.
  - "Aceptados" + "Exportados": coincide con el backend (#2, #3, #33, #34 y #46).
  - Además "Con subtítulos": solo el #34.
  - El indicador "Descartados" filtra: #5 y #35.
- **Orden:** por puntuación descendente (el primero es el de mayor puntuación), por duración y por estado (pendientes primero).
- **Detalle:**
  - Muestra límites originales y vigentes, historial de ajustes, revisión, exportaciones, contenido, subtítulos y paquete.
  - Explica por qué una exportación es de otros límites.
  - Escape lo cierra.
- **Preparar:** abre `PanelContenido` (7 pestañas) dentro del detalle, con el SRT descargable del #34.
- **ZIP desde la tarjeta:** la descarga pesa 117.634.755 bytes, igual que lo registrado en el backend.
- **Acciones de navegación:**
  - Editar abre el editor del #34.
  - Revisar abre la revisión con el #34 ya seleccionado (generación 2).
  - Exportaciones abre la pantalla de exportación.
- **Responsive:**

| Resolución | Columnas | Resultado |
|---|---|---|
| 1920x1080 | 5 | Sin desbordamiento, solapes, controles fuera ni texto de menos de 12 px |
| 1366x768 | 3 | Igual |
| 1024x768 | 2 | Igual |
| 390x844 | 1 | Igual; el detalle ocupa el ancho sin desbordar |

- **Consola:** 0 excepciones. El único error es el 404 de `/favicon.ico`, que ya existía y no tiene que ver con la biblioteca.

**Base principal (verificado, solo lectura)**

- Tus servidores vuelven a estar en marcha: el backend en el puerto 8000 y `npm run dev` en el 3000.
- `/biblioteca` responde 200. El proyecto 1 no tiene candidatos y muestra ceros.

## Capturas (`capturas/`, Chrome real)

- `01-biblioteca-1920.png`
- `01b-biblioteca-completa-1920.png`
- `02-filtros-combinados.png`
- `03-detalle-clip.png`
- `04-preparar-publicacion.png`
- `05-biblioteca-1366.png`
- `06-biblioteca-390.png`
- `06b-detalle-390.png`
- `07-revision-preseleccion.png`

## Problemas encontrados y corregidos

1. **Clases CSS en conflicto.** `.biblioteca` y `.biblioteca-cabecera` ya existían en la pantalla de proyectos y rompían el diseño. El encabezado, los indicadores y los filtros se repartían en columnas y la rejilla quedaba en una sola. Las renombré a `.biblioteca-clips*`, sin tocar la pantalla de proyectos. Lo detecté en la captura, no en las mediciones: mi script contaba mal las columnas. Ahora la prueba exige un mínimo de columnas por resolución.
2. **Control segmentado a 390 px.** Se partía y dejaba "Descartados" sola en una segunda línea. Ahora usa dos columnas en pantallas estrechas.
3. **Aviso de ESLint.** Había un `setState` síncrono dentro de un efecto. Ahora el estado de carga se deriva comparando la clave de la consulta actual con la de la última respuesta.
4. **Fallos de mi script de validación, no del producto:**
   - Pulsaba antes de la hidratación de React.
   - Esperaba las miniaturas diferidas sin desplazarse.
   - Desplazaba la ventana, pero quien se desplaza es el contenedor del marco de la aplicación.

## Pendientes

- **Sin verificar con audio real:** los subtítulos. En Warzone2 se probaron con una transcripción sintética; falta un video con habla.
- **ZIP antiguos:** los creados antes de D-101 no tienen metadatos, así que sus clips no cuentan como "en un paquete".
- **Muchos candidatos:** el filtrado y la paginación se hacen en Python después de calcular todos los clips del proyecto. Para proyectos con miles de candidatos convendría filtrar en SQL. No lo medí con ese volumen.
- **Texto desactualizado:** el aviso solo aparece en el detalle, no en las tarjetas.
- **Filtros en la URL:** solo se guarda el proyecto. Los filtros se pierden al recargar.
- **`favicon.ico`:** sigue dando 404.
