-- Exportación de clips MP4 de candidatos aceptados (D-078).
-- Cada fila es una exportación: un candidato, un formato y un archivo. Guarda el intervalo copiado del candidato para
-- que el archivo siga teniendo su origen aunque la revisión cambie después.
-- Una exportación activa o completada es única por candidato y formato: pedir lo mismo otra vez devuelve la existente.
-- Las fallidas y las canceladas no bloquean un nuevo intento y se conservan como historial.
CREATE TABLE exportaciones (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    candidato_id INTEGER NOT NULL REFERENCES candidatos (id) ON DELETE CASCADE,
    generacion_id INTEGER NOT NULL REFERENCES generaciones (id) ON DELETE CASCADE,
    video_id INTEGER NOT NULL REFERENCES videos (id) ON DELETE CASCADE,
    trabajo_id INTEGER REFERENCES trabajos (id) ON DELETE SET NULL,
    formato TEXT NOT NULL CHECK (formato IN ('original', 'vertical_9_16')),
    inicio_ms INTEGER NOT NULL CHECK (inicio_ms >= 0),
    fin_ms INTEGER NOT NULL CHECK (fin_ms > inicio_ms),
    estado TEXT NOT NULL CHECK (estado IN ('en_cola', 'procesando', 'completado', 'fallido', 'cancelado')),
    progreso INTEGER NOT NULL DEFAULT 0 CHECK (progreso BETWEEN 0 AND 100),
    archivo_relativo TEXT CHECK (archivo_relativo IS NULL OR length(archivo_relativo) <= 255),
    archivo_sha256 TEXT CHECK (archivo_sha256 IS NULL OR length(archivo_sha256) = 64),
    archivo_bytes INTEGER CHECK (archivo_bytes IS NULL OR archivo_bytes > 0),
    ancho INTEGER CHECK (ancho IS NULL OR ancho > 0),
    alto INTEGER CHECK (alto IS NULL OR alto > 0),
    fps REAL CHECK (fps IS NULL OR fps > 0),
    duracion_ms INTEGER CHECK (duracion_ms IS NULL OR duracion_ms > 0),
    error TEXT CHECK (error IS NULL OR length(error) <= 2000),
    creado TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    actualizado TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    CHECK (estado <> 'completado' OR (archivo_relativo IS NOT NULL AND archivo_sha256 IS NOT NULL AND archivo_bytes IS NOT NULL))
);

CREATE UNIQUE INDEX idx_exportaciones_activa
    ON exportaciones (candidato_id, formato)
    WHERE estado IN ('en_cola', 'procesando', 'completado');
CREATE INDEX idx_exportaciones_video ON exportaciones (video_id, id);
CREATE INDEX idx_exportaciones_trabajo ON exportaciones (trabajo_id);
