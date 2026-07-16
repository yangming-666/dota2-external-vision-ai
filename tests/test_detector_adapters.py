from __future__ import annotations

import sys
from pathlib import Path

import pytest
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from vision_ai.detection import NullDetector, StaticDetector
from vision_ai.detectors import MMDetectionAdapter, RFDETRAdapter, YOLOXAdapter, create_detector


def test_create_detector_builds_null_and_static_adapters() -> None:
    null = create_detector("null")
    static = create_detector(
        "static",
        {
            "detections": [
                {"bbox": [1, 2, 3, 4], "label": "enemy_hero", "confidence": 0.9},
            ]
        },
    )

    assert isinstance(null, NullDetector)
    assert isinstance(static, StaticDetector)
    assert static.detect(Image.new("RGB", (10, 10)))[0].label == "enemy_hero"


def test_create_detector_rejects_unknown_adapter() -> None:
    with pytest.raises(ValueError, match="Unknown detector adapter"):
        create_detector("unknown")


def test_external_detector_adapters_are_explicit_stubs() -> None:
    frame = Image.new("RGB", (10, 10))
    for cls in (MMDetectionAdapter, RFDETRAdapter, YOLOXAdapter):
        detector = cls({"model": "placeholder"})
        with pytest.raises(NotImplementedError, match=cls.framework_name):
            detector.detect(frame)
