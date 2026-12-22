-- Contexto visual del video (D-103).
-- `contextos_visuales` guarda una ejecución del análisis de contexto: el estado del trabajo, los parámetros, las medidas
-- por muestra (columnas compactas en JSON, para poder reclasificar sin volver a leer el video) y los intervalos de
-- contexto resultantes. No toca `analisis`, `senales` ni `candidatos`: el scoring no lee esta tabla.
-- Solo puede haber un análisis activo por video. Los terminados se conservan; la API usa el último completado.
CREATE TABLE contextos_visuales (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    video_id INTEGER NOT NULL REFERENCES videos (id) ON DELETE CASCADE,
    trabajo_id INTEGER REFERENCES trabajos (id) ON DELETE SET NULL,
    version_muestreo TEXT NOT NULL CHECK (length(version_muestreo) BETWEEN 1 AND 32),
    version_clasificador TEXT CHECK (version_clasificador IS NULL OR length(version_clasificador) BETWEEN 1 AND 32),
    parametros_json TEXT NOT NULL CHECK (json_valid(parametros_json)),
    estado TEXT NOT NULL CHECK (estado IN ('en_cola', 'procesando', 'completado', 'fallido', 'cancelado')),
    progreso INTEGER NOT NULL DEFAULT 0 CHECK (progreso BETWEEN 0 AND 100),
    muestras INTEGER CHECK (muestras IS NULL OR muestras >= 0),
    muestras_json TEXT CHECK (muestras_json IS NULL OR json_valid(muestras_json)),
    intervalos_json TEXT CHECK (intervalos_json IS NULL OR json_valid(intervalos_json)),
    resumen_json TEXT NOT NULL DEFAULT '{}' CHECK (json_valid(resumen_json)),
    error TEXT CHECK (error IS NULL OR length(error) <= 2000),
    creado TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    actualizado TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    CHECK (estado <> 'completado' OR (muestras IS NOT NULL AND muestras_json IS NOT NULL AND intervalos_json IS NOT NULL
        AND version_clasificador IS NOT NULL))
);
CREATE UNIQUE INDEX idx_contextos_visuales_activo ON contextos_visuales (video_id) WHERE estado IN ('en_cola', 'procesando');
CREATE INDEX idx_contextos_visuales_video ON contextos_visuales (video_id, id);
CREATE INDEX idx_contextos_visuales_trabajo ON contextos_visuales (trabajo_id);
