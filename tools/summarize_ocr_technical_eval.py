from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

OCR_TECHNICAL_EVAL_FORMAT = "ocr_technical_eval_v1"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Summarize HUD OCR technical evaluation readiness and results.")
    parser.add_argument("--samples", type=Path, default=Path("dataset/ocr_samples.json"))
    parser.add_argument("--predictions", type=Path, default=Path("dataset/ocr_predictions.json"))
    parser.add_argument("--eval", type=Path, default=Path("dataset/ocr_eval.json"))
    parser.add_argument("--out", type=Path, default=Path("docs/ocr_technical_eval.json"))
    parser.add_argument("--min-accuracy", type=float, default=0.8)
    return parser.parse_args()


def load_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict):
        raise ValueError(f"{path} must contain a JSON object.")
    return data


def safe_load(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    return load_json(path)


def visible_sample_count(samples: dict[str, Any] | None) -> int:
    if not isinstance(samples, dict):
        return 0
    values = samples.get("samples", [])
    if not isinstance(values, list):
        return 0
    return sum(1 for item in values if isinstance(item, dict) and item.get("visible", True) is True)


def next_action(
    samples: dict[str, Any] | None,
    predictions: dict[str, Any] | None,
    evaluation: dict[str, Any] | None,
    min_accuracy: float,
) -> dict[str, Any]:
    if samples is None:
        return {
            "kind": "build_samples",
            "command": "python tools/build_ocr_samples.py --annotations ocr_annotations.json --out dataset/ocr_samples.json",
            "reason": "OCR samples are missing; build samples from manually labeled HUD ROI annotations first.",
        }
    if visible_sample_count(samples) == 0:
        return {
            "kind": "label_samples",
            "command": "python tools/export_ocr_label_sheet.py --annotations ocr_annotations.json --out dataset/ocr_label_sheet",
            "reason": "No visible OCR samples are available for technical evaluation.",
        }
    if predictions is None:
        return {
            "kind": "run_predictions",
            "command": (
                "python tools/export_ocr_predictions.py --samples dataset/ocr_samples.json "
                "--engine rapidocr --out dataset/ocr_predictions.json --allow-missing-engine"
            ),
            "reason": "Run RapidOCR prediction export on the prepared sample set.",
        }
    if predictions.get("status") == "skipped_missing_engine":
        return {
            "kind": "install_dependency",
            "command": predictions.get("install_command") or "pip install -e .[rapidocr]",
            "reason": "RapidOCR is the first OCR candidate but the optional backend is not installed.",
        }
    if evaluation is None:
        return {
            "kind": "evaluate_predictions",
            "command": (
                "python tools/evaluate_ocr_samples.py --samples dataset/ocr_samples.json "
                "--predictions dataset/ocr_predictions.json --out dataset/ocr_eval.json"
            ),
            "reason": "Prediction export exists; evaluate exact-match accuracy and missing predictions.",
        }
    accuracy = evaluation.get("accuracy")
    missing = evaluation.get("missing_prediction_count", 0)
    if not isinstance(accuracy, (int, float)) or isinstance(accuracy, bool):
        return {
            "kind": "inspect_evaluation",
            "command": None,
            "reason": "OCR evaluation does not contain a numeric accuracy; inspect the evaluation report.",
        }
    if accuracy < min_accuracy or missing:
        return {
            "kind": "improve_preprocessing_or_fallback",
            "command": None,
            "reason": "RapidOCR evaluation is below the target; inspect mismatches, preprocessing, ROI crops, or compare PaddleOCR/Tesseract.",
        }
    return {
        "kind": "adopt_candidate",
        "command": None,
        "reason": "RapidOCR meets the current OCR technical evaluation threshold.",
    }


def summarize_ocr_technical_eval(
    samples_path: Path,
    predictions_path: Path,
    eval_path: Path,
    min_accuracy: float = 0.8,
) -> dict[str, Any]:
    samples = safe_load(samples_path)
    predictions = safe_load(predictions_path)
    evaluation = safe_load(eval_path)
    prediction_status = predictions.get("status") if isinstance(predictions, dict) else "missing"
    accuracy = evaluation.get("accuracy") if isinstance(evaluation, dict) else None
    digit_accuracy = evaluation.get("digit_accuracy") if isinstance(evaluation, dict) else None
    digit_similarity = evaluation.get("digit_similarity") if isinstance(evaluation, dict) else None
    resource_accuracy = evaluation.get("resource_accuracy") if isinstance(evaluation, dict) else None
    visible_count = visible_sample_count(samples)
    action = next_action(samples, predictions, evaluation, min_accuracy)
    return {
        "format": OCR_TECHNICAL_EVAL_FORMAT,
        "candidate": "RapidOCR",
        "valid": True,
        "status": action["kind"],
        "min_accuracy": min_accuracy,
        "sample_manifest": samples_path.as_posix(),
        "prediction_manifest": predictions_path.as_posix(),
        "evaluation_manifest": eval_path.as_posix(),
        "sample_count": len(samples.get("samples", []))
        if isinstance(samples, dict) and isinstance(samples.get("samples"), list)
        else 0,
        "visible_sample_count": visible_count,
        "prediction_status": prediction_status,
        "prediction_count": predictions.get("prediction_count", 0) if isinstance(predictions, dict) else 0,
        "accuracy": accuracy,
        "digit_accuracy": digit_accuracy,
        "digit_similarity": digit_similarity,
        "resource_accuracy": resource_accuracy,
        "resource_correction_count": evaluation.get("resource_correction_count", 0)
        if isinstance(evaluation, dict)
        else None,
        "format_only_mismatch_count": evaluation.get("format_only_mismatch_count", 0)
        if isinstance(evaluation, dict)
        else None,
        "missing_prediction_count": evaluation.get("missing_prediction_count", 0)
        if isinstance(evaluation, dict)
        else None,
        "next_action": action,
    }


def main() -> None:
    args = parse_args()
    summary = summarize_ocr_technical_eval(args.samples, args.predictions, args.eval, args.min_accuracy)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {args.out}")


if __name__ == "__main__":
    main()
