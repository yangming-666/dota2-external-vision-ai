from __future__ import annotations

from typing import Any

from PIL import Image

from ..ocr import OCRResult
from ..types import Rect


class ExternalOCRAdapter:
    framework_name = "external OCR"
    install_hint = ""

    def __init__(self, config: dict[str, Any] | None = None) -> None:
        self.config = config or {}

    def read(self, image: Image.Image, roi: Rect | None = None) -> tuple[OCRResult, ...]:
        raise NotImplementedError(
            f"{self.framework_name} adapter is a boundary stub. "
            f"Install and wire the upstream OCR framework before using it. {self.install_hint}".strip()
        )


def crop_roi(image: Image.Image, roi: Rect | None) -> Image.Image:
    if roi is None:
        return image
    return image.crop((roi.x, roi.y, roi.x + roi.width, roi.y + roi.height))


def points_to_rect(points: Any) -> Rect | None:
    if not isinstance(points, (list, tuple)) or not points:
        return None
    xs: list[float] = []
    ys: list[float] = []
    for point in points:
        if not isinstance(point, (list, tuple)) or len(point) < 2:
            continue
        x, y = point[0], point[1]
        if isinstance(x, (int, float)) and isinstance(y, (int, float)):
            xs.append(float(x))
            ys.append(float(y))
    if not xs or not ys:
        return None
    min_x = int(min(xs))
    min_y = int(min(ys))
    max_x = int(max(xs))
    max_y = int(max(ys))
    return Rect(x=min_x, y=min_y, width=max(1, max_x - min_x), height=max(1, max_y - min_y))
