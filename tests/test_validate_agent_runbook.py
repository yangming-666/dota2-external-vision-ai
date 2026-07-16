from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.validate_agent_runbook import validate_agent_runbook  # noqa: E402


def write_json(path: Path, data: dict) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def write_minimal_briefing(tmp_path: Path) -> Path:
    return write_json(
        tmp_path / "docs" / "agent_briefings" / "A8_briefing.json",
        {
            "format": "agent_briefing_v1",
            "tool_selection_decisions": [
                {
                    "subsystem_id": "pipeline_infra",
                    "selected_tool": "pytest",
                    "adoption_gate": {"status": "adopt_or_keep"},
                    "score_margin": 10,
                }
            ],
        },
    )


def minimal_runbook() -> dict:
    return {
        "format": "agent_runbook_v1",
        "valid": True,
        "agent_count": 1,
        "ready_agents": ["A8"],
        "waiting_agents": [],
        "agents": [
            {
                "id": "A8",
                "name": "Pipeline/Infra",
                "dispatch_status": "ready",
                "briefing_path": "docs/agent_briefings/A8_briefing.json",
                "execution_unit_count": 1,
                "next_execution_units": [],
                "tool_selection_decision_count": 1,
                "selected_tools": [
                    {
                        "subsystem_id": "pipeline_infra",
                        "selected_tool": "pytest",
                        "adoption_status": "adopt_or_keep",
                        "score_margin": 10,
                    }
                ],
                "recommended_action": {
                    "kind": "run_pipeline_step",
                    "status": "ready",
                    "id": "check_recording_readiness",
                    "command": "python tools/check_recording_readiness.py",
                },
            }
        ],
    }


def test_validate_repo_agent_runbook() -> None:
    summary = validate_agent_runbook(ROOT / "docs/agent_runbook.json")

    assert summary["valid"] is True
    assert summary["agent_count"] == 10
    assert summary["error_count"] == 0


def test_validate_agent_runbook_accepts_minimal_runbook(tmp_path: Path) -> None:
    write_minimal_briefing(tmp_path)
    path = write_json(tmp_path / "agent_runbook.json", minimal_runbook())

    summary = validate_agent_runbook(path)

    assert summary["valid"] is True


def test_validate_agent_runbook_rejects_ready_step_without_command(tmp_path: Path) -> None:
    write_minimal_briefing(tmp_path)
    data = minimal_runbook()
    data["agents"][0]["recommended_action"].pop("command")
    path = write_json(tmp_path / "agent_runbook.json", data)

    summary = validate_agent_runbook(path)
    codes = {item["code"] for item in summary["issues"]}

    assert summary["valid"] is False
    assert "pipeline_action_missing_command" in codes


def test_validate_agent_runbook_rejects_unknown_ready_agent(tmp_path: Path) -> None:
    write_minimal_briefing(tmp_path)
    data = minimal_runbook()
    data["ready_agents"] = ["A8", "A99"]
    path = write_json(tmp_path / "agent_runbook.json", data)

    summary = validate_agent_runbook(path)
    codes = {item["code"] for item in summary["issues"]}

    assert summary["valid"] is False
    assert "runbook_status_unknown_agent" in codes


def test_validate_agent_runbook_rejects_input_action_without_wave(tmp_path: Path) -> None:
    write_minimal_briefing(tmp_path)
    data = minimal_runbook()
    action = data["agents"][0]["recommended_action"]
    action.clear()
    action.update({"kind": "wait_for_or_prepare_input", "status": "waiting", "input_id": "observations"})
    data["ready_agents"] = []
    data["waiting_agents"] = ["A8"]
    path = write_json(tmp_path / "agent_runbook.json", data)

    summary = validate_agent_runbook(path)
    codes = {item["code"] for item in summary["issues"]}

    assert summary["valid"] is False
    assert "input_action_missing_wave" in codes


def test_validate_agent_runbook_rejects_stale_selected_tools(tmp_path: Path) -> None:
    write_minimal_briefing(tmp_path)
    data = minimal_runbook()
    data["agents"][0]["selected_tools"][0]["selected_tool"] = "stale"
    path = write_json(tmp_path / "agent_runbook.json", data)

    summary = validate_agent_runbook(path)
    codes = {item["code"] for item in summary["issues"]}

    assert summary["valid"] is False
    assert "runbook_agent_selected_tools_mismatch" in codes
