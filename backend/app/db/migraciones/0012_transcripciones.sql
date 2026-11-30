-- Transcripción local con faster-whisper (D-084, D-085).
-- `transcripciones` guarda una ejecución: el intervalo del video, el modelo, el idioma detectado, el estado y el SRT.
-- `segmentos_transcripcion` guarda los segmentos del motor con tiempos absolutos en milisegundos del video, y
-- `palabras_transcripcion` sus palabras con tiempo. El SRT se deriva de las palabras (o de los segmentos si no hay
-- palabras). Todo se escribe en la misma transacción que marca la transcripción como completada.
-- Solo puede haber una transcripción activa por video. Las terminadas se conservan como historial.
CREATE TABLE transcripciones (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    video_id INTEGER NOT NULL REFERENCES videos (id) ON DELETE CASCADE,
    trabajo_id INTEGER REFERENCES trabajos (id) ON DELETE SET NULL,
    inicio_ms INTEGER NOT NULL CHECK (inicio_ms >= 0),
    fin_ms INTEGER NOT NULL CHECK (fin_ms > inicio_ms),
    modelo TEXT NOT NULL CHECK (length(modelo) BETWEEN 1 AND 32),
    idioma TEXT CHECK (idioma IS NULL OR length(idioma) BETWEEN 2 AND 8),
    probabilidad_idioma REAL CHECK (probabilidad_idioma IS NULL OR (probabilidad_idioma >= 0 AND probabilidad_idioma <= 1)),
    estado TEXT NOT NULL CHECK (estado IN ('en_cola', 'procesando', 'completado', 'fallido', 'cancelado')),
    progreso INTEGER NOT NULL DEFAULT 0 CHECK (progreso BETWEEN 0 AND 100),
    segmentos INTEGER CHECK (segmentos IS NULL OR segmentos >= 0),
    srt_relativo TEXT CHECK (srt_relativo IS NULL OR length(srt_relativo) <= 255),
    srt_sha256 TEXT CHECK (srt_sha256 IS NULL OR length(srt_sha256) = 64),
    srt_bytes INTEGER CHECK (srt_bytes IS NULL OR srt_bytes > 0),
    resumen_json TEXT NOT NULL DEFAULT '{}' CHECK (json_valid(resumen_json)),
    error TEXT CHECK (error IS NULL OR length(error) <= 2000),
    creado TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    actualizado TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    CHECK (estado <> 'completado' OR (idioma IS NOT NULL AND segmentos IS NOT NULL AND srt_relativo IS NOT NULL
        AND srt_sha256 IS NOT NULL AND srt_bytes IS NOT NULL))
);
CREATE UNIQUE INDEX idx_transcripciones_activa ON transcripciones (video_id) WHERE estado IN ('en_cola', 'procesando');
CREATE INDEX idx_transcripciones_video ON transcripciones (video_id, id);
CREATE INDEX idx_transcripciones_trabajo ON transcripciones (trabajo_id);
CREATE TABLE segmentos_transcripcion (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    transcripcion_id INTEGER NOT NULL REFERENCES transcripciones (id) ON DELETE CASCADE,
    indice INTEGER NOT NULL CHECK (indice >= 0),
    inicio_ms INTEGER NOT NULL CHECK (inicio_ms >= 0),
    fin_ms INTEGER NOT NULL CHECK (fin_ms >= inicio_ms),
    texto TEXT NOT NULL CHECK (length(texto) BETWEEN 1 AND 2000),
    UNIQUE (transcripcion_id, indice)
);
CREATE INDEX idx_segmentos_transcripcion_tiempo ON segmentos_transcripcion (transcripcion_id, inicio_ms);
-- Palabras con tiempo propio. El SRT se agrupa a partir de ellas, y el contexto de un candidato se recupera de aquí.
CREATE TABLE palabras_transcripcion (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    transcripcion_id INTEGER NOT NULL REFERENCES transcripciones (id) ON DELETE CASCADE,
    indice INTEGER NOT NULL CHECK (indice >= 0),
    inicio_ms INTEGER NOT NULL CHECK (inicio_ms >= 0),
    fin_ms INTEGER NOT NULL CHECK (fin_ms >= inicio_ms),
    texto TEXT NOT NULL CHECK (length(texto) BETWEEN 1 AND 100),
    UNIQUE (transcripcion_id, indice)
);
CREATE INDEX idx_palabras_transcripcion_tiempo ON palabras_transcripcion (transcripcion_id, inicio_ms);
