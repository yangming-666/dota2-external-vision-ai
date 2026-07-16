from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.export_agent_runbook import export_agent_runbook, render_markdown  # noqa: E402


def load_runbook() -> dict:
    return export_agent_runbook(
        ROOT / "docs/agent_dispatch.json",
        ROOT / "docs/agent_execution_plan.json",
        ROOT / "docs/agent_backlog.json",
        ROOT / "docs/agent_briefings/manifest.json",
    )


def test_agent_runbook_recommends_ready_pipeline_step_for_a8() -> None:
    summary = load_runbook()
    by_id = {agent["id"]: agent for agent in summary["agents"]}
    action = by_id["A8"]["recommended_action"]

    assert summary["format"] == "agent_runbook_v1"
    assert summary["valid"] is True
    assert "A8" in summary["ready_agents"]
    assert action["kind"] == "run_pipeline_step"
    assert action["id"] == "check_recording_readiness"


def test_agent_runbook_preserves_execution_wave_context_for_waiting_agents() -> None:
    summary = load_runbook()
    by_id = {agent["id"]: agent for agent in summary["agents"]}

    assert by_id["A2"]["recommended_action"]["input_id"] == "observations"
    assert by_id["A2"]["recommended_action"]["wave"] == 2


def test_agent_runbook_does_not_wait_for_completed_a10_ocr_project_inputs() -> None:
    summary = load_runbook()
    by_id = {agent["id"]: agent for agent in summary["agents"]}
    action = by_id["A10"]["recommended_action"]

    assert action["kind"] != "wait_for_or_prepare_input"


def test_agent_runbook_summarizes_final_selected_tools() -> None:
    summary = load_runbook()
    by_id = {agent["id"]: agent for agent in summary["agents"]}
    selected = {item["subsystem_id"]: item for item in by_id["A3"]["selected_tools"]}

    assert by_id["A3"]["tool_selection_decision_count"] >= 2
    assert selected["world_detection"]["selected_tool"] == "RF-DETR"
    assert selected["tracking"]["selected_tool"] == "Norfair"


def test_agent_runbook_markdown_contains_dispatch_table() -> None:
    markdown = render_markdown(load_runbook())

    assert "# Agent Runbook" in markdown
    assert "| Agent | Status | Recommended Action | Target | Command |" in markdown
    assert "check_recording_readiness" in markdown
