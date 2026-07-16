from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.validate_agent_artifacts_refresh import validate_agent_artifacts_refresh  # noqa: E402


def write_json(path: Path, data: dict) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path


def valid_refresh(tmp_path: Path) -> dict:
    outputs = {
        "agent_tasks_manifest": "agent_tasks/manifest.json",
        "agent_briefings_manifest": "agent_briefings/manifest.json",
        "agent_dispatch": "agent_dispatch.json",
        "agent_handoffs_manifest": "agent_handoffs/manifest.json",
        "agent_status_report": "agent_status_report.json",
        "project_progress_audit": "project_progress_audit.json",
        "agent_backlog": "agent_backlog.json",
        "dependency_matrix": "dependency_matrix.json",
        "dependency_install_plan": "dependency_install_plan.json",
        "technical_selection_backlog": "technical_selection_backlog.json",
        "tool_selection_scorecard": "tool_selection_scorecard.json",
        "tool_selection_decisions": "tool_selection_decisions.json",
        "technical_adoption_plan": "technical_adoption_plan.json",
        "project_input_plan": "project_input_plan.json",
        "remaining_input_gaps": "remaining_input_gaps.json",
        "architecture_execution_map": "architecture_execution_map.json",
        "agent_execution_plan": "agent_execution_plan.json",
        "agent_execution_queue": "agent_execution_queue.json",
        "project_next_action": "project_next_action.json",
        "agent_runbook": "agent_runbook.json",
        "goal_completion_audit": "goal_completion_audit.json",
        "goal_completion_markdown": "goal_completion_audit.md",
    }
    for relative_path in outputs.values():
        output_path = tmp_path / relative_path
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text("{}\n", encoding="utf-8")

    checks = [
        "agent_briefings",
        "agent_dispatch",
        "agent_execution_queue",
        "agent_handoffs",
        "agent_runbook",
        "agent_acceptance_run",
        "project_next_action",
        "remaining_input_gaps",
        "live_readiness_run",
        "project_entrypoints",
        "tool_selection_decisions",
        "technical_adoption_alignment",
    ]
    return {
        "format": "agent_artifacts_refresh_v1",
        "valid": True,
        "artifacts": {
            "task_card_count": 10,
            "briefing_count": 10,
            "dispatch_agent_count": 10,
            "handoff_count": 10,
            "tool_selection_subsystem_count": 12,
            "tool_selection_decision_count": 12,
            "agent_runbook_agent_count": 10,
            "agent_execution_queue_ready_count": 1,
            "goal_completion_audit_valid": True,
            "goal_completion_incomplete_count": 2,
            "goal_complete": False,
        },
        "outputs": outputs,
        "validation": {
            "format": "project_contracts_validation_v1",
            "valid": True,
            "error_count": 0,
            "warning_count": 0,
            "checks": [{"name": name, "valid": True, "error_count": 0, "warning_count": 0} for name in checks],
        },
        "goal_completion_audit_validation": {
            "format": "goal_completion_audit_validation_v1",
            "valid": True,
            "error_count": 0,
            "warning_count": 0,
            "issues": [],
        },
    }


def test_validate_repo_agent_artifacts_refresh() -> None:
    summary = validate_agent_artifacts_refresh(ROOT / "refresh_summary.json")

    assert summary["format"] == "agent_artifacts_refresh_validation_v1"
    assert summary["valid"] is True
    assert summary["error_count"] == 0


def test_validate_agent_artifacts_refresh_accepts_valid_summary(tmp_path: Path) -> None:
    path = write_json(tmp_path / "refresh_summary.json", valid_refresh(tmp_path))

    summary = validate_agent_artifacts_refresh(path)

    assert summary["valid"] is True


def test_validate_agent_artifacts_refresh_rejects_missing_goal_validation(tmp_path: Path) -> None:
    data = valid_refresh(tmp_path)
    data.pop("goal_completion_audit_validation")
    path = write_json(tmp_path / "refresh_summary.json", data)

    summary = validate_agent_artifacts_refresh(path)

    assert summary["valid"] is False
    assert any(issue["code"] == "missing_goal_completion_audit_validation" for issue in summary["issues"])


def test_validate_agent_artifacts_refresh_rejects_missing_output_path(tmp_path: Path) -> None:
    data = valid_refresh(tmp_path)
    (tmp_path / "agent_dispatch.json").unlink()
    path = write_json(tmp_path / "refresh_summary.json", data)

    summary = validate_agent_artifacts_refresh(path)

    assert summary["valid"] is False
    assert any(issue["code"] == "output_path_missing" and issue["output"] == "agent_dispatch" for issue in summary["issues"])
