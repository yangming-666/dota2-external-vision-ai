from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.build_detection_dataset import build_dataset_manifest


def write_frames_manifest(root: Path) -> Path:
    images = root / "images"
    images.mkdir(parents=True)
    (images / "frame_000000.png").write_bytes(b"0")
    (images / "frame_000005.png").write_bytes(b"5")
    manifest = {
        "source_observations": "../observations/observations.jsonl",
        "every": 5,
        "frames": [
            {"index": 0, "timestamp": 1.0, "exported_image": "images/frame_000000.png"},
            {"index": 5, "timestamp": 2.0, "exported_image": "images/frame_000005.png"},
        ],
    }
    path = root / "manifest.json"
    path.write_text(json.dumps(manifest), encoding="utf-8")
    return path


def test_build_dataset_manifest_without_annotations(tmp_path: Path) -> None:
    frames_manifest = write_frames_manifest(tmp_path / "cvat_frames")
    out = tmp_path / "dataset" / "detection_manifest.json"

    manifest = build_dataset_manifest(frames_manifest, out)

    assert manifest["format"] == "detection_manifest_v1"
    assert manifest["labels"] == []
    assert len(manifest["items"]) == 2
    assert manifest["items"][0]["annotations"] == []
    assert out.is_file()


def test_build_dataset_manifest_with_cvat_xml_boxes(tmp_path: Path) -> None:
    frames_manifest = write_frames_manifest(tmp_path / "cvat_frames")
    cvat_xml = tmp_path / "annotations.xml"
    cvat_xml.write_text(
        """<?xml version="1.0" encoding="utf-8"?>
<annotations>
  <image id="0" name="images/frame_000000.png" width="100" height="100">
    <box label="enemy_hero" xtl="10" ytl="20" xbr="50" ybr="70" />
  </image>
</annotations>
""",
        encoding="utf-8",
    )
    out = tmp_path / "dataset" / "detection_manifest.json"

    manifest = build_dataset_manifest(frames_manifest, out, cvat_xml)

    assert manifest["labels"] == ["enemy_hero"]
    assert manifest["items"][0]["annotations"] == [
        {"label": "enemy_hero", "bbox": [10.0, 20.0, 40.0, 50.0], "source": "cvat_xml"}
    ]
    assert manifest["items"][1]["annotations"] == []
