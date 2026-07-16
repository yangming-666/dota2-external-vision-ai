from __future__ import annotations

from typing import Any

from ..ocr import NullOCRReader, OCRReader, OCRResult, StaticOCRReader
from ..types import Rect
from .paddleocr_adapter import PaddleOCRAdapter
from .rapidocr_adapter import RapidOCRAdapter
from .tesseract_adapter import TesseractAdapter


def create_ocr_reader(name: str, config: dict[str, Any] | None = None) -> OCRReader:
    normalized = name.lower().strip()
    config = config or {}
    if normalized in {"null", "none"}:
        return NullOCRReader()
    if normalized == "static":
        results = tuple(
            OCRResult(
                text=str(item.get("text", "")),
                confidence=float(item.get("confidence", 1.0)),
                bbox=Rect(*item["bbox"]) if "bbox" in item else None,
                source=str(item.get("source", "static")),
            )
            for item in config.get("results", [])
        )
        return StaticOCRReader(results)
    if normalized in {"paddleocr", "paddle"}:
        return PaddleOCRAdapter(config)
    if normalized in {"rapidocr", "rapid"}:
        return RapidOCRAdapter(config)
    if normalized in {"tesseract", "pytesseract"}:
        return TesseractAdapter(config)
    raise ValueError(f"Unknown OCR adapter: {name}")
