from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.evaluate_ocr_samples import (
    digit_similarity,
    digits_only,
    evaluate_files,
    evaluate_samples,
    load_prediction_map,
    normalize_text,
)


def test_normalize_text_removes_whitespace() -> None:
    assert normalize_text(" 62 1 / 621 ") == "621/621"
    assert normalize_text("468／692") == "468/692"
    assert digits_only("246 / 471") == "246471"
    assert round(digit_similarity("246 / 471", "2461471"), 3) == 0.857


def test_evaluate_samples_counts_accuracy_and_mismatches() -> None:
    samples = [
        {"id": "000000_level", "field": "hero_level", "expected_text": "7", "visible": True},
        {"id": "000001_health", "field": "health_value", "expected_text": "846/846", "visible": True},
        {"id": "000002_hidden", "field": "mana_value", "expected_text": "621/621", "visible": False},
    ]
    predictions = {
        "000000_level": {"id": "000000_level", "text": "7"},
        "000001_health": {"id": "000001_health", "text": "845/846"},
    }

    summary = evaluate_samples(samples, predictions)

    assert summary["sample_count"] == 3
    assert summary["visible_sample_count"] == 2
    assert summary["correct_count"] == 1
    assert summary["accuracy"] == 0.5
    assert summary["mismatch_count"] == 1
    assert summary["digit_accuracy"] == 0.5
    assert summary["mismatches"] == [
        {
            "id": "000001_health",
            "field": "health_value",
            "expected_text": "846/846",
            "predicted_text": "845/846",
        }
    ]
    assert summary["per_field"]["hero_level"]["accuracy"] == 1.0
    assert summary["per_field"]["health_value"]["accuracy"] == 0.0


def test_evaluate_samples_reports_digit_match_for_missing_separator() -> None:
    samples = [{"id": "000000_mana", "field": "mana_value", "expected_text": "246 / 471", "visible": True}]
    predictions = {"000000_mana": {"id": "000000_mana", "text": "246471"}}

    summary = evaluate_samples(samples, predictions)

    assert summary["accuracy"] == 0.0
    assert summary["digit_accuracy"] == 1.0
    assert summary["format_only_mismatch_count"] == 1


def test_evaluate_samples_reports_digit_similarity_for_near_miss() -> None:
    samples = [{"id": "000000_mana", "field": "mana_value", "expected_text": "246 / 471", "visible": True}]
    predictions = {"000000_mana": {"id": "000000_mana", "text": "2461471"}}

    summary = evaluate_samples(samples, predictions)

    assert summary["accuracy"] == 0.0
    assert summary["digit_accuracy"] == 0.0
    assert round(summary["digit_similarity"], 3) == 0.857
    assert summary["resource_accuracy"] == 1.0
    assert summary["resource_correction_count"] == 1
    assert summary["resource_corrections"][0]["normalized_resource"] == "246/471"


def test_evaluate_samples_reports_missing_predictions() -> None:
    samples = [{"id": "000000_level", "field": "hero_level", "expected_text": "7", "visible": True}]

    summary = evaluate_samples(samples, {})

    assert summary["missing_prediction_count"] == 1
    assert summary["missing_prediction_ids"] == ["000000_level"]
    assert summary["accuracy"] == 0.0


def test_load_prediction_map_rejects_duplicate_ids(tmp_path: Path) -> None:
    predictions_path = tmp_path / "predictions.json"
    predictions_path.write_text(
        json.dumps(
            {
                "predictions": [
                    {"id": "sample", "text": "1"},
                    {"id": "sample", "text": "2"},
                ]
            }
        ),
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="Duplicate"):
        load_prediction_map(predictions_path)


def test_evaluate_files_reads_manifests(tmp_path: Path) -> None:
    samples_path = tmp_path / "ocr_samples.json"
    predictions_path = tmp_path / "ocr_predictions.json"
    samples_path.write_text(
        json.dumps(
            {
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
        ),
        encoding="utf-8",
    )
    predictions_path.write_text(json.dumps([{"id": "000000_level", "text": "7"}]), encoding="utf-8")

    summary = evaluate_files(samples_path, predictions_path)

    assert summary["accuracy"] == 1.0


def test_evaluate_files_reports_skipped_missing_engine(tmp_path: Path) -> None:
    samples_path = tmp_path / "ocr_samples.json"
    predictions_path = tmp_path / "ocr_predictions.json"
    samples_path.write_text(
        json.dumps(
            {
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
        ),
        encoding="utf-8",
    )
    predictions_path.write_text(
        json.dumps(
            {
                "format": "ocr_predictions_v1",
                "status": "skipped_missing_engine",
                "predictions": [],
                "skipped_reason": "RapidOCR is not installed.",
                "install_command": "pip install -e .[rapidocr]",
            }
        ),
        encoding="utf-8",
    )

    summary = evaluate_files(samples_path, predictions_path)

    assert summary["status"] == "skipped_missing_engine"
    assert summary["accuracy"] is None
    assert summary["install_command"] == "pip install -e .[rapidocr]"
