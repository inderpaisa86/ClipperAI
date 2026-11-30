-- Paquetes de publicación en ZIP (D-082).
-- Cada fila es un ZIP generado para un video: qué candidatos pidió el usuario (NULL = todos los exportados), su estado
-- y un resumen de lo que incluyó y lo que omitió. El ZIP vive en data/paquetes/<video_id>/ y se verifica con sha256
-- y tamaño, igual que las exportaciones.
-- Solo puede haber un paquete activo por video. Los terminados se conservan como historial.
CREATE TABLE paquetes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    video_id INTEGER NOT NULL REFERENCES videos (id) ON DELETE CASCADE,
    trabajo_id INTEGER REFERENCES trabajos (id) ON DELETE SET NULL,
    candidatos_json TEXT CHECK (candidatos_json IS NULL OR json_valid(candidatos_json)),
    nombre_descarga TEXT NOT NULL CHECK (length(nombre_descarga) BETWEEN 1 AND 200),
    estado TEXT NOT NULL CHECK (estado IN ('en_cola', 'procesando', 'completado', 'fallido', 'cancelado')),
    progreso INTEGER NOT NULL DEFAULT 0 CHECK (progreso BETWEEN 0 AND 100),
    archivo_relativo TEXT CHECK (archivo_relativo IS NULL OR length(archivo_relativo) <= 255),
    archivo_sha256 TEXT CHECK (archivo_sha256 IS NULL OR length(archivo_sha256) = 64),
    archivo_bytes INTEGER CHECK (archivo_bytes IS NULL OR archivo_bytes > 0),
    resumen_json TEXT NOT NULL DEFAULT '{}' CHECK (json_valid(resumen_json)),
    error TEXT CHECK (error IS NULL OR length(error) <= 2000),
    creado TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    actualizado TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    CHECK (estado <> 'completado' OR (archivo_relativo IS NOT NULL AND archivo_sha256 IS NOT NULL AND archivo_bytes IS NOT NULL))
);
CREATE UNIQUE INDEX idx_paquetes_activo ON paquetes (video_id) WHERE estado IN ('en_cola', 'procesando');
CREATE INDEX idx_paquetes_video ON paquetes (video_id, id);
CREATE INDEX idx_paquetes_trabajo ON paquetes (trabajo_id);
