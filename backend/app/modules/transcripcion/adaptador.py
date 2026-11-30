"""Adaptador de faster-whisper (D-084). Es el único archivo que importa la biblioteca.

El resto del módulo trabaja con `SegmentoBruto`, `PalabraBruta` y `ResultadoTranscripcion`. Así un motor distinto solo
necesita otro adaptador con la misma forma de `transcribir`.

Con `word_timestamps` el motor da tiempos por palabra. Son la base de los bloques SRT, porque los tiempos por segmento
pueden abarcar varios minutos de silencio o música.
"""

from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

FRECUENCIA = 16000
TAMANO_HAZ = 5


@dataclass(frozen=True)
class PalabraBruta:
    inicio_ms: int
    fin_ms: int
    texto: str


@dataclass(frozen=True)
class SegmentoBruto:
    inicio_ms: int
    fin_ms: int
    texto: str
    palabras: tuple[PalabraBruta, ...] = field(default=())


@dataclass(frozen=True)
class ResultadoTranscripcion:
    idioma: str
    probabilidad_idioma: float
    segmentos: list[SegmentoBruto]


class AdaptadorFasterWhisper:
    """Carga un modelo convertido a CTranslate2 en CPU, con cuantización INT8.

    `condicionar_texto_previo` pasa a faster-whisper el parámetro del mismo nombre. Con `True` (valor del motor) el texto
    anterior condiciona al siguiente segmento. Con `False` se reducen los bucles de repetición, a costa de perder contexto.
    """

    def __init__(self, ruta_modelo: Path, hilos: int, condicionar_texto_previo: bool = True) -> None:
        from faster_whisper import WhisperModel

        self._condicionar = condicionar_texto_previo
        self._modelo = WhisperModel(
            str(ruta_modelo),
            device="cpu",
            compute_type="int8",
            cpu_threads=hilos,
            num_workers=1,
            local_files_only=True,
        )

    def transcribir(
        self,
        audio: np.ndarray,
        progreso: Callable[[int], None],
        cancelado: Callable[[], None],
    ) -> ResultadoTranscripcion:
        """Transcribe el audio. `cancelado` debe lanzar una excepción si el trabajo se cancela."""
        duracion_s = audio.size / FRECUENCIA
        generador, info = self._modelo.transcribe(
            audio,
            language=None,
            beam_size=TAMANO_HAZ,
            vad_filter=True,
            word_timestamps=True,
            condition_on_previous_text=self._condicionar,
        )
        segmentos: list[SegmentoBruto] = []
        for segmento in generador:
            cancelado()
            texto = segmento.text.strip()
            palabras = tuple(
                PalabraBruta(
                    inicio_ms=max(0, round(p.start * 1000)),
                    fin_ms=max(0, round(p.end * 1000)),
                    texto=p.word.strip(),
                )
                for p in (segmento.words or ())
                if p.word.strip()
            )
            if texto:
                segmentos.append(
                    SegmentoBruto(
                        inicio_ms=max(0, round(segmento.start * 1000)),
                        fin_ms=max(0, round(segmento.end * 1000)),
                        texto=texto,
                        palabras=palabras,
                    )
                )
            if duracion_s > 0:
                progreso(min(99, int(100 * segmento.end / duracion_s)))
        return ResultadoTranscripcion(
            idioma=str(info.language),
            probabilidad_idioma=float(info.language_probability),
            segmentos=segmentos,
        )
