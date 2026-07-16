from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from vision_ai.detection import Detection
from vision_ai.detectors import create_detector


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Export detector predictions for detection_manifest_v1.")
    parser.add_argument("--manifest", type=Path, required=True, help="Path to detection_manifest_v1 JSON.")
    parser.add_argument("--out", type=Path, required=True, help="Output detection predictions JSON.")
    parser.add_argument("--engine", default="null", help="Detector engine: null, static, mmdetection, rfdetr, yolox.")
    parser.add_argument("--engine-config", type=Path, default=None, help="Optional detector config JSON.")
    parser.add_argument("--confidence-threshold", type=float, default=0.0)
    parser.add_argument(
        "--allow-missing-engine",
        action="store_true",
        help="Write a skipped manifest instead of failing when an optional detector backend is not installed or wired.",
    )
    return parser.parse_args()


def load_json(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def load_manifest_items(path: Path) -> list[dict[str, Any]]:
    data = load_json(path)
    if not isinstance(data, dict) or data.get("format") != "detection_manifest_v1":
        raise ValueError(f"{path} must be a detection_manifest_v1 manifest.")
    items = data.get("items")
    if not isinstance(items, list):
        raise ValueError(f"{path} must contain an items list.")
    return [item for item in items if isinstance(item, dict)]


def load_engine_config(path: Path | None) -> dict[str, Any]:
    if path is None:
        return {}
    data = load_json(path)
    if not isinstance(data, dict):
        raise ValueError(f"{path} must contain a JSON object.")
    return data


def item_id(item: dict[str, Any], fallback: int) -> str:
    value = item.get("id", fallback)
    return str(value)


def resolve_image_path(item: dict[str, Any], manifest_dir: Path, item_key: str) -> Path:
    image = item.get("image")
    if not isinstance(image, str) or not image:
        raise ValueError(f"item {item_key} image must be a non-empty string.")
    image_path = Path(image)
    if image_path.is_absolute():
        return image_path
    return manifest_dir / image_path


def prediction_record(item_key: str, detection: Detection) -> dict[str, Any]:
    return {
        "item_id": item_key,
        "label": detection.label,
        "bbox": [detection.bbox.x, detection.bbox.y, detection.bbox.width, detection.bbox.height],
        "confidence": detection.confidence,
        "source": detection.source,
    }


def install_command_for_engine(engine_name: str) -> str | None:
    normalized = engine_name.lower().strip()
    if normalized in {"rfdetr", "rf-detr"}:
        return "pip install rfdetr"
    if normalized in {"mmdetection", "mmdet"}:
        return "pip install mmdet"
    if normalized == "yolox":
        return "pip install yolox"
    return None


def skipped_manifest(
    manifest_path: Path,
    engine_name: str,
    item_count: int,
    confidence_threshold: float,
    reason: str,
) -> dict[str, Any]:
    return {
        "format": "detection_predictions_v1",
        "source_manifest": str(manifest_path),
        "engine": engine_name,
        "status": "skipped_missing_engine",
        "valid": True,
        "item_count": item_count,
        "prediction_count": 0,
        "confidence_threshold": confidence_threshold,
        "predictions": [],
        "skipped_reason": reason,
        "install_command": install_command_for_engine(engine_name),
    }


def export_predictions(
    manifest_path: Path,
    out_path: Path,
    engine_name: str,
    engine_config: dict[str, Any] | None = None,
    confidence_threshold: float = 0.0,
    allow_missing_engine: bool = False,
) -> dict[str, Any]:
    detector = create_detector(engine_name, engine_config or {})
    items = load_manifest_items(manifest_path)
    predictions: list[dict[str, Any]] = []

    for index, item in enumerate(items):
        key = item_id(item, index)
        image_path = resolve_image_path(item, manifest_path.parent, key)
        try:
            with Image.open(image_path) as image:
                detections = detector.detect(image.convert("RGB"))
        except (NotImplementedError, RuntimeError) as exc:
            if allow_missing_engine:
                manifest = skipped_manifest(manifest_path, engine_name, len(items), confidence_threshold, str(exc))
                out_path.parent.mkdir(parents=True, exist_ok=True)
                out_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
                return manifest
            raise
        for detection in detections:
            if detection.confidence < confidence_threshold:
                continue
            predictions.append(prediction_record(key, detection))

    manifest = {
        "format": "detection_predictions_v1",
        "source_manifest": str(manifest_path),
        "engine": engine_name,
        "status": "completed",
        "valid": True,
        "item_count": len(items),
        "prediction_count": len(predictions),
        "confidence_threshold": confidence_threshold,
        "predictions": predictions,
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return manifest


def main() -> None:
    args = parse_args()
    manifest = export_predictions(
        args.manifest,
        args.out,
        args.engine,
        load_engine_config(args.engine_config),
        args.confidence_threshold,
        args.allow_missing_engine,
    )
    print(f"wrote {args.out}")
    print(f"predictions={manifest['prediction_count']}")


if __name__ == "__main__":
    main()
