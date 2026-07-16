from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.summarize_ocr_technical_eval import summarize_ocr_technical_eval  # noqa: E402


def write_json(path: Path, data: dict) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def paths(tmp_path: Path) -> tuple[Path, Path, Path]:
    return tmp_path / "ocr_samples.json", tmp_path / "ocr_predictions.json", tmp_path / "ocr_eval.json"


def samples_manifest() -> dict:
    return {
        "format": "ocr_samples_v1",
        "samples": [
            {
                "id": "000000_level",
                "image": "frame.png",
                "field": "hero_level",
                "roi": [1, 2, 3, 4],
                "expected_text": "7",
                "visible": True,
            }
        ],
    }


def test_summarize_ocr_technical_eval_requests_samples_first(tmp_path: Path) -> None:
    samples, predictions, evaluation = paths(tmp_path)

    summary = summarize_ocr_technical_eval(samples, predictions, evaluation)

    assert summary["format"] == "ocr_technical_eval_v1"
    assert summary["status"] == "build_samples"
    assert summary["next_action"]["kind"] == "build_samples"


def test_summarize_ocr_technical_eval_requests_dependency_install_when_engine_missing(tmp_path: Path) -> None:
    samples, predictions, evaluation = paths(tmp_path)
    write_json(samples, samples_manifest())
    write_json(
        predictions,
        {
            "format": "ocr_predictions_v1",
            "status": "skipped_missing_engine",
            "prediction_count": 0,
            "predictions": [],
            "install_command": "pip install -e .[rapidocr]",
        },
    )

    summary = summarize_ocr_technical_eval(samples, predictions, evaluation)

    assert summary["status"] == "install_dependency"
    assert summary["next_action"]["command"] == "pip install -e .[rapidocr]"
    assert summary["prediction_status"] == "skipped_missing_engine"


def test_summarize_ocr_technical_eval_requests_improvement_when_accuracy_low(tmp_path: Path) -> None:
    samples, predictions, evaluation = paths(tmp_path)
    write_json(samples, samples_manifest())
    write_json(
        predictions, {"format": "ocr_predictions_v1", "status": "completed", "prediction_count": 1, "predictions": []}
    )
    write_json(
        evaluation,
        {
            "accuracy": 0.25,
            "digit_accuracy": 0.75,
            "digit_similarity": 0.9,
            "resource_accuracy": 1.0,
            "missing_prediction_count": 0,
        },
    )

    summary = summarize_ocr_technical_eval(samples, predictions, evaluation, min_accuracy=0.8)

    assert summary["status"] == "improve_preprocessing_or_fallback"
    assert summary["accuracy"] == 0.25
    assert summary["digit_accuracy"] == 0.75
    assert summary["digit_similarity"] == 0.9
    assert summary["resource_accuracy"] == 1.0


def test_summarize_ocr_technical_eval_adopts_candidate_when_accuracy_passes(tmp_path: Path) -> None:
    samples, predictions, evaluation = paths(tmp_path)
    write_json(samples, samples_manifest())
    write_json(
        predictions, {"format": "ocr_predictions_v1", "status": "completed", "prediction_count": 1, "predictions": []}
    )
    write_json(evaluation, {"accuracy": 0.95, "missing_prediction_count": 0})

    summary = summarize_ocr_technical_eval(samples, predictions, evaluation, min_accuracy=0.8)

    assert summary["status"] == "adopt_candidate"
    assert summary["next_action"]["kind"] == "adopt_candidate"
