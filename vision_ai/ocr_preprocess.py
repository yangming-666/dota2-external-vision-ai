from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from PIL import Image, ImageFilter, ImageOps

OCRPreprocessMode = Literal["none", "contrast", "threshold", "invert_threshold"]


@dataclass(frozen=True)
class OCRPreprocessConfig:
    mode: OCRPreprocessMode = "none"
    scale: int = 3
    threshold: int = 180


def preprocess_ocr_crop(image: Image.Image, config: OCRPreprocessConfig) -> Image.Image:
    if config.mode == "none":
        return image.convert("RGB")

    scale = max(1, int(config.scale))
    target = image.convert("L")
    if scale > 1:
        target = target.resize((target.width * scale, target.height * scale), Image.Resampling.LANCZOS)
    target = ImageOps.autocontrast(target)

    if config.mode == "contrast":
        return target.convert("RGB")

    target = target.filter(ImageFilter.SHARPEN)
    threshold = max(0, min(255, int(config.threshold)))
    if config.mode == "threshold":
        binary = target.point(lambda value: 255 if value >= threshold else 0, mode="1")
        return binary.convert("RGB")
    if config.mode == "invert_threshold":
        binary = target.point(lambda value: 0 if value >= threshold else 255, mode="1")
        return binary.convert("RGB")
    raise ValueError(f"Unknown OCR preprocess mode: {config.mode}")
