"""Parámetros del análisis de contexto visual (D-103). Único lugar con frecuencias, tamaños y umbrales.

Dos versiones independientes:
- `VERSION_MUESTREO`: cómo se miden los fotogramas. Si cambia, hay que volver a analizar el video.
- `VERSION_CLASIFICADOR`: cómo se convierten las medidas en contextos. Si cambia, los análisis guardados se
  reclasifican al leerlos, sin volver a abrir el video (las medidas por muestra están guardadas).

Los umbrales salen de Warzone y Warzone2 (diagnóstico del 2026-12-14 y medidas de D-103): un solo juego, una interfaz
en español y 720p. Son provisionales. En otro juego o con el HUD oculto, el clasificador responde `desconocido`.
"""

from dataclasses import asdict, dataclass

VERSION_MUESTREO = "1.0.0"
VERSION_CLASIFICADOR = "1.0.0"

# Zonas en fracción del fotograma (x0, y0, x1, y1). Las cuatro esquinas son los lugares habituales del HUD (minimapa,
# munición, marcador). El clasificador elige la esquina con HUD persistente; no asume una esquina concreta.
ZONAS_ESQUINA = {
    "superior_izquierda": (0.00, 0.03, 0.17, 0.33),
    "superior_derecha": (0.83, 0.03, 1.00, 0.33),
    "inferior_izquierda": (0.00, 0.67, 0.17, 0.97),
    "inferior_derecha": (0.80, 0.80, 1.00, 0.98),
}
ZONA_CENTRO = (0.30, 0.30, 0.70, 0.70)


@dataclass(frozen=True)
class ParametrosContexto:
    # Muestreo: una imagen cada `intervalo_ms`, reducida a `ancho` píxeles. FFmpeg la entrega por tubería.
    intervalo_ms: int = 1000
    ancho: int = 320
    ancho_movimiento: int = 160
    bloque_ms: int = 300_000  # Se decodifica por bloques de 5 min: el progreso avanza y la cancelación responde.
    hilos_ffmpeg: int = 4
    canny_bajo: int = 80
    canny_alto: int = 160
    umbral_pixel_movimiento: int = 20

    def a_dict(self) -> dict:
        return asdict(self)


@dataclass(frozen=True)
class Umbrales:
    # Negro: brillo y contraste mínimos.
    brillo_negro: float = 0.05
    desviacion_negra: float = 0.04
    # HUD: densidad de bordes en la esquina del HUD. Gameplay de Warzone2: 0,23-0,34; menús 0,06-0,11; victoria 0.
    hud_presente: float = 0.18
    hud_claro: float = 0.22
    hud_ausente: float = 0.03
    # Un video "tiene HUD" si su mejor esquina supera `hud_presente` en esta fracción de muestras no negras y hay
    # movimiento típico de juego. Sin eso, solo se clasifica el negro: el resto queda `desconocido`.
    fraccion_hud_video: float = 0.40
    movimiento_medio_juego: float = 0.15
    # Movimiento casi nulo: menús y esperas de Warzone2 quedan por debajo de 0,06.
    movimiento_estatico: float = 0.06
    duracion_estatico_ms: int = 4_000
    duracion_menu_ms: int = 5_000
    duracion_resultados_ms: int = 3_000
    duracion_transporte_ms: int = 5_000
    duracion_transicion_ms: int = 6_000
    brillo_maximo_resultados: float = 0.30
    brillo_minimo_transporte: float = 0.35
    bordes_centro_transporte: float = 0.12

    def a_dict(self) -> dict:
        return asdict(self)


PARAMETROS = ParametrosContexto()
UMBRALES = Umbrales()
