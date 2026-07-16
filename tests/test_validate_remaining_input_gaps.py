from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.export_remaining_input_gaps import export_remaining_input_gaps, render_markdown
from tools.validate_remaining_input_gaps import validate_remaining_input_gaps


def write_json(path: Path, data: dict) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return path


def source_files(tmp_path: Path) -> dict[str, Path]:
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
    return {"plan": plan, "gates": gates, "status": status}


def test_validate_remaining_input_gaps_accepts_matching_files(tmp_path: Path) -> None:
    sources = source_files(tmp_path)
    summary = export_remaining_input_gaps(
        project_input_plan_path=sources["plan"],
        quality_gates_path=sources["gates"],
        live_readiness_status_path=sources["status"],
    )
    input_path = write_json(tmp_path / "remaining_input_gaps.json", summary)
    markdown_path = tmp_path / "remaining_input_gaps.md"
    markdown_path.write_text(render_markdown(summary), encoding="utf-8")

    validation = validate_remaining_input_gaps(
        input_path=input_path,
        markdown_path=markdown_path,
        project_input_plan_path=sources["plan"],
        quality_gates_path=sources["gates"],
        live_readiness_status_path=sources["status"],
    )

    assert validation["format"] == "remaining_input_gaps_validation_v1"
    assert validation["valid"] is True
    assert validation["error_count"] == 0


def test_validate_remaining_input_gaps_rejects_stale_markdown(tmp_path: Path) -> None:
    sources = source_files(tmp_path)
    summary = export_remaining_input_gaps(
        project_input_plan_path=sources["plan"],
        quality_gates_path=sources["gates"],
        live_readiness_status_path=sources["status"],
    )
    input_path = write_json(tmp_path / "remaining_input_gaps.json", summary)
    markdown_path = tmp_path / "remaining_input_gaps.md"
    markdown_path.write_text("stale\n", encoding="utf-8")

    validation = validate_remaining_input_gaps(
        input_path=input_path,
        markdown_path=markdown_path,
        project_input_plan_path=sources["plan"],
        quality_gates_path=sources["gates"],
        live_readiness_status_path=sources["status"],
    )

    assert validation["valid"] is False
    assert any(issue["code"] == "remaining_input_gaps_markdown_mismatch" for issue in validation["issues"])
