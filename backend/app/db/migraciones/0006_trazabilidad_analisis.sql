-- Módulo analisis: trazabilidad de cada ejecución. Solo añade columnas anulables, así que las filas
-- anteriores quedan intactas con valores nulos. Revertir la migración equivale a restaurar la copia de
-- seguridad previa en data/backups/.
-- parametros_json: configuración con la que corrió el análisis (JSON canónico).
-- parametros_hash: SHA-256 de ese JSON. Permite comparar ejecuciones sin leer todo el JSON.
-- metricas_json: valores calculados sobre el video completo, por ejemplo el umbral de silencio.
ALTER TABLE analisis ADD COLUMN parametros_json TEXT CHECK (parametros_json IS NULL OR json_valid(parametros_json));
ALTER TABLE analisis ADD COLUMN parametros_hash TEXT CHECK (parametros_hash IS NULL OR length(parametros_hash) = 64);
ALTER TABLE analisis ADD COLUMN metricas_json TEXT CHECK (metricas_json IS NULL OR json_valid(metricas_json));
