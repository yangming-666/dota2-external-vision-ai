from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.summarize_detection_technical_eval import summarize_detection_technical_eval  # noqa: E402


def write_json(path: Path, data: dict) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def paths(tmp_path: Path) -> tuple[Path, Path, Path]:
    return (
        tmp_path / "detection_manifest.json",
        tmp_path / "detection_predictions.json",
        tmp_path / "detection_eval.json",
    )


def detection_manifest() -> dict:
    return {
        "format": "detection_manifest_v1",
        "items": [
            {
                "id": 1,
                "image": "frame.png",
                "annotations": [{"label": "enemy_hero", "bbox": [1, 2, 3, 4]}],
            }
        ],
    }


def test_summarize_detection_technical_eval_requests_manifest_first(tmp_path: Path) -> None:
    manifest, predictions, evaluation = paths(tmp_path)

    summary = summarize_detection_technical_eval(manifest, predictions, evaluation)

    assert summary["format"] == "detection_technical_eval_v1"
    assert summary["status"] == "build_detection_manifest"
    assert summary["next_action"]["kind"] == "build_detection_manifest"


def test_summarize_detection_technical_eval_requests_dependency_install_when_engine_missing(tmp_path: Path) -> None:
    manifest, predictions, evaluation = paths(tmp_path)
    write_json(manifest, detection_manifest())
    write_json(
        predictions,
        {
            "format": "detection_predictions_v1",
            "status": "skipped_missing_engine",
            "prediction_count": 0,
            "predictions": [],
            "install_command": "pip install rfdetr",
        },
    )

    summary = summarize_detection_technical_eval(manifest, predictions, evaluation)

    assert summary["status"] == "install_dependency"
    assert summary["next_action"]["command"] == "pip install rfdetr"
    assert summary["prediction_status"] == "skipped_missing_engine"


def test_summarize_detection_technical_eval_requests_improvement_when_f1_low(tmp_path: Path) -> None:
    manifest, predictions, evaluation = paths(tmp_path)
    write_json(manifest, detection_manifest())
    write_json(
        predictions,
        {"format": "detection_predictions_v1", "status": "completed", "prediction_count": 1, "predictions": []},
    )
    write_json(evaluation, {"overall": {"f1": 0.2}})

    summary = summarize_detection_technical_eval(manifest, predictions, evaluation, min_f1=0.5)

    assert summary["status"] == "improve_dataset_or_compare_detector"
    assert summary["f1"] == 0.2


def test_summarize_detection_technical_eval_adopts_candidate_when_f1_passes(tmp_path: Path) -> None:
    manifest, predictions, evaluation = paths(tmp_path)
    write_json(manifest, detection_manifest())
    write_json(
        predictions,
        {"format": "detection_predictions_v1", "status": "completed", "prediction_count": 1, "predictions": []},
    )
    write_json(evaluation, {"overall": {"f1": 0.8}})

    summary = summarize_detection_technical_eval(manifest, predictions, evaluation, min_f1=0.5)

    assert summary["status"] == "adopt_candidate"
    assert summary["next_action"]["kind"] == "adopt_candidate"
