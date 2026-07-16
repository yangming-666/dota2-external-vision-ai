from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from typing import Any


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build an OCR regression samples manifest.")
    parser.add_argument("--annotations", type=Path, required=True, help="Manual OCR annotation JSON.")
    parser.add_argument("--out", type=Path, required=True, help="Output OCR samples manifest JSON.")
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


def resolve_annotation_image(image: str, annotations_dir: Path) -> Path:
    image_path = Path(image)
    if image_path.is_absolute():
        return image_path
    return annotations_dir / image_path


def validate_roi(roi: Any, sample_index: int) -> list[float | int]:
    if not isinstance(roi, list) or len(roi) != 4:
        raise ValueError(f"samples[{sample_index}].roi must be a list of 4 numbers.")
    if not all(isinstance(value, (int, float)) and not isinstance(value, bool) for value in roi):
        raise ValueError(f"samples[{sample_index}].roi must contain only numbers.")
    if roi[2] <= 0 or roi[3] <= 0:
        raise ValueError(f"samples[{sample_index}].roi width and height must be > 0.")
    return roi


def require_non_empty_string(sample: dict[str, Any], key: str, sample_index: int) -> str:
    value = sample.get(key)
    if not isinstance(value, str) or not value:
        raise ValueError(f"samples[{sample_index}].{key} must be a non-empty string.")
    return value


def validate_expected_text(sample: dict[str, Any], sample_index: int, visible: bool) -> str:
    expected_text = sample.get("expected_text", "")
    if not isinstance(expected_text, str):
        raise ValueError(f"samples[{sample_index}].expected_text must be a string.")
    if sample.get("needs_manual_label") is True:
        raise ValueError(f"samples[{sample_index}] still needs a manual OCR label.")
    if visible and not expected_text.strip():
        raise ValueError(f"samples[{sample_index}].expected_text must be filled for visible OCR samples.")
    return expected_text


def build_ocr_samples_manifest(annotations_path: Path, out_path: Path) -> dict[str, Any]:
    annotations = load_json(annotations_path)
    samples = annotations.get("samples")
    if not isinstance(samples, list):
        raise ValueError(f"{annotations_path} must contain a samples list.")

    annotations_dir = annotations_path.parent
    manifest_samples: list[dict[str, Any]] = []

    for index, sample in enumerate(samples):
        if not isinstance(sample, dict):
            raise ValueError(f"samples[{index}] must be a JSON object.")

        image = require_non_empty_string(sample, "image", index)
        field = require_non_empty_string(sample, "field", index)
        roi = validate_roi(sample.get("roi"), index)
        visible = sample.get("visible", True)
        if not isinstance(visible, bool):
            raise ValueError(f"samples[{index}].visible must be a boolean.")
        expected_text = validate_expected_text(sample, index, visible)

        resolved_image = resolve_annotation_image(image, annotations_dir)
        manifest_sample: dict[str, Any] = {
            "id": f"{index:06d}_{field}",
            "image": relative_to_directory(resolved_image, out_path.parent),
            "field": field,
            "roi": roi,
            "expected_text": expected_text,
            "visible": visible,
            "source": "manual_annotation",
        }
        if resolved_image.exists():
            manifest_sample["image_exists"] = True
        manifest_samples.append(manifest_sample)

    manifest = {
        "format": "ocr_samples_v1",
        "source_annotations": relative_to_directory(annotations_path, out_path.parent),
        "samples": manifest_samples,
    }

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return manifest


def main() -> None:
    args = parse_args()
    manifest = build_ocr_samples_manifest(args.annotations, args.out)
    print(f"wrote {args.out}")
    print(f"samples={len(manifest['samples'])}")


if __name__ == "__main__":
    main()
