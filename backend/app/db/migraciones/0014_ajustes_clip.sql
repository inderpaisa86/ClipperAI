-- Ajustes de los límites de un clip (D-095 a D-097).
-- Cada fila es un ajuste: los límites que la persona quiere para un candidato, sin tocar los originales, que
-- siguen en `candidatos` y no cambian nunca. El ajuste vigente es la fila de `numero` mayor. Restaurar añade una
-- fila `restaurado` con los límites originales. Un trigger impide modificar una fila, y otro impide guardar
-- límites que sobrepasen la duración conocida del video. Las filas solo desaparecen en cascada al borrar su
-- candidato, igual que `revisiones` y `contenidos_clip`.
CREATE TABLE ajustes_clip (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    candidato_id INTEGER NOT NULL REFERENCES candidatos (id) ON DELETE CASCADE,
    numero INTEGER NOT NULL CHECK (numero >= 1),
    origen TEXT NOT NULL CHECK (origen IN ('manual', 'sugerencia', 'restaurado')),
    inicio_ms INTEGER NOT NULL CHECK (inicio_ms >= 0),
    fin_ms INTEGER NOT NULL CHECK (fin_ms > inicio_ms),
    detalle TEXT CHECK (detalle IS NULL OR length(detalle) <= 200),
    creado TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    UNIQUE (candidato_id, numero)
);
CREATE INDEX idx_ajustes_clip_candidato ON ajustes_clip (candidato_id, numero);

CREATE TRIGGER ajustes_clip_inmutables BEFORE UPDATE ON ajustes_clip
BEGIN
    SELECT RAISE(ABORT, 'Un ajuste de clip no se modifica.');
END;

CREATE TRIGGER ajustes_clip_dentro_del_video BEFORE INSERT ON ajustes_clip
WHEN EXISTS (
    SELECT 1 FROM candidatos AS c JOIN videos AS v ON v.id = c.video_id
    WHERE c.id = NEW.candidato_id
      AND v.duracion_segundos IS NOT NULL
      AND NEW.fin_ms > CAST(v.duracion_segundos * 1000 AS INTEGER) + 1000
)
BEGIN
    SELECT RAISE(ABORT, 'Los límites del ajuste sobrepasan la duración del video.');
END;

-- Una exportación activa o completada pasa a ser única por candidato, formato y límites. Cambiar los límites
-- permite una exportación nueva. Las exportaciones anteriores, sus filas y sus archivos se conservan.
DROP INDEX idx_exportaciones_activa;
CREATE UNIQUE INDEX idx_exportaciones_activa
    ON exportaciones (candidato_id, formato, inicio_ms, fin_ms)
    WHERE estado IN ('en_cola', 'procesando', 'completado');
