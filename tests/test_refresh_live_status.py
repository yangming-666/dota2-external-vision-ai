from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.refresh_live_status import one_line, refresh_live_status


def write_json(path: Path, data: dict) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return path


def test_refresh_live_status_writes_diagnostics_status_and_summary(monkeypatch, tmp_path: Path) -> None:
    readiness = write_json(
        tmp_path / "recording_readiness.json",
        {
            "format": "recording_readiness_v1",
            "ready": False,
            "status": "waiting_for_dota_window",
            "reason": "Dota 2 window was not found.",
            "phase_hint": {"phase": "window_missing"},
            "display": {"monitor_count": 2, "monitors": []},
            "hud": {"detected": False, "stable_frames": 0, "stable_frames_required": 3},
        },
    )
    auto = write_json(
        tmp_path / "readiness_auto_configure.json",
        {
            "format": "recording_readiness_auto_configure_v1",
            "ready": False,
            "status": "timeout",
            "attempt_count": 1,
            "reconfiguration_count": 0,
            "final_phase": "window_missing",
        },
    )
    history = tmp_path / "recording_readiness_history.jsonl"
    history.write_text(json.dumps({"attempt": 1, "phase": "window_missing"}) + "\n", encoding="utf-8")
    screen_phase = write_json(tmp_path / "dota_screen_phase.json", {"format": "dota_screen_phase_v1", "valid": False})
    project_input_plan = write_json(
        tmp_path / "docs" / "project_input_plan.json",
        {"next_action": {"id": "recording_readiness", "commands": []}},
    )
    queue = write_json(
        tmp_path / "docs" / "agent_execution_queue.json",
        {"recommended_default_command": "python tools/run_agent_execution_queue.py --group live_readiness --execute"},
    )
    window_diagnostics = tmp_path / "live_window_diagnostics.json"
    status_out = tmp_path / "live_readiness_status.json"

    monkeypatch.setattr(
        "tools.refresh_live_status.export_live_window_diagnostics",
        lambda config_path, title=None: {
            "format": "live_window_diagnostics_v1",
            "valid": True,
            "target_title": "Dota 2",
            "window_found": False,
            "monitor_count": 2,
            "operator_next_action": 'open_dota2_or_adjust_config_window_title="Dota 2"',
            "processes": {"dota_process_running": False, "steam_process_running": True},
            "matching_window_count": 0,
            "process_window_candidate_count": 0,
        },
    )

    summary = refresh_live_status(
        config_path=tmp_path / "config.local.json",
        readiness_path=readiness,
        auto_configure_path=auto,
        history_path=history,
        screen_phase_path=screen_phase,
        window_diagnostics_path=window_diagnostics,
        project_input_plan_path=project_input_plan,
        execution_queue_path=queue,
        status_out_path=status_out,
    )

    assert summary["format"] == "live_status_refresh_v1"
    assert summary["valid"] is True
    assert summary["ready"] is False
    assert summary["wait_summary"]["stage"] == "waiting_for_dota_window"
    assert 'action=open_dota2_or_adjust_config_window_title="Dota 2"' in summary["line"]
    assert window_diagnostics.is_file()
    assert status_out.is_file()


def test_one_line_includes_stage_phase_progress_and_action() -> None:
    line = one_line(
        {
            "ready": False,
            "wait_summary": {
                "stage": "waiting_for_in_game_hud",
                "phase": "hud_not_detected",
                "stability_progress": "1/3",
                "operator_next_action": "wait_until_in_game_hud_is_visible",
            },
        }
    )

    assert line == (
        "ready=False stage=waiting_for_in_game_hud phase=hud_not_detected "
        "stable=1/3 action=wait_until_in_game_hud_is_visible"
    )
