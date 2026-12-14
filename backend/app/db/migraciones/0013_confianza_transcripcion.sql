-- Confianza del reconocimiento de voz por segmento y por palabra (D-094).
-- `avg_logprob` y `no_speech_prob` son los valores que devuelve faster-whisper para la ventana de decodificación de
-- cada segmento. `probabilidad` es la probabilidad de cada palabra. Todas las columnas admiten NULL: las
-- transcripciones guardadas antes de esta migración no tienen estos datos y no se reescriben.
ALTER TABLE segmentos_transcripcion ADD COLUMN avg_logprob REAL;
ALTER TABLE segmentos_transcripcion ADD COLUMN no_speech_prob REAL CHECK (no_speech_prob IS NULL OR (no_speech_prob >= 0 AND no_speech_prob <= 1));
ALTER TABLE palabras_transcripcion ADD COLUMN probabilidad REAL CHECK (probabilidad IS NULL OR (probabilidad >= 0 AND probabilidad <= 1));
