-- Contenido de texto para candidatos aceptados (D-079 a D-081).
-- Cada fila es una versión del texto de un candidato. Una regeneración o una edición manual añade una fila nueva.
-- Un trigger impide modificar una fila. Las filas solo desaparecen en cascada al borrar su candidato.
-- El contenido vigente es la fila de `numero` mayor.
-- `fuente` distingue de dónde sale el texto: solo señales técnicas hoy, transcripción en una etapa posterior.
-- Las filas `manual` conservan el generador y la fuente de la versión sobre la que se editó.
CREATE TABLE contenidos_clip (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    candidato_id INTEGER NOT NULL REFERENCES candidatos (id) ON DELETE CASCADE,
    numero INTEGER NOT NULL CHECK (numero >= 1),
    origen TEXT NOT NULL CHECK (origen IN ('generado', 'manual')),
    fuente TEXT NOT NULL CHECK (fuente IN ('senales', 'transcripcion', 'ninguna')),
    generador_id TEXT CHECK (generador_id IS NULL OR length(generador_id) BETWEEN 1 AND 32),
    generador_version TEXT CHECK (generador_version IS NULL OR length(generador_version) BETWEEN 1 AND 32),
    perfil_id TEXT NOT NULL CHECK (length(perfil_id) BETWEEN 1 AND 32),
    perfil_version TEXT NOT NULL CHECK (length(perfil_version) BETWEEN 1 AND 32),
    idioma TEXT NOT NULL CHECK (length(idioma) BETWEEN 2 AND 8),
    estado TEXT NOT NULL CHECK (estado IN ('borrador', 'contexto_insuficiente')),
    titulo TEXT CHECK (titulo IS NULL OR length(titulo) BETWEEN 1 AND 120),
    descripcion TEXT CHECK (descripcion IS NULL OR length(descripcion) <= 2000),
    copy_social TEXT CHECK (copy_social IS NULL OR length(copy_social) <= 500),
    hashtags_json TEXT NOT NULL CHECK (json_valid(hashtags_json)),
    metadatos_json TEXT NOT NULL CHECK (json_valid(metadatos_json)),
    entradas_digest TEXT NOT NULL CHECK (length(entradas_digest) = 64),
    creado TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    UNIQUE (candidato_id, numero),
    CHECK (origen <> 'generado' OR (generador_id IS NOT NULL AND generador_version IS NOT NULL)),
    CHECK (estado <> 'borrador' OR titulo IS NOT NULL)
);

CREATE TRIGGER contenidos_clip_inmutables BEFORE UPDATE ON contenidos_clip
BEGIN
    SELECT RAISE(ABORT, 'Una versión de contenido no se modifica.');
END;
