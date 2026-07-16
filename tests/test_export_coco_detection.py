from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.export_coco_detection import export_coco_detection


def test_export_coco_detection_includes_categories_images_and_annotations(tmp_path: Path) -> None:
    manifest = {
        "name": "sample",
        "format": "detection_manifest_v1",
        "labels": ["tower", "enemy_hero"],
        "items": [
            {
                "id": 7,
                "image": "images/frame_000007.png",
                "width": 1280,
                "height": 720,
                "annotations": [{"label": "enemy_hero", "bbox": [10.0, 20.0, 40.0, 50.0], "source": "test"}],
            },
            {
                "id": 8,
                "image": "images/frame_000008.png",
                "annotations": [],
            },
        ],
    }
    input_path = tmp_path / "dataset" / "detection_manifest.json"
    out_path = tmp_path / "dataset" / "coco" / "annotations.json"
    input_path.parent.mkdir(parents=True)
    input_path.write_text(json.dumps(manifest), encoding="utf-8")

    coco = export_coco_detection(input_path, out_path)

    assert coco["categories"] == [
        {"id": 1, "name": "enemy_hero"},
        {"id": 2, "name": "tower"},
    ]
    assert coco["images"] == [
        {"id": 7, "file_name": "images/frame_000007.png", "width": 1280, "height": 720},
        {"id": 8, "file_name": "images/frame_000008.png", "width": 0, "height": 0},
    ]
    assert coco["annotations"] == [
        {
            "id": 1,
            "image_id": 7,
            "category_id": 1,
            "bbox": [10.0, 20.0, 40.0, 50.0],
            "area": 2000.0,
            "iscrowd": 0,
        }
    ]
    assert json.loads(out_path.read_text(encoding="utf-8")) == coco


def test_export_coco_detection_discovers_labels_from_annotations(tmp_path: Path) -> None:
    manifest = {
        "name": "sample",
        "format": "detection_manifest_v1",
        "labels": [],
        "items": [
            {
                "id": 1,
                "image": "images/frame_000001.png",
                "annotations": [{"label": "enemy_creep", "bbox": [1, 2, 3, 4]}],
            }
        ],
    }
    input_path = tmp_path / "detection_manifest.json"
    out_path = tmp_path / "annotations.json"
    input_path.write_text(json.dumps(manifest), encoding="utf-8")

    coco = export_coco_detection(input_path, out_path)

    assert coco["categories"] == [{"id": 1, "name": "enemy_creep"}]
    assert coco["annotations"][0]["category_id"] == 1
