from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.validate_quality_gates import validate_quality_gates


def write_json(path: Path, data: dict) -> Path:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path


def partial_quality_gates() -> dict:
    return {
        "format": "quality_gates_v1",
        "status": "partial",
        "passed": False,
        "gate_count": 1,
        "passed_gate_count": 1,
        "failed_gate_count": 0,
        "missing_input_count": 4,
        "missing_inputs": ["dataset_validation", "observation_summary", "policy_replay", "detection_eval"],
        "gates": [
            {
                "name": "ocr_eval",
                "passed": True,
                "reason": "",
                "metrics": {
                    "accuracy": 0.5,
                    "resource_accuracy": 1.0,
                    "missing_prediction_count": 0,
                },
            }
        ],
    }


def test_validate_repo_quality_gates() -> None:
    summary = validate_quality_gates(ROOT / "quality_gates.json")

    assert summary["format"] == "quality_gates_validation_v1"
    assert summary["valid"] is True
    assert summary["error_count"] == 0


def test_validate_quality_gates_accepts_partial_ocr_gate(tmp_path: Path) -> None:
    summary = validate_quality_gates(write_json(tmp_path / "quality_gates.json", partial_quality_gates()))

    assert summary["valid"] is True


def test_validate_quality_gates_rejects_partial_without_missing_inputs(tmp_path: Path) -> None:
    data = partial_quality_gates()
    data["missing_inputs"] = []
    data["missing_input_count"] = 0

    summary = validate_quality_gates(write_json(tmp_path / "quality_gates.json", data))

    assert summary["valid"] is False
    assert any(issue["code"] == "quality_gates_partial_without_missing_inputs" for issue in summary["issues"])


def test_validate_quality_gates_rejects_ocr_gate_without_resource_accuracy(tmp_path: Path) -> None:
    data = partial_quality_gates()
    del data["gates"][0]["metrics"]["resource_accuracy"]

    summary = validate_quality_gates(write_json(tmp_path / "quality_gates.json", data))

    assert summary["valid"] is False
    assert any(issue["code"] == "ocr_gate_missing_resource_accuracy" for issue in summary["issues"])
