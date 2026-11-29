-- Revisión humana de candidatos (D-077).
-- `revisiones` es el historial: una fila por cada cambio de decisión, nunca se modifica ni se reescribe.
-- El estado vigente de un candidato sigue siendo `candidatos.estado_revision` (ya existía en la 0007) y se actualiza
-- en la misma transacción que inserta la revisión. `estado_anterior` encadena el historial: cada fila parte del
-- estado en que terminó la anterior, así una inconsistencia se detecta.
CREATE TABLE revisiones (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    candidato_id INTEGER NOT NULL REFERENCES candidatos (id) ON DELETE CASCADE,
    decision TEXT NOT NULL CHECK (decision IN ('pendiente', 'aceptado', 'descartado')),
    estado_anterior TEXT NOT NULL CHECK (estado_anterior IN ('pendiente', 'aceptado', 'descartado')),
    comentario TEXT CHECK (comentario IS NULL OR length(comentario) BETWEEN 1 AND 500),
    creado TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    CHECK (decision <> estado_anterior)
);
CREATE INDEX idx_revisiones_candidato ON revisiones (candidato_id, id);

CREATE TRIGGER revisiones_inmutables BEFORE UPDATE ON revisiones
BEGIN
    SELECT RAISE(ABORT, 'Una revisión no se modifica.');
END;
