from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path
from typing import Any

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.export_ocr_predictions import best_text_result, install_command_for_engine, load_engine_config
from vision_ai.ocr_adapters import create_ocr_reader
from vision_ai.ocr_preprocess import OCRPreprocessConfig, preprocess_ocr_crop


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Suggest OCR labels from exported OCR crop images.")
    parser.add_argument("--sheet", type=Path, default=Path("dataset/ocr_label_sheet/manifest.json"))
    parser.add_argument("--out", type=Path, default=Path("dataset/ocr_label_candidates.json"))
    parser.add_argument("--csv-out", type=Path, default=Path("ocr_labels.candidates.csv"))
    parser.add_argument("--engine", default="rapidocr", help="OCR engine name: rapidocr, paddleocr, tesseract, static, null.")
    parser.add_argument("--engine-config", type=Path, default=None)
    parser.add_argument("--allow-missing-engine", action="store_true")
    parser.add_argument(
        "--preprocess",
        choices=["none", "contrast", "threshold", "invert_threshold"],
        default="none",
        help="Preprocess each OCR crop before sending it to the OCR engine.",
    )
    parser.add_argument("--preprocess-scale", type=int, default=3)
    parser.add_argument("--threshold", type=int, default=180)
    parser.add_argument("--preprocessed-dir", type=Path, default=None)
    parser.add_argument(
        "--prefill-confidence",
        type=float,
        default=None,
        help="Only for review CSV: copy suggested_text into expected_text when confidence is at least this value.",
    )
    return parser.parse_args()


def load_json(path: Path) -> dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path} must contain a JSON object.")
    return data


def resolve_sheet_path(value: Any, sheet_dir: Path, entry_id: str, field_name: str) -> Path:
    if not isinstance(value, str) or not value:
        raise ValueError(f"{entry_id}/{field_name} must be a non-empty string.")
    path = Path(value)
    if path.is_absolute():
        return path
    return sheet_dir / path


def skipped_manifest(engine_name: str, entry_count: int, reason: str) -> dict[str, Any]:
    return {
        "format": "ocr_label_candidates_v1",
        "engine": engine_name,
        "status": "skipped_missing_engine",
        "valid": True,
        "entry_count": entry_count,
        "candidate_count": 0,
        "candidates": [],
        "skipped_reason": reason,
        "install_command": install_command_for_engine(engine_name),
    }


def write_candidates_csv(candidates: list[dict[str, Any]], path: Path, prefill_confidence: float | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=["id", "field", "expected_text", "suggested_text", "confidence", "visible"],
        )
        writer.writeheader()
        for item in candidates:
            confidence = float(item.get("confidence", 0.0))
            suggested = str(item.get("suggested_text", ""))
            expected = suggested if prefill_confidence is not None and confidence >= prefill_confidence else ""
            writer.writerow(
                {
                    "id": item.get("id", ""),
                    "field": item.get("field", ""),
                    "expected_text": expected,
                    "suggested_text": suggested,
                    "confidence": f"{confidence:.6f}",
                    "visible": "true" if item.get("visible", True) else "false",
                }
            )


def suggest_ocr_labels(
    sheet_path: Path,
    out_path: Path,
    csv_out_path: Path,
    *,
    engine_name: str = "rapidocr",
    engine_config: dict[str, Any] | None = None,
    allow_missing_engine: bool = False,
    prefill_confidence: float | None = None,
    preprocess_config: OCRPreprocessConfig | None = None,
    preprocessed_dir: Path | None = None,
) -> dict[str, Any]:
    sheet = load_json(sheet_path)
    if sheet.get("format") != "ocr_label_sheet_v1":
        raise ValueError(f"{sheet_path} must be an ocr_label_sheet_v1 manifest.")
    entries = sheet.get("entries")
    if not isinstance(entries, list):
        raise ValueError(f"{sheet_path} must contain entries.")

    reader = create_ocr_reader(engine_name, engine_config or {})
    sheet_dir = sheet_path.parent
    preprocess_config = preprocess_config or OCRPreprocessConfig()
    candidates: list[dict[str, Any]] = []
    try:
        for index, entry in enumerate(entries):
            if not isinstance(entry, dict):
                raise ValueError(f"entries[{index}] must be a JSON object.")
            entry_id = str(entry.get("id") or f"{index:06d}")
            crop_path = resolve_sheet_path(entry.get("crop"), sheet_dir, entry_id, "crop")
            with Image.open(crop_path) as image:
                processed = preprocess_ocr_crop(image, preprocess_config)
                preprocessed_path = None
                if preprocessed_dir is not None:
                    preprocessed_dir.mkdir(parents=True, exist_ok=True)
                    preprocessed_path = preprocessed_dir / f"{index:03d}_{entry.get('field', 'unknown')}.png"
                    processed.save(preprocessed_path)
                results = reader.read(processed, None)
            best = best_text_result(results)
            candidates.append(
                {
                    "id": entry_id,
                    "field": entry.get("field", "unknown"),
                    "crop": crop_path.as_posix(),
                    "preprocessed_crop": preprocessed_path.as_posix() if preprocessed_path is not None else None,
                    "visible": entry.get("visible", True),
                    "suggested_text": best.text if best is not None else "",
                    "confidence": best.confidence if best is not None else 0.0,
                    "source": best.source if best is not None else engine_name,
                    "result_count": len(results),
                }
            )
    except RuntimeError as exc:
        if allow_missing_engine and "not installed" in str(exc).lower():
            manifest = skipped_manifest(engine_name, len(entries), str(exc))
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            write_candidates_csv([], csv_out_path, prefill_confidence)
            return manifest
        raise

    manifest = {
        "format": "ocr_label_candidates_v1",
        "engine": engine_name,
        "status": "completed",
        "valid": True,
        "source_sheet": sheet_path.as_posix(),
        "csv_out": csv_out_path.as_posix(),
        "preprocess": {
            "mode": preprocess_config.mode,
            "scale": preprocess_config.scale,
            "threshold": preprocess_config.threshold,
            "preprocessed_dir": preprocessed_dir.as_posix() if preprocessed_dir is not None else None,
        },
        "entry_count": len(entries),
        "candidate_count": len(candidates),
        "candidates": candidates,
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    write_candidates_csv(candidates, csv_out_path, prefill_confidence)
    return manifest


def main() -> None:
    args = parse_args()
    manifest = suggest_ocr_labels(
        args.sheet,
        args.out,
        args.csv_out,
        engine_name=args.engine,
        engine_config=load_engine_config(args.engine_config),
        allow_missing_engine=args.allow_missing_engine,
        prefill_confidence=args.prefill_confidence,
        preprocess_config=OCRPreprocessConfig(
            mode=args.preprocess,
            scale=args.preprocess_scale,
            threshold=args.threshold,
        ),
        preprocessed_dir=args.preprocessed_dir,
    )
    print(f"wrote {args.out}")
    print(f"candidates={manifest['candidate_count']}")


if __name__ == "__main__":
    main()
