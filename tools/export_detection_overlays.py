from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.evaluate_detection_predictions import load_ground_truth, load_json, load_prediction_map

GROUND_TRUTH_COLOR = (0, 220, 0)
PREDICTION_COLOR = (255, 80, 40)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Render detection ground-truth/prediction overlay images.")
    parser.add_argument("--manifest", type=Path, required=True, help="Ground-truth detection_manifest_v1 JSON.")
    parser.add_argument("--predictions", type=Path, required=True, help="Detection predictions JSON.")
    parser.add_argument("--out", type=Path, required=True, help="Output overlay directory.")
    parser.add_argument("--confidence-threshold", type=float, default=0.0)
    parser.add_argument("--backend", choices=["auto", "pil", "supervision"], default="auto")
    return parser.parse_args()


def item_key(item: dict[str, Any], fallback: int) -> str:
    return str(item.get("id", fallback))


def load_manifest_items(path: Path) -> list[dict[str, Any]]:
    data = load_json(path)
    if not isinstance(data, dict) or data.get("format") != "detection_manifest_v1":
        raise ValueError(f"{path} must be a detection_manifest_v1 manifest.")
    items = data.get("items")
    if not isinstance(items, list):
        raise ValueError(f"{path} must contain an items list.")
    return [item for item in items if isinstance(item, dict)]


def resolve_image_path(item: dict[str, Any], manifest_dir: Path, item_id: str) -> Path:
    image = item.get("image")
    if not isinstance(image, str) or not image:
        raise ValueError(f"item {item_id} image must be a non-empty string.")
    image_path = Path(image)
    if image_path.is_absolute():
        return image_path
    return manifest_dir / image_path


def draw_box(draw: ImageDraw.ImageDraw, item: dict[str, Any], color: tuple[int, int, int], prefix: str) -> None:
    x, y, width, height = [float(value) for value in item["bbox"]]
    x2 = x + width
    y2 = y + height
    label = str(item.get("label", "unknown"))
    confidence = item.get("confidence")
    text = f"{prefix}:{label}"
    if isinstance(confidence, (int, float)) and not isinstance(confidence, bool):
        text += f" {confidence:.2f}"
    draw.rectangle((x, y, x2, y2), outline=color, width=2)
    draw.rectangle((x, max(0, y - 14), x + max(40, len(text) * 7), y), fill=(0, 0, 0))
    draw.text((x + 2, max(0, y - 13)), text, fill=color, font=ImageFont.load_default())


def supervision_available() -> bool:
    try:
        import numpy  # noqa: F401
        import supervision  # noqa: F401
    except ImportError:
        return False
    return True


def xyxy_box(item: dict[str, Any]) -> list[float]:
    x, y, width, height = [float(value) for value in item["bbox"]]
    return [x, y, x + width, y + height]


def item_label(item: dict[str, Any], prefix: str) -> str:
    label = str(item.get("label", "unknown"))
    confidence = item.get("confidence")
    text = f"{prefix}:{label}"
    if isinstance(confidence, (int, float)) and not isinstance(confidence, bool):
        text += f" {confidence:.2f}"
    return text


def render_supervision_layer(
    canvas: Image.Image,
    items: list[dict[str, Any]],
    *,
    color: tuple[int, int, int],
    prefix: str,
) -> Image.Image:
    if not items:
        return canvas
    import numpy as np
    import supervision as sv

    detections = sv.Detections(
        xyxy=np.array([xyxy_box(item) for item in items], dtype=float),
        class_id=np.zeros(len(items), dtype=int),
    )
    labels = [item_label(item, prefix) for item in items]
    sv_color = sv.Color(r=color[0], g=color[1], b=color[2])
    canvas = sv.BoxAnnotator(color=sv_color, thickness=2).annotate(canvas, detections)
    return sv.LabelAnnotator(color=sv_color, text_color=sv.Color.WHITE, text_padding=3).annotate(
        canvas,
        detections,
        labels=labels,
    )


def render_overlay(
    image_path: Path,
    ground_truth: list[dict[str, Any]],
    predictions: list[dict[str, Any]],
    out_path: Path,
    backend: str = "auto",
) -> None:
    with Image.open(image_path) as image:
        canvas = image.convert("RGB")
    selected_backend = "supervision" if backend == "auto" and supervision_available() else backend
    if selected_backend == "supervision":
        if not supervision_available():
            raise ImportError("supervision overlay backend is not installed.")
        canvas = render_supervision_layer(canvas, ground_truth, color=GROUND_TRUTH_COLOR, prefix="GT")
        canvas = render_supervision_layer(canvas, predictions, color=PREDICTION_COLOR, prefix="P")
    else:
        draw = ImageDraw.Draw(canvas)
        for item in ground_truth:
            draw_box(draw, item, GROUND_TRUTH_COLOR, "GT")
        for item in predictions:
            draw_box(draw, item, PREDICTION_COLOR, "P")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_path)


def export_overlays(
    manifest_path: Path,
    predictions_path: Path,
    out_dir: Path,
    confidence_threshold: float = 0.0,
    backend: str = "auto",
) -> dict[str, Any]:
    items = load_manifest_items(manifest_path)
    ground_truth = load_ground_truth(manifest_path)
    predictions = load_prediction_map(predictions_path, confidence_threshold)
    rendered: list[dict[str, Any]] = []

    for index, item in enumerate(items):
        key = item_key(item, index)
        image_path = resolve_image_path(item, manifest_path.parent, key)
        overlay_name = f"{key}.png"
        overlay_path = out_dir / "images" / overlay_name
        render_overlay(image_path, ground_truth.get(key, []), predictions.get(key, []), overlay_path, backend=backend)
        rendered.append(
            {
                "item_id": key,
                "source_image": str(image_path),
                "overlay_image": overlay_path.relative_to(out_dir).as_posix(),
                "ground_truth_count": len(ground_truth.get(key, [])),
                "prediction_count": len(predictions.get(key, [])),
            }
        )

    manifest = {
        "format": "detection_overlays_v1",
        "source_manifest": str(manifest_path),
        "source_predictions": str(predictions_path),
        "confidence_threshold": confidence_threshold,
        "backend": "supervision" if backend == "auto" and supervision_available() else backend,
        "overlay_count": len(rendered),
        "overlays": rendered,
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return manifest


def main() -> None:
    args = parse_args()
    manifest = export_overlays(args.manifest, args.predictions, args.out, args.confidence_threshold, args.backend)
    print(f"wrote {args.out / 'manifest.json'}")
    print(f"overlays={manifest['overlay_count']}")


if __name__ == "__main__":
    main()
