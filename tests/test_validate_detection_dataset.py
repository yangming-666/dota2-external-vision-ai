from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.validate_detection_dataset import validate_manifest


def write_manifest(path: Path, manifest: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(manifest), encoding="utf-8")


def valid_manifest(tmp_path: Path) -> Path:
    root = tmp_path / "dataset"
    image_dir = root / "images"
    image_dir.mkdir(parents=True)
    (image_dir / "frame.png").write_bytes(b"png")
    path = root / "detection_manifest.json"
    write_manifest(
        path,
        {
            "format": "detection_manifest_v1",
            "labels": ["enemy_hero"],
            "items": [
                {
                    "id": 1,
                    "image": "images/frame.png",
                    "width": 100,
                    "height": 80,
                    "annotations": [{"label": "enemy_hero", "bbox": [10, 20, 30, 40]}],
                }
            ],
        },
    )
    return path


def test_validate_manifest_accepts_valid_dataset(tmp_path: Path) -> None:
    summary = validate_manifest(valid_manifest(tmp_path))

    assert summary["valid"] is True
    assert summary["image_count"] == 1
    assert summary["annotation_count"] == 1
    assert summary["error_count"] == 0


def test_validate_manifest_reports_missing_image_and_bad_bbox(tmp_path: Path) -> None:
    path = tmp_path / "dataset" / "detection_manifest.json"
    write_manifest(
        path,
        {
            "format": "detection_manifest_v1",
            "labels": ["enemy_hero"],
            "items": [
                {
                    "id": 1,
                    "image": "images/missing.png",
                    "width": 100,
                    "height": 80,
                    "annotations": [{"label": "enemy_hero", "bbox": [90, 20, 30, 40]}],
                }
            ],
        },
    )

    summary = validate_manifest(path)
    codes = {issue["code"] for issue in summary["issues"]}

    assert summary["valid"] is False
    assert "missing_image_file" in codes
    assert "bbox_out_of_bounds" in codes


def test_validate_manifest_warns_for_missing_dimensions(tmp_path: Path) -> None:
    root = tmp_path / "dataset"
    image_dir = root / "images"
    image_dir.mkdir(parents=True)
    (image_dir / "frame.png").write_bytes(b"png")
    path = root / "detection_manifest.json"
    write_manifest(
        path,
        {
            "format": "detection_manifest_v1",
            "labels": ["enemy_hero"],
            "items": [
                {
                    "id": 1,
                    "image": "images/frame.png",
                    "annotations": [{"label": "enemy_hero", "bbox": [10, 20, 30, 40]}],
                }
            ],
        },
    )

    summary = validate_manifest(path)

    assert summary["valid"] is True
    assert summary["warning_count"] == 1
    assert summary["issues"][0]["code"] == "missing_image_dimensions"
