from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.export_project_input_plan import (  # noqa: E402
    bounded_live_probe_command,
    ensure_dota2_window_command,
    refresh_live_status_command,
    wait_for_recording_readiness_command,
)
from tools.validate_project_input_plan import validate_project_input_plan  # noqa: E402


def write_plan(path: Path, data: dict) -> Path:
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def input_entry(input_id: str, *, depends_on: list[str] | None = None, command: str | None = None) -> dict:
    return {
        "id": input_id,
        "owner": "A8" if input_id == "recording_readiness" else "A2",
        "live_required": input_id in {"recording_readiness", "observations"},
        "manual_required": False,
        "depends_on": depends_on or [],
        "commands": [{"step_id": input_id, "command": command or f"python tools/{input_id}.py"}],
    }


def test_validate_repo_project_input_plan() -> None:
    summary = validate_project_input_plan(ROOT / "docs" / "project_input_plan.json")

    assert summary["valid"] is True
    assert summary["error_count"] == 0


def test_validate_project_input_plan_rejects_dependency_blocked_next_action(tmp_path: Path) -> None:
    observations = input_entry("observations")
    cvat_frames = input_entry("cvat_frames", depends_on=["observations"])
    path = write_plan(
        tmp_path / "project_input_plan.json",
        {
            "format": "project_input_plan_v1",
            "valid": True,
            "inputs": [observations, cvat_frames],
            "next_action": cvat_frames,
        },
    )

    summary = validate_project_input_plan(path)

    assert summary["valid"] is False
    assert summary["issues"][0]["code"] == "next_action_has_unresolved_dependencies"
    assert summary["issues"][0]["unresolved_dependencies"] == ["observations"]


def test_validate_project_input_plan_requires_auto_configured_readiness(tmp_path: Path) -> None:
    readiness = input_entry(
        "recording_readiness",
        command="python tools/check_recording_readiness.py --config config.local.json --out recording_readiness.json",
    )
    path = write_plan(
        tmp_path / "project_input_plan.json",
        {
            "format": "project_input_plan_v1",
            "valid": True,
            "inputs": [readiness],
            "next_action": readiness,
        },
    )

    summary = validate_project_input_plan(path)

    assert summary["valid"] is False
    assert any(item["code"] == "recording_readiness_not_auto_configuring" for item in summary["issues"])


def test_validate_project_input_plan_accepts_auto_configured_readiness(tmp_path: Path) -> None:
    readiness = input_entry("recording_readiness", command=refresh_live_status_command())
    readiness["commands"] = [
        {"step_id": "refresh_live_status", "command": refresh_live_status_command()},
        {"step_id": "ensure_dota2_window", "command": ensure_dota2_window_command()},
        {"step_id": "wait_for_recording_readiness", "command": wait_for_recording_readiness_command()},
        {"step_id": "bounded_live_readiness_probe", "command": bounded_live_probe_command()},
    ]
    path = write_plan(
        tmp_path / "project_input_plan.json",
        {
            "format": "project_input_plan_v1",
            "valid": True,
            "inputs": [readiness],
            "next_action": readiness,
        },
    )

    summary = validate_project_input_plan(path)

    assert summary["valid"] is True
