from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from typing import Any
from xml.etree import ElementTree


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build a model-agnostic detection dataset manifest.")
    parser.add_argument("--frames-manifest", type=Path, required=True, help="Manifest from export_cvat_frames.py.")
    parser.add_argument("--out", type=Path, required=True, help="Output dataset manifest JSON.")
    parser.add_argument("--cvat-xml", type=Path, default=None, help="Optional CVAT for images XML annotations.")
    parser.add_argument("--dataset-name", default="dota2_vision_detection")
    return parser.parse_args()


def load_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict):
        raise ValueError(f"{path} must contain a JSON object.")
    return data


def relative_to_directory(path: Path, directory: Path) -> str:
    try:
        return path.resolve().relative_to(directory.resolve()).as_posix()
    except ValueError:
        return Path(os.path.relpath(path, directory)).as_posix()


def parse_cvat_xml(path: Path | None) -> dict[str, list[dict[str, Any]]]:
    if path is None:
        return {}
    root = ElementTree.parse(path).getroot()
    annotations: dict[str, list[dict[str, Any]]] = {}
    for image in root.findall("image"):
        name = image.attrib.get("name")
        if not name:
            continue
        boxes: list[dict[str, Any]] = []
        for box in image.findall("box"):
            label = box.attrib.get("label", "unknown")
            xtl = float(box.attrib["xtl"])
            ytl = float(box.attrib["ytl"])
            xbr = float(box.attrib["xbr"])
            ybr = float(box.attrib["ybr"])
            boxes.append(
                {
                    "label": label,
                    "bbox": [xtl, ytl, max(0.0, xbr - xtl), max(0.0, ybr - ytl)],
                    "source": "cvat_xml",
                }
            )
        annotations[name] = boxes
        annotations[Path(name).name] = boxes
    return annotations


def frame_annotations(frame: dict[str, Any], cvat_annotations: dict[str, list[dict[str, Any]]]) -> list[dict[str, Any]]:
    exported = str(frame.get("exported_image", ""))
    return list(cvat_annotations.get(exported) or cvat_annotations.get(Path(exported).name) or [])


def build_dataset_manifest(
    frames_manifest_path: Path,
    out_path: Path,
    cvat_xml_path: Path | None = None,
    dataset_name: str = "dota2_vision_detection",
) -> dict[str, Any]:
    frames_manifest = load_json(frames_manifest_path)
    frames = frames_manifest.get("frames")
    if not isinstance(frames, list):
        raise ValueError(f"{frames_manifest_path} must contain a frames list.")

    cvat_annotations = parse_cvat_xml(cvat_xml_path)
    base_dir = frames_manifest_path.parent
    dataset_items: list[dict[str, Any]] = []
    labels: set[str] = set()

    for frame in frames:
        if not isinstance(frame, dict):
            continue
        exported_image = frame.get("exported_image")
        if not isinstance(exported_image, str) or not exported_image:
            raise ValueError("Each frame must contain a non-empty exported_image.")
        image_path = base_dir / exported_image
        annotations = frame_annotations(frame, cvat_annotations)
        for annotation in annotations:
            label = annotation.get("label")
            if isinstance(label, str):
                labels.add(label)
        dataset_items.append(
            {
                "id": frame.get("index", len(dataset_items)),
                "image": relative_to_directory(image_path, out_path.parent),
                "source_frame": frame,
                "annotations": annotations,
            }
        )

    manifest = {
        "name": dataset_name,
        "format": "detection_manifest_v1",
        "source_frames_manifest": relative_to_directory(frames_manifest_path, out_path.parent),
        "source_cvat_xml": relative_to_directory(cvat_xml_path, out_path.parent) if cvat_xml_path else None,
        "labels": sorted(labels),
        "items": dataset_items,
    }

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return manifest


def main() -> None:
    args = parse_args()
    manifest = build_dataset_manifest(args.frames_manifest, args.out, args.cvat_xml, args.dataset_name)
    print(f"wrote {args.out}")
    print(f"items={len(manifest['items'])} labels={len(manifest['labels'])}")


if __name__ == "__main__":
    main()
