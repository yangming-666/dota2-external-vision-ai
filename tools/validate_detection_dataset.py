from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Validate detection_manifest_v1 before training/export.")
    parser.add_argument("--input", type=Path, required=True, help="Input detection_manifest.json.")
    parser.add_argument("--out", type=Path, default=None, help="Optional validation summary JSON.")
    return parser.parse_args()


def load_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict):
        raise ValueError(f"{path} must contain a JSON object.")
    return data


def numeric(value: Any) -> float | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    return None


def item_dimension(item: dict[str, Any], key: str) -> float | None:
    direct = numeric(item.get(key))
    if direct is not None and direct > 0:
        return direct
    source_frame = item.get("source_frame")
    if isinstance(source_frame, dict):
        nested = numeric(source_frame.get(key))
        if nested is not None and nested > 0:
            return nested
    return None


def add_issue(issues: list[dict[str, Any]], severity: str, code: str, message: str, item_id: Any = None) -> None:
    issue: dict[str, Any] = {"severity": severity, "code": code, "message": message}
    if item_id is not None:
        issue["item_id"] = item_id
    issues.append(issue)


def validate_bbox(
    bbox: Any,
    item: dict[str, Any],
    issues: list[dict[str, Any]],
    item_id: Any,
    annotation_index: int,
) -> None:
    if not isinstance(bbox, list) or len(bbox) != 4:
        add_issue(
            issues, "error", "invalid_bbox_shape", f"annotation {annotation_index} bbox must be [x,y,w,h]", item_id
        )
        return
    values = [numeric(value) for value in bbox]
    if any(value is None for value in values):
        add_issue(
            issues, "error", "invalid_bbox_value", f"annotation {annotation_index} bbox values must be numeric", item_id
        )
        return
    x, y, width, height = [float(value) for value in values]
    if width <= 0 or height <= 0:
        add_issue(
            issues,
            "error",
            "non_positive_bbox",
            f"annotation {annotation_index} bbox width/height must be positive",
            item_id,
        )
    if x < 0 or y < 0:
        add_issue(
            issues,
            "error",
            "negative_bbox_origin",
            f"annotation {annotation_index} bbox x/y must be non-negative",
            item_id,
        )

    image_width = item_dimension(item, "width")
    image_height = item_dimension(item, "height")
    if image_width is None or image_height is None:
        add_issue(
            issues, "warning", "missing_image_dimensions", "cannot check bbox bounds without image dimensions", item_id
        )
        return
    if x + width > image_width or y + height > image_height:
        add_issue(
            issues, "error", "bbox_out_of_bounds", f"annotation {annotation_index} bbox exceeds image bounds", item_id
        )


def validate_manifest(input_path: Path) -> dict[str, Any]:
    manifest = load_json(input_path)
    issues: list[dict[str, Any]] = []
    if manifest.get("format") != "detection_manifest_v1":
        add_issue(issues, "error", "invalid_format", "manifest format must be detection_manifest_v1")

    labels_raw = manifest.get("labels", [])
    if not isinstance(labels_raw, list):
        add_issue(issues, "error", "invalid_labels", "labels must be a list")
        labels: set[str] = set()
    else:
        labels = {label for label in labels_raw if isinstance(label, str) and label}
        if len(labels) != len(labels_raw):
            add_issue(issues, "error", "invalid_label_value", "all labels must be non-empty strings")

    items_raw = manifest.get("items")
    if not isinstance(items_raw, list):
        add_issue(issues, "error", "invalid_items", "items must be a list")
        items_raw = []

    manifest_dir = input_path.parent
    image_count = 0
    annotation_count = 0
    for fallback_id, item in enumerate(items_raw):
        if not isinstance(item, dict):
            add_issue(issues, "error", "invalid_item", f"item {fallback_id} must be an object")
            continue
        item_id = item.get("id", fallback_id)
        image = item.get("image")
        if not isinstance(image, str) or not image:
            add_issue(issues, "error", "missing_image", "item image must be a non-empty string", item_id)
        else:
            image_count += 1
            image_path = manifest_dir / image
            if not image_path.is_file():
                add_issue(issues, "error", "missing_image_file", f"image file does not exist: {image}", item_id)

        annotations = item.get("annotations", [])
        if not isinstance(annotations, list):
            add_issue(issues, "error", "invalid_annotations", "item annotations must be a list", item_id)
            continue
        for annotation_index, annotation in enumerate(annotations):
            if not isinstance(annotation, dict):
                add_issue(
                    issues, "error", "invalid_annotation", f"annotation {annotation_index} must be an object", item_id
                )
                continue
            annotation_count += 1
            label = annotation.get("label")
            if not isinstance(label, str) or not label:
                add_issue(
                    issues,
                    "error",
                    "missing_annotation_label",
                    f"annotation {annotation_index} label is required",
                    item_id,
                )
            elif labels and label not in labels:
                add_issue(
                    issues,
                    "warning",
                    "label_not_declared",
                    f"annotation label is not listed in manifest labels: {label}",
                    item_id,
                )
            validate_bbox(annotation.get("bbox"), item, issues, item_id, annotation_index)

    error_count = sum(1 for issue in issues if issue["severity"] == "error")
    warning_count = sum(1 for issue in issues if issue["severity"] == "warning")
    return {
        "valid": error_count == 0,
        "image_count": image_count,
        "annotation_count": annotation_count,
        "error_count": error_count,
        "warning_count": warning_count,
        "issues": issues,
    }


def main() -> None:
    args = parse_args()
    summary = validate_manifest(args.input)
    text = json.dumps(summary, ensure_ascii=False, indent=2)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text + "\n", encoding="utf-8")
        print(f"wrote {args.out}")
    else:
        print(text)
    raise SystemExit(0 if summary["valid"] else 1)


if __name__ == "__main__":
    main()
