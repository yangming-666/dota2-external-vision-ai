from __future__ import annotations

from typing import Any

from ..detection import Detection, Detector, NullDetector, StaticDetector
from ..types import Rect
from .mmdetection_adapter import MMDetectionAdapter
from .rfdetr_adapter import RFDETRAdapter
from .yolox_adapter import YOLOXAdapter


def create_detector(name: str, config: dict[str, Any] | None = None) -> Detector:
    normalized = name.lower().strip()
    config = config or {}
    if normalized in {"null", "none"}:
        return NullDetector()
    if normalized == "static":
        detections = tuple(
            Detection(
                Rect(*item["bbox"]),
                str(item["label"]),
                float(item.get("confidence", 1.0)),
                str(item.get("source", "static")),
            )
            for item in config.get("detections", [])
        )
        return StaticDetector(detections)
    if normalized in {"mmdetection", "mmdet"}:
        return MMDetectionAdapter(config)
    if normalized in {"rfdetr", "rf-detr"}:
        return RFDETRAdapter(config)
    if normalized == "yolox":
        return YOLOXAdapter(config)
    raise ValueError(f"Unknown detector adapter: {name}")
