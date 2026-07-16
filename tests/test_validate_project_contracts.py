from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.validate_project_contracts import acceptance_plan_result, validate_project_contracts


def write_json(path: Path, data: dict) -> Path:
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def test_validate_repo_project_contracts() -> None:
    summary = validate_project_contracts(
        ROOT / "work_packages.json",
        ROOT / "open_source_stack.json",
        ROOT / "dependency_decisions.json",
        ROOT / "docs" / "agent_tasks" / "manifest.json",
        ROOT / "docs" / "agent_briefings" / "manifest.json",
        ROOT / "docs" / "agent_handoffs" / "manifest.json",
        ROOT / "docs" / "agent_runbook.json",
        ROOT / "docs" / "agent_execution_queue.json",
        ROOT / "agent_acceptance_validation_run.json",
        ROOT / "docs" / "project_input_plan.json",
        ROOT / "docs" / "project_next_action.json",
        ROOT / "docs" / "project_next_action.md",
        ROOT / "live_readiness_status.json",
    )

    assert summary["format"] == "project_contracts_validation_v1"
    assert summary["valid"] is True
    assert summary["check_count"] == 34
    assert summary["error_count"] == 0
    assert any(check["name"] == "agent_briefings" for check in summary["checks"])
    assert any(check["name"] == "agent_dispatch" for check in summary["checks"])
    assert any(check["name"] == "agent_backlog" for check in summary["checks"])
    assert any(check["name"] == "agent_status_report" for check in summary["checks"])
    assert any(check["name"] == "project_entrypoints" for check in summary["checks"])
    assert any(check["name"] == "project_input_prepare" for check in summary["checks"])
    assert any(check["name"] == "remaining_input_gaps" for check in summary["checks"])
    assert any(check["name"] == "detection_annotation_input_prep" for check in summary["checks"])
    assert any(check["name"] == "ocr_annotation_input_prep" for check in summary["checks"])
    assert any(check["name"] == "project_progress_audit" for check in summary["checks"])
    assert any(check["name"] == "project_next_action" for check in summary["checks"])
    assert any(check["name"] == "quality_gates" for check in summary["checks"])
    assert any(check["name"] == "live_readiness_status" for check in summary["checks"])
    assert any(check["name"] == "live_readiness_run" for check in summary["checks"])
    assert any(check["name"] == "live_readiness_probe_run" for check in summary["checks"])
    assert any(check["name"] == "tool_selection_scorecard" for check in summary["checks"])
    assert any(check["name"] == "tool_selection_decisions" for check in summary["checks"])
    assert any(check["name"] == "license_review_backlog" for check in summary["checks"])
    assert any(check["name"] == "technical_selection_backlog" for check in summary["checks"])
    assert any(check["name"] == "dependency_install_plan" for check in summary["checks"])
    assert any(check["name"] == "agent_acceptance_run" for check in summary["checks"])


def test_acceptance_plan_result_fails_on_unsafe_command(tmp_path: Path) -> None:
    path = write_json(
        tmp_path / "work_packages.json",
        {
            "format": "agent_work_packages_v1",
            "packages": [
                {
                    "id": "A1",
                    "name": "Capture/HUD",
                    "acceptance_commands": ["python -m pytest tests/test_config.py && echo unsafe"],
                }
            ],
        },
    )

    summary = acceptance_plan_result(path)

    assert summary["valid"] is False
    assert summary["unsafe_count"] == 1
    assert summary["issues"][0]["code"] == "unsafe_acceptance_command"


def test_validate_project_contracts_rejects_stale_tool_decisions(tmp_path: Path) -> None:
    stale_decisions = write_json(
        tmp_path / "tool_selection_decisions.json",
        {
            "format": "tool_selection_decisions_v1",
            "valid": True,
            "decision_count": 0,
            "policy": {
                "selected_candidate_must_be_top_ranked": True,
                "license_metadata_advisory_only": True,
            },
            "entries": [],
        },
    )
    stale_markdown = tmp_path / "tool_selection_decisions.md"
    stale_markdown.write_text("stale\n", encoding="utf-8")

    summary = validate_project_contracts(
        ROOT / "work_packages.json",
        ROOT / "open_source_stack.json",
        ROOT / "dependency_decisions.json",
        ROOT / "docs" / "agent_tasks" / "manifest.json",
        ROOT / "docs" / "agent_briefings" / "manifest.json",
        ROOT / "docs" / "agent_handoffs" / "manifest.json",
        ROOT / "docs" / "agent_runbook.json",
        ROOT / "docs" / "agent_execution_queue.json",
        ROOT / "agent_acceptance_validation_run.json",
        ROOT / "docs" / "project_input_plan.json",
        ROOT / "docs" / "project_next_action.json",
        ROOT / "docs" / "project_next_action.md",
        ROOT / "live_readiness_status.json",
        ROOT / "docs" / "tool_selection_scorecard.json",
        stale_decisions,
        stale_markdown,
    )

    tool_decision_check = next(check for check in summary["checks"] if check["name"] == "tool_selection_decisions")
    assert summary["valid"] is False
    assert tool_decision_check["valid"] is False
