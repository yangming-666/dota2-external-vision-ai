from __future__ import annotations

import argparse
import csv
import html
import json
import os
from pathlib import Path
from typing import Any

from PIL import Image


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Export cropped OCR ROI images and an HTML label sheet.")
    parser.add_argument("--annotations", type=Path, default=Path("ocr_annotations.json"))
    parser.add_argument("--out", type=Path, default=Path("dataset/ocr_label_sheet"))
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


def validate_roi(roi: Any, sample_index: int) -> tuple[int, int, int, int]:
    if not isinstance(roi, list) or len(roi) != 4:
        raise ValueError(f"samples[{sample_index}].roi must be a list of 4 numbers.")
    if not all(isinstance(value, (int, float)) and not isinstance(value, bool) for value in roi):
        raise ValueError(f"samples[{sample_index}].roi must contain only numbers.")
    x, y, width, height = [int(round(value)) for value in roi]
    if width <= 0 or height <= 0:
        raise ValueError(f"samples[{sample_index}].roi width and height must be > 0.")
    return x, y, width, height


def safe_filename(value: str) -> str:
    allowed = []
    for char in value:
        if char.isalnum() or char in ("-", "_"):
            allowed.append(char)
        else:
            allowed.append("_")
    result = "".join(allowed).strip("_")
    return result or "field"


def crop_roi(image_path: Path, roi: tuple[int, int, int, int], out_path: Path) -> None:
    x, y, width, height = roi
    with Image.open(image_path) as image:
        image_width, image_height = image.size
        left = max(0, min(x, image_width))
        top = max(0, min(y, image_height))
        right = max(left, min(x + width, image_width))
        bottom = max(top, min(y + height, image_height))
        if right <= left or bottom <= top:
            raise ValueError(f"ROI {roi} is outside image bounds for {image_path}.")
        crop = image.crop((left, top, right, bottom))
        out_path.parent.mkdir(parents=True, exist_ok=True)
        crop.save(out_path)


def render_html(entries: list[dict[str, Any]], manifest_path: Path, annotations_path: Path) -> str:
    rows = []
    for entry in entries:
        crop = html.escape(entry["crop"])
        field = html.escape(entry["field"])
        expected = html.escape(entry["expected_text"])
        roi = html.escape(json.dumps(entry["roi"], ensure_ascii=False))
        source = html.escape(str(entry.get("source", "")))
        manual = "yes" if entry.get("needs_manual_label") else "no"
        rows.append(
            "<tr>"
            f'<td><img src="{crop}" alt="{field}"></td>'
            f"<td><code>{field}</code></td>"
            f"<td><code>{expected}</code></td>"
            f"<td><code>{roi}</code></td>"
            f"<td>{html.escape(manual)}</td>"
            f"<td>{source}</td>"
            "</tr>"
        )
    return (
        """<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <title>Dota2 HUD OCR Label Sheet</title>
  <style>
    body { font-family: Arial, sans-serif; margin: 24px; color: #1f2933; }
    table { border-collapse: collapse; width: 100%; }
    th, td { border: 1px solid #d9e2ec; padding: 8px; text-align: left; vertical-align: middle; }
    th { background: #f0f4f8; }
    img { max-width: 220px; max-height: 96px; image-rendering: pixelated; background: #111; }
    code { font-size: 13px; }
  </style>
</head>
<body>
  <h1>Dota2 HUD OCR Label Sheet</h1>
  <p>Annotations: <code>"""
        + html.escape(relative_to_directory(annotations_path, manifest_path.parent))
        + """</code></p>
  <p>Manifest: <code>"""
        + html.escape(manifest_path.name)
        + """</code></p>
  <table>
    <thead>
      <tr><th>Crop</th><th>Field</th><th>Expected Text</th><th>ROI</th><th>Needs Label</th><th>Source</th></tr>
    </thead>
    <tbody>
      """
        + "\n      ".join(rows)
        + """
    </tbody>
  </table>
</body>
</html>
"""
    )


def write_labels_template(entries: list[dict[str, Any]], path: Path) -> None:
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["id", "field", "expected_text", "visible"])
        writer.writeheader()
        for entry in entries:
            writer.writerow(
                {
                    "id": entry["id"],
                    "field": entry["field"],
                    "expected_text": entry["expected_text"],
                    "visible": "true" if entry.get("visible", True) else "false",
                }
            )


def export_ocr_label_sheet(annotations_path: Path, out_dir: Path) -> dict[str, Any]:
    annotations = load_json(annotations_path)
    samples = annotations.get("samples")
    if not isinstance(samples, list):
        raise ValueError(f"{annotations_path} must contain a samples list.")

    annotations_dir = annotations_path.parent
    crops_dir = out_dir / "crops"
    entries: list[dict[str, Any]] = []

    for index, sample in enumerate(samples):
        if not isinstance(sample, dict):
            raise ValueError(f"samples[{index}] must be a JSON object.")
        image = sample.get("image")
        field = sample.get("field")
        if not isinstance(image, str) or not image:
            raise ValueError(f"samples[{index}].image must be a non-empty string.")
        if not isinstance(field, str) or not field:
            raise ValueError(f"samples[{index}].field must be a non-empty string.")
        roi = validate_roi(sample.get("roi"), index)
        image_path = resolve_annotation_image(image, annotations_dir)
        if not image_path.exists():
            raise FileNotFoundError(f"samples[{index}].image does not exist: {image_path}")

        crop_path = crops_dir / f"{index:03d}_{safe_filename(field)}.png"
        crop_roi(image_path, roi, crop_path)
        entry = {
            "id": f"{index:06d}_{field}",
            "field": field,
            "image": relative_to_directory(image_path, out_dir),
            "crop": relative_to_directory(crop_path, out_dir),
            "roi": list(roi),
            "expected_text": sample.get("expected_text", ""),
            "visible": sample.get("visible", True),
            "needs_manual_label": sample.get("needs_manual_label", False),
            "source": sample.get("source"),
        }
        entries.append(entry)

    manifest = {
        "format": "ocr_label_sheet_v1",
        "source_annotations": relative_to_directory(annotations_path, out_dir),
        "entry_count": len(entries),
        "entries": entries,
        "html": "index.html",
        "labels_template": "labels_template.csv",
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = out_dir / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (out_dir / "index.html").write_text(render_html(entries, manifest_path, annotations_path), encoding="utf-8")
    write_labels_template(entries, out_dir / "labels_template.csv")
    return manifest


def main() -> None:
    args = parse_args()
    manifest = export_ocr_label_sheet(args.annotations, args.out)
    print(f"wrote {args.out / 'manifest.json'}")
    print(f"entries={manifest['entry_count']}")
    print(f"html={args.out / 'index.html'}")


if __name__ == "__main__":
    main()
