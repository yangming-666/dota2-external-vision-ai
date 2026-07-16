from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import tools.export_detection_predictions as export_module  # noqa: E402
from tools.export_detection_predictions import export_predictions


def write_manifest(path: Path) -> None:
    image_dir = path.parent / "images"
    image_dir.mkdir(parents=True)
    Image.new("RGB", (20, 20), "black").save(image_dir / "frame.png")
    path.write_text(
        json.dumps(
            {
                "format": "detection_manifest_v1",
                "items": [
                    {
                        "id": 1,
                        "image": "images/frame.png",
                        "annotations": [{"label": "enemy_hero", "bbox": [1, 2, 3, 4]}],
                    }
                ],
            }
        ),
        encoding="utf-8",
    )


def test_export_predictions_uses_static_detector(tmp_path: Path) -> None:
    manifest_path = tmp_path / "dataset" / "detection_manifest.json"
    out_path = tmp_path / "dataset" / "detection_predictions.json"
    write_manifest(manifest_path)

    output = export_predictions(
        manifest_path,
        out_path,
        "static",
        {"detections": [{"bbox": [1, 2, 3, 4], "label": "enemy_hero", "confidence": 0.9, "source": "test"}]},
    )

    assert output["format"] == "detection_predictions_v1"
    assert output["engine"] == "static"
    assert output["prediction_count"] == 1
    assert output["predictions"] == [
        {
            "item_id": "1",
            "label": "enemy_hero",
            "bbox": [1, 2, 3, 4],
            "confidence": 0.9,
            "source": "test",
        }
    ]
    assert out_path.is_file()


def test_export_predictions_applies_confidence_threshold(tmp_path: Path) -> None:
    manifest_path = tmp_path / "dataset" / "detection_manifest.json"
    out_path = tmp_path / "dataset" / "detection_predictions.json"
    write_manifest(manifest_path)

    output = export_predictions(
        manifest_path,
        out_path,
        "static",
        {
            "detections": [
                {"bbox": [1, 2, 3, 4], "label": "enemy_hero", "confidence": 0.4},
                {"bbox": [5, 6, 7, 8], "label": "enemy_hero", "confidence": 0.8},
            ]
        },
        confidence_threshold=0.5,
    )

    assert output["prediction_count"] == 1
    assert output["predictions"][0]["bbox"] == [5, 6, 7, 8]


def test_export_predictions_can_skip_missing_optional_engine(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    manifest_path = tmp_path / "dataset" / "detection_manifest.json"
    out_path = tmp_path / "dataset" / "detection_predictions.json"
    write_manifest(manifest_path)

    class MissingDetector:
        def detect(self, *_args):
            raise NotImplementedError("RF-DETR adapter is a boundary stub.")

    monkeypatch.setattr(export_module, "create_detector", lambda *_args: MissingDetector())

    output = export_predictions(manifest_path, out_path, "rfdetr", allow_missing_engine=True)

    assert output["format"] == "detection_predictions_v1"
    assert output["status"] == "skipped_missing_engine"
    assert output["valid"] is True
    assert output["prediction_count"] == 0
    assert output["install_command"] == "pip install rfdetr"
    assert out_path.is_file()
