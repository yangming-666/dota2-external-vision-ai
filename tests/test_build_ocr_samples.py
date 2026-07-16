from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.build_ocr_samples import build_ocr_samples_manifest


def write_annotations(path: Path, samples: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"samples": samples}), encoding="utf-8")


def test_build_ocr_samples_manifest_accepts_valid_sample(tmp_path: Path) -> None:
    screenshots = tmp_path / "observations" / "screenshots"
    screenshots.mkdir(parents=True)
    (screenshots / "frame_000001.png").write_bytes(b"png")
    annotations = tmp_path / "ocr_annotations.json"
    write_annotations(
        annotations,
        [
            {
                "image": "observations/screenshots/frame_000001.png",
                "field": "hero_level",
                "roi": [10, 20, 30, 40],
                "expected_text": "7",
                "visible": True,
            }
        ],
    )
    out = tmp_path / "dataset" / "ocr_samples.json"

    manifest = build_ocr_samples_manifest(annotations, out)

    assert manifest["format"] == "ocr_samples_v1"
    assert manifest["source_annotations"] == "../ocr_annotations.json"
    assert manifest["samples"] == [
        {
            "id": "000000_hero_level",
            "image": "../observations/screenshots/frame_000001.png",
            "field": "hero_level",
            "roi": [10, 20, 30, 40],
            "expected_text": "7",
            "visible": True,
            "source": "manual_annotation",
            "image_exists": True,
        }
    ]
    assert out.is_file()


def test_build_ocr_samples_manifest_rejects_invalid_roi(tmp_path: Path) -> None:
    annotations = tmp_path / "ocr_annotations.json"
    write_annotations(
        annotations,
        [
            {
                "image": "observations/screenshots/frame_000001.png",
                "field": "hero_level",
                "roi": [10, 20, 0, 40],
                "expected_text": "7",
                "visible": True,
            }
        ],
    )

    with pytest.raises(ValueError, match="width and height"):
        build_ocr_samples_manifest(annotations, tmp_path / "dataset" / "ocr_samples.json")


def test_build_ocr_samples_manifest_rejects_missing_required_field(tmp_path: Path) -> None:
    annotations = tmp_path / "ocr_annotations.json"
    write_annotations(
        annotations,
        [
            {
                "image": "observations/screenshots/frame_000001.png",
                "roi": [10, 20, 30, 40],
                "expected_text": "7",
                "visible": True,
            }
        ],
    )

    with pytest.raises(ValueError, match="field"):
        build_ocr_samples_manifest(annotations, tmp_path / "dataset" / "ocr_samples.json")


def test_build_ocr_samples_manifest_rejects_unlabeled_visible_sample(tmp_path: Path) -> None:
    annotations = tmp_path / "ocr_annotations.json"
    write_annotations(
        annotations,
        [
            {
                "image": "observations/screenshots/frame_000001.png",
                "field": "hero_level",
                "roi": [10, 20, 30, 40],
                "expected_text": "",
                "visible": True,
            }
        ],
    )

    with pytest.raises(ValueError, match="expected_text"):
        build_ocr_samples_manifest(annotations, tmp_path / "dataset" / "ocr_samples.json")


def test_build_ocr_samples_manifest_rejects_manual_label_flag(tmp_path: Path) -> None:
    annotations = tmp_path / "ocr_annotations.json"
    write_annotations(
        annotations,
        [
            {
                "image": "observations/screenshots/frame_000001.png",
                "field": "hero_level",
                "roi": [10, 20, 30, 40],
                "expected_text": "7",
                "visible": True,
                "needs_manual_label": True,
            }
        ],
    )

    with pytest.raises(ValueError, match="manual OCR label"):
        build_ocr_samples_manifest(annotations, tmp_path / "dataset" / "ocr_samples.json")
