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

from vision_ai.ocr import OCRResult
from vision_ai.ocr_adapters import create_ocr_reader
from vision_ai.types import Rect


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Export OCR predictions for ocr_samples_v1.")
    parser.add_argument("--samples", type=Path, required=True, help="Path to ocr_samples_v1 manifest.")
    parser.add_argument("--out", type=Path, required=True, help="Output OCR predictions JSON.")
    parser.add_argument(
        "--engine", default="rapidocr", help="OCR engine name: rapidocr, paddleocr, tesseract, static, null."
    )
    parser.add_argument("--engine-config", type=Path, default=None, help="Optional engine config JSON.")
    parser.add_argument("--include-hidden", action="store_true", help="Also predict samples with visible=false.")
    parser.add_argument(
        "--allow-missing-engine",
        action="store_true",
        help="Write a skipped manifest instead of failing when an optional OCR backend is not installed.",
    )
    return parser.parse_args()


def load_json(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def load_samples(path: Path) -> list[dict[str, Any]]:
    data = load_json(path)
    if not isinstance(data, dict) or data.get("format") != "ocr_samples_v1":
        raise ValueError(f"{path} must be an ocr_samples_v1 manifest.")
    samples = data.get("samples")
    if not isinstance(samples, list):
        raise ValueError(f"{path} must contain a samples list.")
    return [sample for sample in samples if isinstance(sample, dict)]


def load_engine_config(path: Path | None) -> dict[str, Any]:
    if path is None:
        return {}
    data = load_json(path)
    if not isinstance(data, dict):
        raise ValueError(f"{path} must contain a JSON object.")
    return data


def parse_rect(value: Any, sample_id: str) -> Rect:
    if not isinstance(value, list) or len(value) != 4:
        raise ValueError(f"{sample_id}.roi must be a list of 4 numbers.")
    if not all(isinstance(item, (int, float)) and not isinstance(item, bool) for item in value):
        raise ValueError(f"{sample_id}.roi must contain only numbers.")
    return Rect(x=int(value[0]), y=int(value[1]), width=int(value[2]), height=int(value[3]))


def resolve_image_path(image_value: Any, base_dir: Path, sample_id: str) -> Path:
    if not isinstance(image_value, str) or not image_value:
        raise ValueError(f"{sample_id}.image must be a non-empty string.")
    image_path = Path(image_value)
    if image_path.is_absolute():
        return image_path
    return base_dir / image_path


def best_text_result(results: tuple[OCRResult, ...]) -> OCRResult | None:
    if not results:
        return None
    return max(results, key=lambda result: result.confidence)


def install_command_for_engine(engine_name: str) -> str | None:
    normalized = engine_name.lower().strip()
    if normalized in {"rapidocr", "rapid"}:
        return "pip install -e .[rapidocr]"
    if normalized in {"paddleocr", "paddle"}:
        return "pip install paddleocr"
    if normalized in {"tesseract", "pytesseract"}:
        return "pip install pytesseract"
    return None


def skipped_manifest(engine_name: str, sample_count: int, reason: str) -> dict[str, Any]:
    return {
        "format": "ocr_predictions_v1",
        "engine": engine_name,
        "status": "skipped_missing_engine",
        "valid": True,
        "sample_count": sample_count,
        "prediction_count": 0,
        "predictions": [],
        "skipped_reason": reason,
        "install_command": install_command_for_engine(engine_name),
    }


def export_predictions(
    samples_path: Path,
    out_path: Path,
    engine_name: str,
    engine_config: dict[str, Any] | None = None,
    include_hidden: bool = False,
    allow_missing_engine: bool = False,
) -> dict[str, Any]:
    samples = load_samples(samples_path)
    reader = create_ocr_reader(engine_name, engine_config or {})
    base_dir = samples_path.parent
    predictions: list[dict[str, Any]] = []

    for index, sample in enumerate(samples):
        sample_id = sample.get("id")
        if not isinstance(sample_id, str) or not sample_id:
            sample_id = f"{index:06d}"
        if not include_hidden and sample.get("visible", True) is False:
            continue

        image_path = resolve_image_path(sample.get("image"), base_dir, sample_id)
        roi = parse_rect(sample.get("roi"), sample_id)
        try:
            with Image.open(image_path) as image:
                results = reader.read(image.convert("RGB"), roi)
        except RuntimeError as exc:
            if allow_missing_engine and "not installed" in str(exc).lower():
                manifest = skipped_manifest(engine_name, len(samples), str(exc))
                out_path.parent.mkdir(parents=True, exist_ok=True)
                out_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
                return manifest
            raise
        best = best_text_result(results)
        predictions.append(
            {
                "id": sample_id,
                "field": sample.get("field", "unknown"),
                "text": best.text if best is not None else "",
                "confidence": best.confidence if best is not None else 0.0,
                "source": best.source if best is not None else engine_name,
                "result_count": len(results),
            }
        )

    manifest = {
        "format": "ocr_predictions_v1",
        "engine": engine_name,
        "status": "completed",
        "valid": True,
        "sample_count": len(samples),
        "prediction_count": len(predictions),
        "predictions": predictions,
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return manifest


def main() -> None:
    args = parse_args()
    manifest = export_predictions(
        samples_path=args.samples,
        out_path=args.out,
        engine_name=args.engine,
        engine_config=load_engine_config(args.engine_config),
        include_hidden=args.include_hidden,
        allow_missing_engine=args.allow_missing_engine,
    )
    print(f"wrote {args.out}")
    print(f"predictions={manifest['prediction_count']}")


if __name__ == "__main__":
    main()
