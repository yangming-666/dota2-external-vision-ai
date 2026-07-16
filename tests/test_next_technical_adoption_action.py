from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.next_technical_adoption_action import (  # noqa: E402
    next_technical_adoption_action,
    render_markdown,
)


def plan_fixture() -> dict:
    return {
        "format": "agent_technical_adoption_plan_v1",
        "valid": True,
        "actions": [
            {
                "owner": "A10",
                "subsystem_id": "hud_ocr",
                "priority": 105,
                "status": "install_then_verify_when_inputs_ready",
                "recommended_first_tool": "RapidOCR",
                "install_command": "pip install -e .[rapidocr]",
                "verification": ["exact match"],
                "verification_commands": ["python tools/export_ocr_predictions.py --allow-missing-engine"],
                "selection_reason": "Use existing OCR.",
            },
            {
                "owner": "A8",
                "subsystem_id": "pipeline_infra",
                "priority": 100,
                "status": "install_then_verify",
                "recommended_first_tool": "ruff",
                "install_command": "pip install -e .[dev]",
                "verification": ["repo lint command"],
                "verification_commands": ["python tools/check_code_quality.py --out code_quality.json"],
                "selection_reason": "Fast local quality gate.",
            },
            {
                "owner": "A2",
                "subsystem_id": "annotation_dataset",
                "priority": 62,
                "status": "evaluate_candidate",
                "recommended_first_tool": "Roboflow supervision",
                "install_command": "pip install supervision",
                "verification": ["COCO utility value"],
                "verification_commands": ["python tools/validate_detection_dataset.py"],
                "selection_reason": "Dataset utility candidate.",
            },
            {
                "owner": "A8",
                "subsystem_id": "event_bus",
                "priority": 20,
                "status": "deferred",
                "recommended_first_tool": "NATS JetStream",
                "install_command": None,
                "verification": ["topic schema fit"],
                "verification_commands": [],
                "selection_reason": "Defer service split.",
            },
        ],
    }


def test_next_technical_adoption_action_prefers_ready_highest_priority() -> None:
    summary = next_technical_adoption_action(plan_fixture())

    assert summary["format"] == "technical_adoption_next_action_v1"
    assert summary["ready_action_count"] == 2
    assert summary["blocked_action_count"] == 2
    assert summary["recommended"]["owner"] == "A8"
    assert summary["recommended"]["subsystem_id"] == "pipeline_infra"
    assert summary["recommended"]["install_command"] == "pip install -e .[dev]"


def test_next_technical_adoption_action_filters_by_agent() -> None:
    summary = next_technical_adoption_action(plan_fixture(), agent_ids=["A2"])

    assert summary["agent_filter"] == ["A2"]
    assert summary["recommended"]["owner"] == "A2"
    assert summary["recommended"]["tool"] == "Roboflow supervision"


def test_next_technical_adoption_action_rejects_unknown_agent() -> None:
    with pytest.raises(ValueError, match="unknown agent"):
        next_technical_adoption_action(plan_fixture(), agent_ids=["A99"])


def test_next_technical_adoption_action_markdown_contains_command_and_verification() -> None:
    summary = next_technical_adoption_action(plan_fixture())
    markdown = render_markdown(summary)

    assert "# Next Technical Adoption Action" in markdown
    assert "pip install -e .[dev]" in markdown
    assert "python tools/check_code_quality.py" in markdown


def test_next_technical_adoption_action_requires_plan_format() -> None:
    with pytest.raises(ValueError, match="agent_technical_adoption_plan_v1"):
        next_technical_adoption_action({"format": "wrong"})
