from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from vision_ai.hud_resource_ocr import ResourceValueCandidate, candidate_resource_values


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Evaluate OCR predictions against ocr_samples_v1.")
    parser.add_argument("--samples", type=Path, required=True, help="Path to ocr_samples_v1 manifest.")
    parser.add_argument("--predictions", type=Path, required=True, help="OCR predictions JSON.")
    parser.add_argument("--out", type=Path, default=None, help="Optional JSON summary output path.")
    return parser.parse_args()


def load_json(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def normalize_text(value: str) -> str:
    normalized = value.replace("／", "/").replace("⁄", "/").replace("\\", "/")
    normalized = re.sub(r"\s+", "", normalized).strip()
    return normalized


def digits_only(value: str) -> str:
    return "".join(char for char in normalize_text(value) if char.isdigit())


def edit_distance(left: str, right: str) -> int:
    if left == right:
        return 0
    if not left:
        return len(right)
    if not right:
        return len(left)
    previous = list(range(len(right) + 1))
    for i, left_char in enumerate(left, start=1):
        current = [i]
        for j, right_char in enumerate(right, start=1):
            current.append(
                min(
                    previous[j] + 1,
                    current[j - 1] + 1,
                    previous[j - 1] + (0 if left_char == right_char else 1),
                )
            )
        previous = current
    return previous[-1]


def digit_similarity(expected: str, actual: str) -> float:
    expected_digits = digits_only(expected)
    actual_digits = digits_only(actual)
    if not expected_digits and not actual_digits:
        return 1.0
    denominator = max(len(expected_digits), len(actual_digits), 1)
    return max(0.0, 1.0 - edit_distance(expected_digits, actual_digits) / denominator)


def resource_tuple(value: ResourceValueCandidate) -> tuple[int, int]:
    return (value.current, value.maximum)


def best_matching_resource_candidate(expected: str, actual: str) -> ResourceValueCandidate | None:
    expected_candidates = candidate_resource_values(expected, allow_single_deletion=False)
    if not expected_candidates:
        return None
    expected_pair = resource_tuple(expected_candidates[0])
    for candidate in candidate_resource_values(actual):
        if resource_tuple(candidate) == expected_pair:
            return candidate
    return None


def load_samples(path: Path) -> list[dict[str, Any]]:
    data = load_json(path)
    if not isinstance(data, dict) or data.get("format") != "ocr_samples_v1":
        raise ValueError(f"{path} must be an ocr_samples_v1 manifest.")
    samples = data.get("samples")
    if not isinstance(samples, list):
        raise ValueError(f"{path} must contain a samples list.")
    return [sample for sample in samples if isinstance(sample, dict)]


def load_predictions_manifest(path: Path) -> dict[str, Any]:
    data = load_json(path)
    if isinstance(data, dict):
        return data
    if isinstance(data, list):
        return {"predictions": data}
    raise ValueError(f"{path} must contain a predictions list.")


def prediction_map_from_manifest(manifest: dict[str, Any]) -> dict[str, dict[str, Any]]:
    predictions = manifest.get("predictions")
    if isinstance(predictions, list):
        values = predictions
    else:
        raise ValueError("predictions manifest must contain a predictions list.")

    by_id: dict[str, dict[str, Any]] = {}
    for index, prediction in enumerate(values):
        if not isinstance(prediction, dict):
            raise ValueError(f"predictions[{index}] must be a JSON object.")
        sample_id = prediction.get("id")
        if not isinstance(sample_id, str) or not sample_id:
            raise ValueError(f"predictions[{index}].id must be a non-empty string.")
        if sample_id in by_id:
            raise ValueError(f"Duplicate prediction id: {sample_id}")
        by_id[sample_id] = prediction
    return by_id


def load_prediction_map(path: Path) -> dict[str, dict[str, Any]]:
    return prediction_map_from_manifest(load_predictions_manifest(path))


def prediction_text(prediction: dict[str, Any] | None) -> str:
    if prediction is None:
        return ""
    text = prediction.get("text", "")
    return text if isinstance(text, str) else ""


def evaluate_samples(samples: list[dict[str, Any]], predictions: dict[str, dict[str, Any]]) -> dict[str, Any]:
    field_counts: Counter[str] = Counter()
    field_correct: Counter[str] = Counter()
    missing_ids: list[str] = []
    mismatches: list[dict[str, str]] = []
    digit_match_count = 0
    digit_similarity_sum = 0.0
    resource_match_count = 0
    resource_corrections: list[dict[str, str | int | float]] = []
    format_only_mismatches: list[dict[str, str]] = []

    visible_samples = [sample for sample in samples if sample.get("visible", True)]
    for sample in visible_samples:
        sample_id = sample.get("id")
        field = sample.get("field", "unknown")
        expected = sample.get("expected_text", "")
        if not isinstance(sample_id, str) or not isinstance(field, str) or not isinstance(expected, str):
            continue

        prediction = predictions.get(sample_id)
        actual = prediction_text(prediction)
        expected_normalized = normalize_text(expected)
        actual_normalized = normalize_text(actual)
        sample_digit_similarity = digit_similarity(expected, actual)
        digit_similarity_sum += sample_digit_similarity
        resource_candidate = best_matching_resource_candidate(expected, actual)
        field_counts[field] += 1

        if prediction is None:
            missing_ids.append(sample_id)
        if actual_normalized == expected_normalized:
            field_correct[field] += 1
            digit_match_count += 1
            if resource_candidate is not None:
                resource_match_count += 1
        else:
            expected_digits = digits_only(expected)
            actual_digits = digits_only(actual)
            if expected_digits and expected_digits == actual_digits:
                digit_match_count += 1
                format_only_mismatches.append(
                    {
                        "id": sample_id,
                        "field": field,
                        "expected_text": expected,
                        "predicted_text": actual,
                    }
                )
            if resource_candidate is not None:
                resource_match_count += 1
                resource_corrections.append(
                    {
                        "id": sample_id,
                        "field": field,
                        "expected_text": expected,
                        "predicted_text": actual,
                        "normalized_resource": resource_candidate.normalized_text,
                        "current": resource_candidate.current,
                        "maximum": resource_candidate.maximum,
                        "ratio": resource_candidate.ratio,
                        "confidence": resource_candidate.confidence,
                        "correction": resource_candidate.correction,
                    }
                )
            mismatches.append(
                {
                    "id": sample_id,
                    "field": field,
                    "expected_text": expected,
                    "predicted_text": actual,
                }
            )

    total = len(visible_samples)
    correct = sum(field_correct.values())
    per_field = {
        field: {
            "count": count,
            "correct": field_correct[field],
            "accuracy": field_correct[field] / count if count else 0.0,
        }
        for field, count in sorted(field_counts.items())
    }
    return {
        "sample_count": len(samples),
        "visible_sample_count": total,
        "prediction_count": len(predictions),
        "correct_count": correct,
        "accuracy": correct / total if total else 0.0,
        "digit_match_count": digit_match_count,
        "digit_accuracy": digit_match_count / total if total else 0.0,
        "digit_similarity": digit_similarity_sum / total if total else 0.0,
        "resource_match_count": resource_match_count,
        "resource_accuracy": resource_match_count / total if total else 0.0,
        "resource_correction_count": len(resource_corrections),
        "resource_corrections": resource_corrections[:100],
        "format_only_mismatch_count": len(format_only_mismatches),
        "format_only_mismatches": format_only_mismatches[:100],
        "missing_prediction_count": len(missing_ids),
        "missing_prediction_ids": missing_ids,
        "mismatch_count": len(mismatches),
        "mismatches": mismatches[:100],
        "per_field": per_field,
    }


def evaluate_files(samples_path: Path, predictions_path: Path) -> dict[str, Any]:
    samples = load_samples(samples_path)
    predictions_manifest = load_predictions_manifest(predictions_path)
    if predictions_manifest.get("status") == "skipped_missing_engine":
        return {
            "status": "skipped_missing_engine",
            "sample_count": len(samples),
            "visible_sample_count": sum(1 for sample in samples if sample.get("visible", True)),
            "prediction_count": 0,
            "correct_count": 0,
            "accuracy": None,
            "missing_prediction_count": 0,
            "missing_prediction_ids": [],
            "mismatch_count": 0,
            "mismatches": [],
            "per_field": {},
            "skipped_reason": predictions_manifest.get("skipped_reason"),
            "install_command": predictions_manifest.get("install_command"),
        }
    summary = evaluate_samples(samples, prediction_map_from_manifest(predictions_manifest))
    summary["status"] = "completed"
    return summary


def main() -> None:
    args = parse_args()
    summary = evaluate_files(args.samples, args.predictions)
    text = json.dumps(summary, ensure_ascii=False, indent=2)
    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text + "\n", encoding="utf-8")
        print(f"wrote {args.out}")
    else:
        print(text)


if __name__ == "__main__":
    main()
