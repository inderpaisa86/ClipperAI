# Procedimiento: prueba con contenido que no es de videojuegos

**Estado:** preparado, sin ejecutar. No hay en el equipo ningún video que no sea de juegos. Se necesita un archivo del usuario.

## Qué video se necesita

Un video con voz como contenido principal: podcast, entrevista, conversación, clase o reacción. Conviene que dure entre 20 y 60 minutos y que tenga audio claro en español. Un segundo video de formato distinto (por ejemplo, un stream o un video de YouTube con edición) permite comparar. El video original no se modifica: ClipperAI lo lee por referencia.

## Pasos en la aplicación

1. Importar el video en un proyecto nuevo (no usar el proyecto de Warzone).
2. Abrir la revisión del video. En el panel "Procesar video" elegir el perfil **Automático**, dejar marcada "Transcribir también" y pulsar "Procesar video completo".
3. Esperar a que los tres pasos digan "Listo". Anotar los tiempos de cada paso.
4. Revisar los candidatos: aceptar, descartar y marcar los que se publicarían.
5. En los aceptados, generar el texto. Anotar cuántos títulos salen de una frase del audio y cuántos son neutros.
6. Exportar los aceptados y generar el paquete ZIP.

## Qué anotar

| Pregunta | Dónde se ve |
|---|---|
| ¿Cuántos candidatos propone `automatico`? | Revisión |
| ¿Los fragmentos empiezan y terminan en un punto razonable (no cortan una frase)? | Reproductor de la revisión |
| ¿Cuántos merecen publicarse? | Decisión del usuario |
| ¿El título propuesto describe el fragmento o es una frase suelta? | Contenido del candidato |
| ¿El reconocimiento es legible (nombres, números)? | Texto citado y subtítulos |
| ¿El ZIP contiene clips, subtítulos y textos? | Paquete descargado |

## Qué se comprobó ya sobre el diseño (sin video de prueba)

- El scoring **no usa** la transcripción. `densidad_habla` y `palabras_clave` están en `automatico.json` con 45 % del peso, pero el scoring las excluye (`CARACTERISTICAS_SIN_TRANSCRIPCION`). Con voz como contenido principal, la selección depende solo de volumen, cambios de escena y movimiento.
- La lista `palabras_clave` de `automatico` contiene "clutch" y "eliminado", términos de juegos. Hoy no tiene efecto porque la característica está excluida.

Estas dos observaciones son hipótesis hasta tener el resultado de esta prueba. No se cambia ningún detector ni perfil sin esa evidencia.
