from __future__ import annotations

import json
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.export_detection_overlays import export_overlays


def write_manifest_and_predictions(root: Path) -> tuple[Path, Path]:
    image_dir = root / "images"
    image_dir.mkdir(parents=True)
    Image.new("RGB", (40, 40), "black").save(image_dir / "frame.png")
    manifest_path = root / "detection_manifest.json"
    predictions_path = root / "detection_predictions.json"
    manifest_path.write_text(
        json.dumps(
            {
                "format": "detection_manifest_v1",
                "items": [
                    {
                        "id": "frame_000000",
                        "image": "images/frame.png",
                        "annotations": [{"label": "enemy_hero", "bbox": [5, 5, 10, 10]}],
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    predictions_path.write_text(
        json.dumps(
            {
                "predictions": [
                    {"item_id": "frame_000000", "label": "enemy_hero", "bbox": [20, 20, 10, 10], "confidence": 0.9}
                ]
            }
        ),
        encoding="utf-8",
    )
    return manifest_path, predictions_path


def test_export_overlays_writes_manifest_and_png(tmp_path: Path) -> None:
    manifest_path, predictions_path = write_manifest_and_predictions(tmp_path / "dataset")
    out_dir = tmp_path / "overlays"

    manifest = export_overlays(manifest_path, predictions_path, out_dir, backend="pil")

    assert manifest["format"] == "detection_overlays_v1"
    assert manifest["overlay_count"] == 1
    assert manifest["overlays"] == [
        {
            "item_id": "frame_000000",
            "source_image": str(tmp_path / "dataset" / "images" / "frame.png"),
            "overlay_image": "images/frame_000000.png",
            "ground_truth_count": 1,
            "prediction_count": 1,
        }
    ]
    assert (out_dir / "manifest.json").is_file()
    overlay = Image.open(out_dir / "images" / "frame_000000.png").convert("RGB")
    assert overlay.getpixel((5, 15)) == (0, 220, 0)
    assert overlay.getpixel((20, 30)) == (255, 80, 40)


def test_export_overlays_supports_supervision_backend(tmp_path: Path) -> None:
    manifest_path, predictions_path = write_manifest_and_predictions(tmp_path / "dataset")
    out_dir = tmp_path / "overlays"

    manifest = export_overlays(manifest_path, predictions_path, out_dir, backend="supervision")

    assert manifest["backend"] == "supervision"
    assert manifest["overlay_count"] == 1
    assert (out_dir / "images" / "frame_000000.png").is_file()


def test_export_overlays_applies_confidence_threshold(tmp_path: Path) -> None:
    manifest_path, predictions_path = write_manifest_and_predictions(tmp_path / "dataset")
    out_dir = tmp_path / "overlays"

    manifest = export_overlays(manifest_path, predictions_path, out_dir, confidence_threshold=0.95)

    assert manifest["overlays"][0]["prediction_count"] == 0
