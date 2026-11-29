-- Bloque scoring y candidatos (D-065 a D-070).
-- 1. analisis: huella de la implementación del analizador que produjo la ejecución (anulable, filas previas = NULL).
-- 2. analisis_ejecuciones: historial de configuraciones reemplazadas. Solo guarda metadatos; las señales se borran
--    como antes (D-015). Permite saber qué implementación y qué parámetros produjeron cada resultado anterior.
-- 3. generaciones y candidatos: nuevas tablas. Una generación es inmutable tras su creación: solo se rellenan
--    los campos del archivo de características en la misma transacción. Nunca se borran por reanalizar.
--    archivo_sha256 es la integridad binaria del archivo almacenado (D-074). huella_logica es la equivalencia
--    del contenido lógico, sin ids, fechas ni rutas (D-073). La puntuación de un candidato es la del evento, y
--    nucleo_inicio_ms, nucleo_fin_ms y segundos_evento_json registran de dónde sale (D-072).
--    rechazos_resumen_json guarda el conteo y las estadísticas de todos los rechazos; en candidatos solo se
--    guarda una muestra de los rechazos de cada motivo (D-076).
ALTER TABLE analisis ADD COLUMN implementacion_sha256 TEXT CHECK (
    implementacion_sha256 IS NULL OR length(implementacion_sha256) = 64
);

CREATE TABLE analisis_ejecuciones (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    analisis_id INTEGER NOT NULL REFERENCES analisis (id) ON DELETE CASCADE,
    version_analizador TEXT NOT NULL CHECK (length(version_analizador) BETWEEN 1 AND 32),
    parametros_hash TEXT CHECK (parametros_hash IS NULL OR length(parametros_hash) = 64),
    implementacion_sha256 TEXT CHECK (implementacion_sha256 IS NULL OR length(implementacion_sha256) = 64),
    estado_final TEXT NOT NULL CHECK (length(estado_final) BETWEEN 1 AND 32),
    motivo_reemplazo TEXT NOT NULL CHECK (length(motivo_reemplazo) BETWEEN 1 AND 200),
    creado TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
);
CREATE INDEX idx_analisis_ejecuciones ON analisis_ejecuciones (analisis_id);

CREATE TABLE generaciones (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    video_id INTEGER NOT NULL REFERENCES videos (id) ON DELETE CASCADE,
    trabajo_id INTEGER REFERENCES trabajos (id) ON DELETE SET NULL,
    perfil_id TEXT NOT NULL CHECK (length(perfil_id) BETWEEN 1 AND 32),
    perfil_version TEXT NOT NULL CHECK (length(perfil_version) BETWEEN 1 AND 32),
    config_hash TEXT NOT NULL CHECK (length(config_hash) = 64),
    config_json TEXT NOT NULL CHECK (json_valid(config_json)),
    algoritmo_version TEXT NOT NULL CHECK (length(algoritmo_version) BETWEEN 1 AND 32),
    analisis_audio_id INTEGER REFERENCES analisis (id) ON DELETE SET NULL,
    version_audio TEXT NOT NULL,
    parametros_hash_audio TEXT,
    implementacion_audio TEXT,
    analisis_video_id INTEGER REFERENCES analisis (id) ON DELETE SET NULL,
    version_video TEXT NOT NULL,
    parametros_hash_video TEXT,
    implementacion_video TEXT,
    entradas_digest TEXT NOT NULL CHECK (length(entradas_digest) = 64),
    caracteristicas_activas_json TEXT NOT NULL CHECK (json_valid(caracteristicas_activas_json)),
    pesos_efectivos_json TEXT NOT NULL CHECK (json_valid(pesos_efectivos_json)),
    normalizacion_json TEXT NOT NULL CHECK (json_valid(normalizacion_json)),
    archivo_relativo TEXT CHECK (archivo_relativo IS NULL OR length(archivo_relativo) <= 255),
    archivo_sha256 TEXT CHECK (archivo_sha256 IS NULL OR length(archivo_sha256) = 64),
    huella_logica TEXT NOT NULL CHECK (length(huella_logica) = 64),
    agregacion_json TEXT NOT NULL CHECK (json_valid(agregacion_json)),
    rechazos_resumen_json TEXT NOT NULL CHECK (json_valid(rechazos_resumen_json)),
    creado TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
);
CREATE INDEX idx_generaciones_video ON generaciones (video_id);

CREATE TABLE candidatos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    generacion_id INTEGER NOT NULL REFERENCES generaciones (id) ON DELETE CASCADE,
    video_id INTEGER NOT NULL REFERENCES videos (id) ON DELETE CASCADE,
    origen TEXT NOT NULL CHECK (origen IN ('propuesto', 'rechazado')),
    motivo_rechazo TEXT CHECK (motivo_rechazo IS NULL OR length(motivo_rechazo) <= 64),
    inicio_ms INTEGER NOT NULL CHECK (inicio_ms >= 0),
    fin_ms INTEGER NOT NULL CHECK (fin_ms > inicio_ms),
    nucleo_inicio_ms INTEGER NOT NULL CHECK (nucleo_inicio_ms >= 0),
    nucleo_fin_ms INTEGER NOT NULL CHECK (nucleo_fin_ms > nucleo_inicio_ms),
    segundos_evento_json TEXT NOT NULL CHECK (json_valid(segundos_evento_json)),
    puntuacion REAL NOT NULL CHECK (puntuacion >= 0 AND puntuacion <= 100),
    nivel TEXT CHECK (nivel IS NULL OR nivel IN ('alta', 'media', 'baja')),
    razon TEXT NOT NULL CHECK (length(razon) <= 500),
    desglose_json TEXT NOT NULL CHECK (json_valid(desglose_json)),
    familias_json TEXT NOT NULL CHECK (json_valid(familias_json)),
    eventos_json TEXT NOT NULL CHECK (json_valid(eventos_json)),
    advertencias_json TEXT NOT NULL CHECK (json_valid(advertencias_json)),
    estado_revision TEXT NOT NULL DEFAULT 'pendiente' CHECK (estado_revision IN ('pendiente', 'aceptado', 'descartado')),
    CHECK ((origen = 'propuesto' AND motivo_rechazo IS NULL AND nivel IS NOT NULL)
        OR (origen = 'rechazado' AND motivo_rechazo IS NOT NULL))
);
CREATE INDEX idx_candidatos_generacion ON candidatos (generacion_id, origen, puntuacion);
