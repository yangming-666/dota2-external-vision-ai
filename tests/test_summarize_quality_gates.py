from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.summarize_quality_gates import summarize_quality_gates


def write_json(path: Path, data: dict) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def test_summarize_quality_gates_passes_when_all_inputs_meet_thresholds(tmp_path: Path) -> None:
    dataset_validation = write_json(
        tmp_path / "validation_summary.json",
        {"valid": True, "error_count": 0, "warning_count": 1, "image_count": 2, "annotation_count": 3},
    )
    observation_summary = write_json(
        tmp_path / "observation_summary.json",
        {"hud": {"detected_rate": 0.95}, "actions": {"high_risk_when_hud_uncertain_count": 0}},
    )
    policy_replay = write_json(
        tmp_path / "policy_replay.json",
        {"frame_count": 10, "changed_action_count": 1, "high_risk_action_count": 2},
    )
    detection_eval = write_json(
        tmp_path / "detection_eval.json",
        {"overall": {"f1": 0.75, "precision": 0.8, "recall": 0.7}, "prediction_count": 4, "ground_truth_count": 5},
    )
    ocr_eval = write_json(
        tmp_path / "ocr_eval.json",
        {"accuracy": 0.9, "missing_prediction_count": 0, "visible_sample_count": 12},
    )

    summary = summarize_quality_gates(
        dataset_validation=dataset_validation,
        observation_summary=observation_summary,
        policy_replay=policy_replay,
        detection_eval=detection_eval,
        ocr_eval=ocr_eval,
        max_policy_high_risk_actions=3,
    )

    assert summary["format"] == "quality_gates_v1"
    assert summary["status"] == "complete"
    assert summary["passed"] is True
    assert summary["gate_count"] == 5
    assert summary["passed_gate_count"] == 5
    assert summary["failed_gate_count"] == 0
    assert summary["missing_input_count"] == 0
    assert summary["missing_inputs"] == []


def test_summarize_quality_gates_fails_specific_gates(tmp_path: Path) -> None:
    dataset_validation = write_json(tmp_path / "validation_summary.json", {"valid": False, "error_count": 1})
    observation_summary = write_json(
        tmp_path / "observation_summary.json",
        {"hud": {"detected_rate": 0.2}, "actions": {"high_risk_when_hud_uncertain_count": 1}},
    )
    detection_eval = write_json(tmp_path / "detection_eval.json", {"overall": {"f1": 0.1}})

    summary = summarize_quality_gates(
        dataset_validation=dataset_validation,
        observation_summary=observation_summary,
        detection_eval=detection_eval,
        min_hud_detected_rate=0.8,
        min_detection_f1=0.5,
    )

    assert summary["passed"] is False
    assert summary["status"] == "partial"
    assert summary["failed_gate_count"] == 3
    reasons = {gate["name"]: gate["reason"] for gate in summary["gates"]}
    assert reasons["dataset_validation"] == "dataset validation has errors"
    assert reasons["observation_safety"] == "HUD detected rate below threshold"
    assert reasons["detection_eval"] == "detection F1 below threshold"
    assert summary["missing_inputs"] == ["policy_replay", "ocr_eval"]


def test_summarize_quality_gates_requires_at_least_one_gate() -> None:
    summary = summarize_quality_gates()

    assert summary["passed"] is False
    assert summary["status"] == "partial"
    assert summary["gate_count"] == 0
    assert summary["missing_input_count"] == 5
    assert summary["missing_inputs"] == [
        "dataset_validation",
        "observation_summary",
        "policy_replay",
        "detection_eval",
        "ocr_eval",
    ]


def test_summarize_quality_gates_accepts_ocr_resource_accuracy_when_exact_text_is_low(tmp_path: Path) -> None:
    ocr_eval = write_json(
        tmp_path / "ocr_eval.json",
        {
            "accuracy": 0.5,
            "resource_accuracy": 1.0,
            "resource_correction_count": 1,
            "missing_prediction_count": 0,
            "visible_sample_count": 2,
        },
    )

    summary = summarize_quality_gates(ocr_eval=ocr_eval, min_ocr_accuracy=0.8, min_ocr_resource_accuracy=0.8)

    assert summary["status"] == "partial"
    assert summary["passed"] is False
    assert summary["gate_count"] == 1
    assert summary["passed_gate_count"] == 1
    assert summary["failed_gate_count"] == 0
    ocr_gate = summary["gates"][0]
    assert ocr_gate["name"] == "ocr_eval"
    assert ocr_gate["passed"] is True
    assert ocr_gate["metrics"]["accuracy"] == 0.5
    assert ocr_gate["metrics"]["resource_accuracy"] == 1.0
