from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.evaluate_detection_predictions import (
    bbox_iou,
    evaluate_files,
    evaluate_predictions,
    load_prediction_map,
)


def test_bbox_iou() -> None:
    assert bbox_iou([0, 0, 10, 10], [0, 0, 10, 10]) == 1.0
    assert bbox_iou([0, 0, 10, 10], [20, 20, 10, 10]) == 0.0
    assert round(bbox_iou([0, 0, 10, 10], [5, 5, 10, 10]), 4) == 0.1429


def test_evaluate_predictions_counts_tp_fp_fn_and_per_label() -> None:
    ground_truth = {
        "1": [
            {"label": "enemy_hero", "bbox": [10, 10, 20, 20]},
            {"label": "lane_creep", "bbox": [50, 50, 10, 10]},
        ]
    }
    predictions = {
        "1": [
            {"label": "enemy_hero", "bbox": [11, 11, 20, 20], "confidence": 0.9},
            {"label": "enemy_hero", "bbox": [70, 70, 10, 10], "confidence": 0.8},
        ]
    }

    summary = evaluate_predictions(ground_truth, predictions, iou_threshold=0.5)

    assert summary["overall"]["tp"] == 1
    assert summary["overall"]["fp"] == 1
    assert summary["overall"]["fn"] == 1
    assert summary["overall"]["precision"] == 0.5
    assert summary["overall"]["recall"] == 0.5
    assert summary["per_label"]["enemy_hero"]["tp"] == 1
    assert summary["per_label"]["enemy_hero"]["fp"] == 1
    assert summary["per_label"]["lane_creep"]["fn"] == 1
    assert summary["items"][0]["matches"][0]["label"] == "enemy_hero"


def test_prediction_confidence_threshold_filters_low_confidence(tmp_path: Path) -> None:
    path = tmp_path / "predictions.json"
    path.write_text(
        json.dumps(
            {
                "predictions": [
                    {"item_id": 1, "label": "enemy_hero", "bbox": [1, 2, 3, 4], "confidence": 0.4},
                    {"item_id": 1, "label": "enemy_hero", "bbox": [1, 2, 3, 4], "confidence": 0.9},
                ]
            }
        ),
        encoding="utf-8",
    )

    predictions = load_prediction_map(path, confidence_threshold=0.5)

    assert predictions == {"1": [{"label": "enemy_hero", "bbox": [1.0, 2.0, 3.0, 4.0], "confidence": 0.9}]}


def test_evaluate_files_reads_manifest_and_predictions(tmp_path: Path) -> None:
    manifest_path = tmp_path / "detection_manifest.json"
    predictions_path = tmp_path / "predictions.json"
    manifest_path.write_text(
        json.dumps(
            {
                "format": "detection_manifest_v1",
                "items": [
                    {
                        "id": 1,
                        "image": "frame.png",
                        "annotations": [{"label": "enemy_hero", "bbox": [10, 10, 20, 20]}],
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    predictions_path.write_text(
        json.dumps([{"item_id": 1, "label": "enemy_hero", "bbox": [10, 10, 20, 20], "confidence": 0.99}]),
        encoding="utf-8",
    )

    summary = evaluate_files(manifest_path, predictions_path)

    assert summary["overall"]["f1"] == 1.0


def test_evaluate_files_reports_skipped_missing_engine(tmp_path: Path) -> None:
    manifest_path = tmp_path / "detection_manifest.json"
    predictions_path = tmp_path / "predictions.json"
    manifest_path.write_text(
        json.dumps(
            {
                "format": "detection_manifest_v1",
                "items": [
                    {
                        "id": 1,
                        "image": "frame.png",
                        "annotations": [{"label": "enemy_hero", "bbox": [10, 10, 20, 20]}],
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    predictions_path.write_text(
        json.dumps(
            {
                "format": "detection_predictions_v1",
                "status": "skipped_missing_engine",
                "predictions": [],
                "skipped_reason": "RF-DETR adapter is a boundary stub.",
                "install_command": "pip install rfdetr",
            }
        ),
        encoding="utf-8",
    )

    summary = evaluate_files(manifest_path, predictions_path)

    assert summary["status"] == "skipped_missing_engine"
    assert summary["overall"]["f1"] is None
    assert summary["install_command"] == "pip install rfdetr"


def test_evaluate_predictions_rejects_invalid_iou_threshold() -> None:
    with pytest.raises(ValueError, match="iou_threshold"):
        evaluate_predictions({}, {}, iou_threshold=0.0)
