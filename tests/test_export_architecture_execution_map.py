from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.export_architecture_execution_map import export_architecture_execution_map, render_markdown  # noqa: E402


def test_architecture_execution_map_links_subsystems_to_agents_and_tools() -> None:
    summary = export_architecture_execution_map(
        ROOT / "open_source_stack.json",
        ROOT / "work_packages.json",
        ROOT / "dependency_decisions.json",
        ROOT / "docs/project_input_plan.json",
    )
    by_id = {item["id"]: item for item in summary["subsystems"]}

    assert summary["format"] == "architecture_execution_map_v1"
    assert summary["valid"] is True
    assert summary["subsystem_count"] == 12
    assert by_id["capture"]["owner"] == "A1"
    assert "mss" in by_id["capture"]["primary_tools"]
    assert "custom desktop duplication implementation" in by_id["capture"]["do_not_build"]
    assert by_id["world_detection"]["owner"] == "A3"
    assert by_id["world_detection"]["decision_phase"] == "adapter_boundary"


def test_architecture_execution_map_includes_current_project_inputs() -> None:
    summary = export_architecture_execution_map(
        ROOT / "open_source_stack.json",
        ROOT / "work_packages.json",
        ROOT / "dependency_decisions.json",
        ROOT / "docs/project_input_plan.json",
    )
    by_id = {item["id"]: item for item in summary["subsystems"]}
    a2_inputs = {item["id"] for item in by_id["annotation_dataset"]["current_project_inputs"]}
    event_bus_inputs = {item["id"] for item in by_id["event_bus"]["current_project_inputs"]}

    assert "observations" in a2_inputs
    assert "detection_manifest" in a2_inputs
    assert "recording_readiness" not in event_bus_inputs


def test_architecture_execution_map_markdown_is_dispatch_readable() -> None:
    summary = export_architecture_execution_map(
        ROOT / "open_source_stack.json",
        ROOT / "work_packages.json",
        ROOT / "dependency_decisions.json",
        ROOT / "docs/project_input_plan.json",
    )

    markdown = render_markdown(summary)

    assert "# Architecture Execution Map" in markdown
    assert "| Subsystem | Owner | Tools | Phase | Risk | Current Inputs | Do Not Build |" in markdown
    assert "world_detection" in markdown
