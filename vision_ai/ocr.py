from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from PIL import Image

from .types import Rect


@dataclass(frozen=True)
class OCRResult:
    text: str
    confidence: float
    bbox: Rect | None = None
    source: str = "unknown"


class OCRReader(Protocol):
    def read(self, image: Image.Image, roi: Rect | None = None) -> tuple[OCRResult, ...]:
        """Return OCR results for an image or an optional ROI."""


class NullOCRReader:
    def read(self, image: Image.Image, roi: Rect | None = None) -> tuple[OCRResult, ...]:
        return ()


class StaticOCRReader:
    def __init__(self, results: tuple[OCRResult, ...]) -> None:
        self._results = results

    def read(self, image: Image.Image, roi: Rect | None = None) -> tuple[OCRResult, ...]:
        if roi is None:
            return self._results
        return tuple(result for result in self._results if result.bbox is None or rect_intersects(result.bbox, roi))


def rect_intersects(a: Rect, b: Rect) -> bool:
    return not (a.x + a.width <= b.x or b.x + b.width <= a.x or a.y + a.height <= b.y or b.y + b.height <= a.y)


def best_numeric_result(results: tuple[OCRResult, ...], min_confidence: float = 0.0) -> OCRResult | None:
    candidates = [
        result
        for result in results
        if result.confidence >= min_confidence and result.text.strip().replace(".", "", 1).isdigit()
    ]
    if not candidates:
        return None
    return max(candidates, key=lambda result: result.confidence)
