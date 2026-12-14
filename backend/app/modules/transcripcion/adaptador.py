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
    probabilidad: float | None = None


@dataclass(frozen=True)
class SegmentoBruto:
    inicio_ms: int
    fin_ms: int
    texto: str
    palabras: tuple[PalabraBruta, ...] = field(default=())
    # Confianza que devuelve el motor para la ventana de decodificación del segmento (D-094). None si no se conoce.
    avg_logprob: float | None = None
    no_speech_prob: float | None = None


@dataclass(frozen=True)
class ResultadoTranscripcion:
    idioma: str
    probabilidad_idioma: float
    segmentos: list[SegmentoBruto]


def _probabilidad(valor: float | None) -> float | None:
    """Limita una probabilidad al rango [0, 1] que exige la base. Un valor que no es un número se descarta."""
    if valor is None or valor != valor:
        return None
    return min(1.0, max(0.0, float(valor)))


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
                    probabilidad=_probabilidad(p.probability),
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
                        avg_logprob=float(segmento.avg_logprob),
                        no_speech_prob=_probabilidad(segmento.no_speech_prob),
                    )
                )
            if duracion_s > 0:
                progreso(min(99, int(100 * segmento.end / duracion_s)))
        return ResultadoTranscripcion(
            idioma=str(info.language),
            probabilidad_idioma=float(info.language_probability),
            segmentos=segmentos,
        )
