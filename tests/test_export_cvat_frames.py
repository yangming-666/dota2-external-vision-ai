from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.export_cvat_frames import export_frames


def write_observation_sample(observations_dir: Path, count: int = 6) -> None:
    screenshot_dir = observations_dir / "screenshots"
    screenshot_dir.mkdir(parents=True)
    jsonl_path = observations_dir / "observations.jsonl"

    with jsonl_path.open("w", encoding="utf-8") as f:
        for index in range(count):
            screenshot_name = f"frame_{index:06d}.png"
            (screenshot_dir / screenshot_name).write_bytes(b"png-bytes")
            record = {
                "index": index,
                "timestamp": 1000.0 + index,
                "screenshot": screenshot_name,
                "state": {
                    "timestamp": 1000.0 + index,
                    "health_ratio": 0.7,
                    "mana_ratio": 0.4,
                    "hero": {"health_ratio": 0.7, "mana_ratio": 0.4, "confidence": 0.9},
                    "visible_enemies": [{"x": 1, "y": 2}],
                },
                "suggested_action": {"kind": "MOVE_CAMERA", "params": {"dx": 0, "dy": 0}},
            }
            f.write(json.dumps(record) + "\n")


def test_export_frames_copies_every_nth_frame_and_writes_manifest(tmp_path: Path) -> None:
    observations_dir = tmp_path / "observations"
    out_dir = tmp_path / "dataset" / "cvat_frames"
    observations_dir.mkdir()
    write_observation_sample(observations_dir)

    manifest = export_frames(observations_dir, out_dir, every=2)

    assert [frame["index"] for frame in manifest["frames"]] == [0, 2, 4]
    assert (out_dir / "images" / "frame_000000.png").read_bytes() == b"png-bytes"
    assert (out_dir / "images" / "frame_000002.png").is_file()
    assert (out_dir / "images" / "frame_000004.png").is_file()

    manifest_path = out_dir / "manifest.json"
    written_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert written_manifest == manifest
    assert written_manifest["every"] == 2
    assert written_manifest["source_observations"].endswith("observations.jsonl")
    assert written_manifest["frames"][0]["source_screenshot"] == "screenshots/frame_000000.png"
    assert written_manifest["frames"][0]["exported_image"] == "images/frame_000000.png"
    assert written_manifest["frames"][0]["state_summary"]["enemy_candidates_count"] == 1
    assert written_manifest["frames"][0]["action_summary"]["kind"] == "MOVE_CAMERA"


def test_export_frames_accepts_screenshots_prefix(tmp_path: Path) -> None:
    observations_dir = tmp_path / "observations"
    screenshot_dir = observations_dir / "screenshots"
    out_dir = tmp_path / "out"
    screenshot_dir.mkdir(parents=True)
    (screenshot_dir / "frame_000000.png").write_bytes(b"image")
    (observations_dir / "observations.jsonl").write_text(
        json.dumps(
            {
                "index": 0,
                "timestamp": 1.0,
                "screenshot": "screenshots/frame_000000.png",
            }
        )
        + "\n",
        encoding="utf-8",
    )

    manifest = export_frames(observations_dir, out_dir, every=1)

    assert manifest["frames"][0]["source_screenshot"] == "screenshots/frame_000000.png"
    assert (out_dir / "images" / "frame_000000.png").read_bytes() == b"image"
