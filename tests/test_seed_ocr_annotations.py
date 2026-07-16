from __future__ import annotations

import json
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.build_ocr_samples import build_ocr_samples_manifest
from tools.seed_ocr_annotations import seed_ocr_annotations


def write_config(path: Path) -> None:
    path.write_text(
        json.dumps(
            {
                "capture": {"source": "dota_window", "window_title": "Dota 2"},
                "perception": {
                    "rois": {
                        "health_bar": [400, 900, 600, 30],
                        "mana_bar": [400, 935, 600, 24],
                        "center_play_area": [0, 80, 1920, 800],
                        "minimap": [0, 800, 280, 280],
                    }
                },
                "strategy": {},
                "input": {"backend": "dry_run"},
                "safety": {},
            }
        ),
        encoding="utf-8",
    )


def test_seed_ocr_annotations_from_hud_config(tmp_path: Path) -> None:
    config = tmp_path / "config.local.json"
    image = tmp_path / "calibration_screenshot.png"
    out = tmp_path / "ocr_annotations.json"
    write_config(config)
    Image.new("RGB", (1920, 1080), "black").save(image)

    manifest = seed_ocr_annotations(config, image, out)
    fields = {sample["field"] for sample in manifest["samples"]}

    assert manifest["format"] == "ocr_annotations_v1"
    assert manifest["source_config"] == "config.local.json"
    assert "hero_level" in fields
    assert "health_value" in fields
    assert "mana_value" in fields
    assert "ability_6_cooldown" in fields
    assert "item_6_quantity" in fields
    assert "gold" in fields
    assert all(sample["expected_text"] == "" for sample in manifest["samples"])
    assert all(sample["needs_manual_label"] is True for sample in manifest["samples"])
    assert out.is_file()


def test_seed_ocr_annotations_clamps_to_image_bounds(tmp_path: Path) -> None:
    config = tmp_path / "config.local.json"
    image = tmp_path / "calibration_screenshot.png"
    out = tmp_path / "ocr_annotations.json"
    write_config(config)
    Image.new("RGB", (500, 950), "black").save(image)

    manifest = seed_ocr_annotations(config, image, out)

    for sample in manifest["samples"]:
        x, y, width, height = sample["roi"]
        assert x >= 0
        assert y >= 0
        assert width > 0
        assert height > 0
        assert x + width <= 500
        assert y + height <= 950


def test_seeded_annotations_feed_build_ocr_samples(tmp_path: Path) -> None:
    config = tmp_path / "config.local.json"
    image = tmp_path / "calibration_screenshot.png"
    annotations = tmp_path / "ocr_annotations.json"
    samples = tmp_path / "dataset" / "ocr_samples.json"
    write_config(config)
    Image.new("RGB", (1920, 1080), "black").save(image)
    seeded = seed_ocr_annotations(config, image, annotations)
    for sample in seeded["samples"]:
        sample["expected_text"] = "0"
        sample["needs_manual_label"] = False
    annotations.write_text(json.dumps(seeded), encoding="utf-8")

    manifest = build_ocr_samples_manifest(annotations, samples)

    assert manifest["format"] == "ocr_samples_v1"
    assert len(manifest["samples"]) > 10
    assert all(sample["image_exists"] is True for sample in manifest["samples"])
