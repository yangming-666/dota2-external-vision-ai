from __future__ import annotations

from typing import Any

from PIL import Image

from ..ocr import OCRResult
from ..types import Rect
from .base_adapter import ExternalOCRAdapter, crop_roi, points_to_rect


class RapidOCRAdapter(ExternalOCRAdapter):
    framework_name = "RapidOCR"
    install_hint = "Preferred for lightweight ONNXRuntime OCR experiments after ROI extraction is stable."

    def __init__(self, config: dict[str, Any] | None = None) -> None:
        super().__init__(config)
        self._engine: Any | None = None

    def _load_engine(self) -> Any:
        if self._engine is None:
            try:
                from rapidocr import RapidOCR  # type: ignore[import-not-found]
            except ImportError as exc:
                raise RuntimeError(
                    "RapidOCR is not installed. Install optional OCR dependencies with "
                    "`pip install rapidocr onnxruntime` before using engine=rapidocr."
                ) from exc
            kwargs = self.config.get("init_kwargs", {})
            if not isinstance(kwargs, dict):
                raise ValueError("RapidOCR config init_kwargs must be a JSON object.")
            self._engine = RapidOCR(**kwargs)
        return self._engine

    def read(self, image: Image.Image, roi: Rect | None = None) -> tuple[OCRResult, ...]:
        engine = self._load_engine()
        target = crop_roi(image, roi)
        result = engine(target)
        return parse_rapidocr_result(result)


def parse_rapidocr_result(result: Any) -> tuple[OCRResult, ...]:
    if result is None:
        return ()

    if hasattr(result, "txts") and hasattr(result, "scores"):
        texts_value = result.txts if result.txts is not None else []
        scores_value = result.scores if result.scores is not None else []
        boxes_value = getattr(result, "boxes", None)
        texts = list(texts_value)
        scores = list(scores_value)
        boxes = list(boxes_value) if boxes_value is not None else []
        return tuple(
            OCRResult(
                text=str(text),
                confidence=float(scores[index]) if index < len(scores) else 0.0,
                bbox=points_to_rect(boxes[index]) if index < len(boxes) else None,
                source="rapidocr",
            )
            for index, text in enumerate(texts)
        )

    if isinstance(result, tuple) and result:
        return parse_rapidocr_result(result[0])

    if isinstance(result, list):
        parsed: list[OCRResult] = []
        for item in result:
            parsed_item = parse_rapidocr_item(item)
            if parsed_item is not None:
                parsed.append(parsed_item)
        return tuple(parsed)

    return ()


def parse_rapidocr_item(item: Any) -> OCRResult | None:
    if isinstance(item, dict):
        text = item.get("text") or item.get("txt") or item.get("rec_text")
        confidence = item.get("confidence") or item.get("score") or item.get("rec_score") or 0.0
        bbox = item.get("bbox") or item.get("box") or item.get("points")
        if text is None:
            return None
        return OCRResult(str(text), float(confidence), points_to_rect(bbox), "rapidocr")

    if isinstance(item, (list, tuple)):
        if len(item) >= 3 and isinstance(item[1], str):
            return OCRResult(str(item[1]), float(item[2]), points_to_rect(item[0]), "rapidocr")
        if len(item) >= 2 and isinstance(item[1], (list, tuple)) and item[1]:
            text = item[1][0]
            confidence = item[1][1] if len(item[1]) > 1 else 0.0
            return OCRResult(str(text), float(confidence), points_to_rect(item[0]), "rapidocr")
    return None
