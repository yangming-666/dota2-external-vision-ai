from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.export_remaining_input_gaps import export_remaining_input_gaps, render_markdown


def write_json(path: Path, data: dict) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return path


def test_export_remaining_input_gaps_marks_only_dependency_free_gap_unblocked(tmp_path: Path) -> None:
    plan = write_json(
        tmp_path / "project_input_plan.json",
        {
            "format": "project_input_plan_v1",
            "inputs": [
                {
                    "id": "recording_readiness",
                    "owner": "A8",
                    "title": "Dota 2 window and HUD readiness",
                    "live_required": True,
                    "manual_required": False,
                    "depends_on": [],
                    "missing_inputs": ["recording_readiness.json:ready"],
                    "needed_by": [{"step_id": "record_observations", "owner": "A2"}],
                    "commands": [{"step_id": "refresh_live_status", "command": "python tools/refresh_live_status.py"}],
                },
                {
                    "id": "observations",
                    "owner": "A2",
                    "title": "Read-only observation corpus",
                    "live_required": True,
                    "manual_required": False,
                    "depends_on": ["recording_readiness"],
                    "missing_inputs": ["observations/observations.jsonl"],
                    "commands": [{"step_id": "record_observations", "command": "python record_observations.py"}],
                },
            ],
        },
    )
    gates = write_json(
        tmp_path / "quality_gates.json",
        {"format": "quality_gates_v1", "status": "partial", "missing_inputs": ["observation_summary"]},
    )
    status = write_json(
        tmp_path / "live_readiness_status.json",
        {
            "format": "live_readiness_status_v1",
            "wait_summary": {
                "stage": "waiting_for_dota_window",
                "phase": "window_missing",
                "stability_progress": "0/3",
                "operator_next_action": "open_dota2",
            },
        },
    )

    summary = export_remaining_input_gaps(
        project_input_plan_path=plan,
        quality_gates_path=gates,
        live_readiness_status_path=status,
    )

    assert summary["format"] == "remaining_input_gaps_v1"
    assert summary["gap_count"] == 2
    assert summary["unblocked_gap_count"] == 1
    assert summary["next_gap"]["id"] == "recording_readiness"
    assert summary["live_wait_summary"]["phase"] == "window_missing"
    assert summary["quality_gate_missing_inputs"] == ["observation_summary"]
    assert summary["gaps"][1]["unblocked"] is False


def test_remaining_input_gaps_markdown_contains_action_table(tmp_path: Path) -> None:
    plan = write_json(
        tmp_path / "project_input_plan.json",
        {
            "format": "project_input_plan_v1",
            "inputs": [
                {
                    "id": "recording_readiness",
                    "owner": "A8",
                    "title": "Dota 2 window and HUD readiness",
                    "live_required": True,
                    "manual_required": False,
                    "depends_on": [],
                    "commands": [{"command": "python tools/refresh_live_status.py"}],
                }
            ],
        },
    )
    gates = write_json(tmp_path / "quality_gates.json", {"format": "quality_gates_v1", "status": "partial"})
    status = write_json(tmp_path / "live_readiness_status.json", {"format": "live_readiness_status_v1"})

    markdown = render_markdown(
        export_remaining_input_gaps(
            project_input_plan_path=plan,
            quality_gates_path=gates,
            live_readiness_status_path=status,
        )
    )

    assert "# Remaining Input Gaps" in markdown
    assert "| Priority | Owner | Gap | Unblocked | Live | Manual | Depends On | First Command |" in markdown
    assert "refresh_live_status.py" in markdown
