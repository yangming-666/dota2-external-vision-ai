from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.export_agent_execution_plan import export_agent_execution_plan, render_markdown  # noqa: E402


def load_plan() -> dict:
    return export_agent_execution_plan(
        ROOT / "docs/project_input_plan.json",
        ROOT / "docs/architecture_execution_map.json",
        ROOT / "docs/agent_dispatch.json",
    )


def test_agent_execution_plan_orders_inputs_by_dependency_waves() -> None:
    summary = load_plan()
    by_id = {unit["input_id"]: unit for wave in summary["waves"] for unit in wave["units"]}

    assert summary["format"] == "agent_execution_plan_v1"
    assert summary["valid"] is True
    assert by_id["recording_readiness"]["wave"] == 1
    assert by_id["observations"]["wave"] > by_id["recording_readiness"]["wave"]
    assert by_id["cvat_frames"]["wave"] > by_id["observations"]["wave"]
    assert by_id["detection_manifest"]["wave"] > by_id["cvat_frames"]["wave"]
    assert by_id["detection_predictions"]["wave"] > by_id["detection_manifest"]["wave"]


def test_agent_execution_plan_keeps_parallel_agent_lanes() -> None:
    summary = load_plan()
    first_wave = summary["waves"][0]
    lanes = {lane["agent_id"]: lane["inputs"] for lane in first_wave["agent_lanes"]}

    assert "A8" in summary["current_ready_agents"]
    assert lanes["A8"] == ["recording_readiness"]
    assert any(unit["live_required"] for unit in first_wave["units"])


def test_agent_execution_plan_markdown_is_dispatch_readable() -> None:
    markdown = render_markdown(load_plan())

    assert "# Agent Execution Plan" in markdown
    assert "## Wave 1" in markdown
    assert "| Priority | Owner | Input | Live | Manual | Affected Agents | Subsystems | First Command |" in markdown
    assert "recording_readiness" in markdown
