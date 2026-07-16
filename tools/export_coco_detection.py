from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Export detection_manifest_v1 to COCO detection JSON.")
    parser.add_argument("--input", type=Path, required=True, help="Input detection_manifest.json.")
    parser.add_argument("--out", type=Path, required=True, help="Output COCO annotations JSON.")
    return parser.parse_args()


def load_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict):
        raise ValueError(f"{path} must contain a JSON object.")
    return data


def numeric_dimension(value: Any) -> int:
    if isinstance(value, (int, float)) and value >= 0:
        return int(value)
    return 0


def item_dimension(item: dict[str, Any], key: str) -> int:
    direct = numeric_dimension(item.get(key))
    if direct:
        return direct
    source_frame = item.get("source_frame")
    if isinstance(source_frame, dict):
        return numeric_dimension(source_frame.get(key))
    return 0


def export_coco_detection(input_path: Path, out_path: Path) -> dict[str, Any]:
    manifest = load_json(input_path)
    items = manifest.get("items")
    if not isinstance(items, list):
        raise ValueError(f"{input_path} must contain an items list.")

    labels = manifest.get("labels", [])
    if not isinstance(labels, list):
        raise ValueError(f"{input_path} labels must be a list.")
    discovered_labels = {label for label in labels if isinstance(label, str)}
    for item in items:
        if not isinstance(item, dict):
            continue
        item_annotations = item.get("annotations", [])
        if not isinstance(item_annotations, list):
            continue
        for annotation in item_annotations:
            if isinstance(annotation, dict) and isinstance(annotation.get("label"), str):
                discovered_labels.add(annotation["label"])
    sorted_labels = sorted(discovered_labels)
    category_ids = {label: index + 1 for index, label in enumerate(sorted_labels)}

    images: list[dict[str, Any]] = []
    annotations: list[dict[str, Any]] = []
    annotation_id = 1

    for fallback_id, item in enumerate(items):
        if not isinstance(item, dict):
            continue
        image_id = item.get("id", fallback_id)
        image = item.get("image")
        if not isinstance(image, str) or not image:
            raise ValueError("Each item must contain a non-empty image.")

        images.append(
            {
                "id": image_id,
                "file_name": image,
                "width": item_dimension(item, "width"),
                "height": item_dimension(item, "height"),
            }
        )

        item_annotations = item.get("annotations", [])
        if not isinstance(item_annotations, list):
            raise ValueError(f"Item {image_id!r} annotations must be a list.")

        for annotation in item_annotations:
            if not isinstance(annotation, dict):
                continue
            label = annotation.get("label")
            bbox = annotation.get("bbox")
            if not isinstance(label, str) or label not in category_ids:
                continue
            if not isinstance(bbox, list) or len(bbox) != 4:
                raise ValueError(f"Annotation for item {image_id!r} must contain bbox [x, y, w, h].")
            x, y, width, height = bbox
            if not all(isinstance(value, (int, float)) for value in (x, y, width, height)):
                raise ValueError(f"Annotation for item {image_id!r} bbox values must be numeric.")

            annotations.append(
                {
                    "id": annotation_id,
                    "image_id": image_id,
                    "category_id": category_ids[label],
                    "bbox": [x, y, width, height],
                    "area": width * height,
                    "iscrowd": 0,
                }
            )
            annotation_id += 1

    coco = {
        "images": images,
        "annotations": annotations,
        "categories": [
            {
                "id": category_id,
                "name": label,
            }
            for label, category_id in category_ids.items()
        ],
    }

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(coco, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return coco


def main() -> None:
    args = parse_args()
    coco = export_coco_detection(args.input, args.out)
    print(f"wrote {args.out}")
    print(f"images={len(coco['images'])} annotations={len(coco['annotations'])} categories={len(coco['categories'])}")


if __name__ == "__main__":
    main()
