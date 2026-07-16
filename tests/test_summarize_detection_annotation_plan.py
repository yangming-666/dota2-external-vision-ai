from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.summarize_detection_annotation_plan import summarize_detection_annotation_plan  # noqa: E402


def write_manifest(path: Path, annotations_per_item: list[list[dict]]) -> Path:
    image_dir = path.parent / "images"
    image_dir.mkdir(parents=True)
    items = []
    for index, item_annotations in enumerate(annotations_per_item):
        image = image_dir / f"frame_{index:06d}.png"
        image.write_bytes(b"png")
        items.append(
            {
                "id": index,
                "image": f"images/frame_{index:06d}.png",
                "source_frame": {"index": index, "state_summary": {"enemy_candidates_count": 3 - index}},
                "annotations": item_annotations,
            }
        )
    path.write_text(
        json.dumps({"format": "detection_manifest_v1", "labels": ["enemy_hero"], "items": items}),
        encoding="utf-8",
    )
    return path


def test_annotation_plan_prioritizes_unlabeled_frames(tmp_path: Path) -> None:
    manifest = write_manifest(tmp_path / "dataset" / "detection_manifest.json", [[], [], []])

    plan = summarize_detection_annotation_plan(manifest, min_labeled_items=2, max_frames=2)

    assert plan["format"] == "detection_annotation_plan_v1"
    assert plan["status"] == "needs_annotation"
    assert plan["needed_labeled_item_count"] == 2
    assert plan["planned_frame_count"] == 2
    assert [frame["item_id"] for frame in plan["planned_frames"]] == [0, 1]
    assert plan["target_labels"][0] == "enemy_hero"
    assert plan["next_action"]["kind"] == "label_in_cvat"


def test_annotation_plan_reports_ready_when_minimum_labeled_items_exist(tmp_path: Path) -> None:
    manifest = write_manifest(
        tmp_path / "dataset" / "detection_manifest.json",
        [[{"label": "enemy_hero", "bbox": [1, 2, 3, 4]}], [{"label": "tower", "bbox": [5, 6, 7, 8]}], []],
    )

    plan = summarize_detection_annotation_plan(manifest, min_labeled_items=2)

    assert plan["status"] == "ready_for_detector_eval"
    assert plan["needed_labeled_item_count"] == 0
    assert plan["labeled_item_count"] == 2


def test_annotation_plan_accepts_custom_target_labels(tmp_path: Path) -> None:
    manifest = write_manifest(tmp_path / "dataset" / "detection_manifest.json", [[]])

    plan = summarize_detection_annotation_plan(manifest, target_labels=["enemy_hero", "tower"])

    assert plan["target_labels"] == ["enemy_hero", "tower"]


def test_annotation_plan_rejects_wrong_manifest_format(tmp_path: Path) -> None:
    manifest = tmp_path / "detection_manifest.json"
    manifest.write_text(json.dumps({"format": "wrong"}), encoding="utf-8")

    with pytest.raises(ValueError, match="detection_manifest_v1"):
        summarize_detection_annotation_plan(manifest)
