from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.export_agent_status_report import export_agent_status_report, render_markdown


def test_export_repo_agent_status_report() -> None:
    report = export_agent_status_report(
        ROOT / "docs" / "agent_dispatch.json",
        ROOT / "docs" / "agent_briefings" / "manifest.json",
        ROOT / "docs" / "agent_handoffs" / "manifest.json",
    )
    by_id = {agent["id"]: agent for agent in report["agents"]}

    assert report["format"] == "agent_status_report_v1"
    assert report["agent_count"] == 10
    assert "A8" in report["next_ready_agents"]
    assert by_id["A8"]["status"] == "ready"
    assert by_id["A8"]["ready_step"]["id"] == "check_recording_readiness"
    assert by_id["A2"]["status"] == "waiting"
    assert by_id["A2"]["ready_step"] is None
    assert by_id["A2"]["deliverable_count"] == len(by_id["A2"]["deliverables"])
    assert "observation_session_v1" in by_id["A2"]["deliverables"]
    assert by_id["A2"]["acceptance_commands"]
    assert by_id["A10"]["dependency_install"]["install_commands"] == []
    assert by_id["A10"]["dependency_install"]["action_counts"]["satisfy_project_inputs"] == 1
    assert "license_review" not in by_id["A3"]["dependency_install"]["action_counts"]


def test_render_markdown_contains_agent_table() -> None:
    report = {
        "format": "agent_status_report_v1",
        "agent_count": 1,
        "next_ready_agents": ["A2"],
        "agents": [
            {
                "id": "A2",
                "name": "Dataset/Annotation",
                "dispatch_status": "ready",
                "ready_pipeline_steps": [{"id": "record_observations"}],
                "dependency_install": {"action_counts": {"none": 1}},
                "recommended_next_action": {"kind": "pipeline_step", "id": "record_observations"},
            }
        ],
    }

    markdown = render_markdown(report)

    assert "# Agent Status Report" in markdown
    assert "| A2 Dataset/Annotation | ready | record_observations | none:1 | record_observations |" in markdown


def test_agent_status_report_cli_outputs_are_json_serializable(tmp_path: Path) -> None:
    report = export_agent_status_report(
        ROOT / "docs" / "agent_dispatch.json",
        ROOT / "docs" / "agent_briefings" / "manifest.json",
        ROOT / "docs" / "agent_handoffs" / "manifest.json",
    )
    path = tmp_path / "report.json"
    path.write_text(json.dumps(report), encoding="utf-8")

    loaded = json.loads(path.read_text(encoding="utf-8"))

    assert loaded["format"] == "agent_status_report_v1"
