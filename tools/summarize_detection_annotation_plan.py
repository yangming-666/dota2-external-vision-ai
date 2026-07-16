from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

ANNOTATION_PLAN_FORMAT = "detection_annotation_plan_v1"
DEFAULT_LABELS = ["enemy_hero", "ally_hero", "lane_creep", "tower", "courier", "neutral_creep"]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Summarize a focused detection annotation plan from detection_manifest_v1."
    )
    parser.add_argument("--manifest", type=Path, required=True, help="Input detection_manifest_v1 JSON.")
    parser.add_argument("--out", type=Path, default=Path("docs/detection_annotation_plan.json"))
    parser.add_argument("--target-label", action="append", default=None, help="Target label. Can be repeated.")
    parser.add_argument("--min-labeled-items", type=int, default=20)
    parser.add_argument("--max-frames", type=int, default=50)
    return parser.parse_args()


def load_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict):
        raise ValueError(f"{path} must contain a JSON object.")
    return data


def annotation_count(item: dict[str, Any]) -> int:
    annotations = item.get("annotations", [])
    return len([value for value in annotations if isinstance(value, dict)]) if isinstance(annotations, list) else 0


def item_sort_key(item: dict[str, Any]) -> tuple[int, int, str]:
    source_frame = item.get("source_frame")
    enemy_count = 0
    frame_index = 0
    if isinstance(source_frame, dict):
        state_summary = source_frame.get("state_summary")
        if isinstance(state_summary, dict):
            value = state_summary.get("enemy_candidates_count")
            if isinstance(value, int) and not isinstance(value, bool):
                enemy_count = value
        index_value = source_frame.get("index", item.get("id", 0))
    else:
        index_value = item.get("id", 0)
    try:
        frame_index = int(index_value)
    except (TypeError, ValueError):
        frame_index = 0
    return (-enemy_count, frame_index, str(item.get("image", "")))


def frame_task(item: dict[str, Any], manifest_dir: Path) -> dict[str, Any]:
    image = str(item.get("image", ""))
    image_path = manifest_dir / image
    return {
        "item_id": item.get("id"),
        "image": image,
        "image_exists": image_path.is_file(),
        "annotation_count": annotation_count(item),
        "source_frame_index": item.get("source_frame", {}).get("index")
        if isinstance(item.get("source_frame"), dict)
        else None,
        "enemy_candidates_count": (
            item.get("source_frame", {}).get("state_summary", {}).get("enemy_candidates_count")
            if isinstance(item.get("source_frame"), dict)
            and isinstance(item.get("source_frame", {}).get("state_summary"), dict)
            else None
        ),
    }


def summarize_detection_annotation_plan(
    manifest_path: Path,
    target_labels: list[str] | None = None,
    min_labeled_items: int = 20,
    max_frames: int = 50,
) -> dict[str, Any]:
    if min_labeled_items <= 0:
        raise ValueError("min_labeled_items must be positive.")
    if max_frames <= 0:
        raise ValueError("max_frames must be positive.")
    manifest = load_json(manifest_path)
    if manifest.get("format") != "detection_manifest_v1":
        raise ValueError(f"{manifest_path} must be a detection_manifest_v1 manifest.")
    items = [item for item in manifest.get("items", []) if isinstance(item, dict)]
    labeled_items = [item for item in items if annotation_count(item) > 0]
    unlabeled_items = [item for item in items if annotation_count(item) == 0]
    labels = target_labels or DEFAULT_LABELS
    planned = sorted(unlabeled_items, key=item_sort_key)[:max_frames]
    needed = max(0, min_labeled_items - len(labeled_items))
    status = "ready_for_detector_eval" if needed == 0 else "needs_annotation"
    if not items:
        status = "missing_frames"
    return {
        "format": ANNOTATION_PLAN_FORMAT,
        "valid": True,
        "status": status,
        "source_manifest": manifest_path.as_posix(),
        "target_labels": labels,
        "min_labeled_items": min_labeled_items,
        "max_frames": max_frames,
        "item_count": len(items),
        "labeled_item_count": len(labeled_items),
        "unlabeled_item_count": len(unlabeled_items),
        "annotation_count": sum(annotation_count(item) for item in items),
        "needed_labeled_item_count": needed,
        "planned_frame_count": len(planned),
        "planned_frames": [frame_task(item, manifest_path.parent) for item in planned],
        "next_action": {
            "kind": "label_in_cvat" if status == "needs_annotation" else status,
            "command": "Open dataset/cvat_frames/images in CVAT and export CVAT for images XML to dataset/cvat_annotations.xml"
            if status == "needs_annotation"
            else None,
            "reason": (
                f"Label at least {needed} more frame(s) before RF-DETR evaluation."
                if status == "needs_annotation"
                else "Detection dataset has enough labeled frames for the current small-sample gate."
            ),
        },
    }


def main() -> None:
    args = parse_args()
    summary = summarize_detection_annotation_plan(
        args.manifest, args.target_label, args.min_labeled_items, args.max_frames
    )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {args.out}")


if __name__ == "__main__":
    main()
