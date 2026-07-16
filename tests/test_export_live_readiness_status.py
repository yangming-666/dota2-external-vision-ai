from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.export_live_readiness_status import export_live_readiness_status  # noqa: E402


def write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def test_live_readiness_status_reports_window_missing_without_waiting(tmp_path: Path) -> None:
    readiness = tmp_path / "recording_readiness.json"
    auto_configure = tmp_path / "readiness_auto_configure.json"
    history = tmp_path / "recording_readiness_history.jsonl"
    screen_phase = tmp_path / "dota_screen_phase.json"
    window_diagnostics = tmp_path / "live_window_diagnostics.json"
    project_input_plan = tmp_path / "docs" / "project_input_plan.json"
    execution_queue = tmp_path / "docs" / "agent_execution_queue.json"

    write_json(
        readiness,
        {
            "format": "recording_readiness_v1",
            "valid": True,
            "ready": False,
            "status": "waiting_for_dota_window",
            "reason": "Dota 2 window was not found.",
            "phase_hint": {"phase": "window_missing"},
            "display": {"monitor_count": 3, "selected_monitor": None},
            "hud": {"detected": False},
        },
    )
    write_json(
        auto_configure,
        {
            "format": "recording_readiness_auto_configure_v1",
            "ready": False,
            "status": "timeout",
            "attempt_count": 2,
            "reconfiguration_count": 0,
            "final_phase": "window_missing",
        },
    )
    history.write_text(
        "\n".join(
            [
                json.dumps({"attempt": 1, "phase": "window_missing"}),
                json.dumps({"attempt": 2, "phase": "window_missing"}),
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    write_json(
        screen_phase,
        {
            "format": "dota_screen_phase_v1",
            "valid": True,
            "readiness_phase": "window_missing",
            "classification": {
                "phase": "settings_or_menu_overlay",
                "confidence": 0.82,
                "operator_next_action": "close_menu_and_enter_local_practice_or_bot_game",
                "reasons": ["configured HUD ROIs are dark"],
            },
        },
    )
    write_json(
        window_diagnostics,
        {
            "format": "live_window_diagnostics_v1",
            "valid": True,
            "target_title": "Dota 2",
            "window_found": False,
            "monitor_count": 3,
            "matching_window_count": 0,
            "process_window_candidate_count": 0,
            "operator_next_action": 'open_dota2_or_adjust_config_window_title="Dota 2"',
            "processes": {
                "dota_process_running": False,
                "steam_process_running": False,
            },
        },
    )
    write_json(
        project_input_plan,
        {
            "next_action": {
                "id": "recording_readiness",
                "owner": "A8",
                "live_required": True,
                "manual_required": False,
                "commands": [
                    {
                        "step_id": "wait_for_recording_readiness",
                        "command": "python tools/auto_configure_readiness.py --timeout 0 --execute-recording",
                    }
                ],
            }
        },
    )
    write_json(
        execution_queue,
        {
            "recommended_default_command": (
                "python tools/run_agent_execution_queue.py --group live_readiness --execute --refresh"
            )
        },
    )

    summary = export_live_readiness_status(
        readiness_path=readiness,
        auto_configure_path=auto_configure,
        history_path=history,
        screen_phase_path=screen_phase,
        window_diagnostics_path=window_diagnostics,
        project_input_plan_path=project_input_plan,
        execution_queue_path=execution_queue,
    )

    assert summary["format"] == "live_readiness_status_v1"
    assert summary["valid"] is True
    assert summary["ready"] is False
    assert summary["status"] == "waiting_for_dota_window"
    assert summary["phase"] == "window_missing"
    assert summary["screen_phase"] is None
    assert summary["operator_next_action"] == 'open_dota2_or_adjust_config_window_title="Dota 2"'
    assert summary["wait_summary"] == {
        "stage": "waiting_for_dota_window",
        "phase": "window_missing",
        "window_found": False,
        "hud_detected": False,
        "stable_frames": None,
        "stable_frames_required": None,
        "stability_progress": None,
        "operator_next_action": 'open_dota2_or_adjust_config_window_title="Dota 2"',
    }
    assert summary["window_diagnostics"]["window_found"] is False
    assert summary["window_diagnostics"]["dota_process_running"] is False
    assert summary["window_diagnostics"]["steam_process_running"] is False
    assert summary["window_diagnostics"]["monitor_count"] == 3
    assert summary["recommended_command"].startswith("python tools/run_agent_execution_queue.py")
    assert summary["recommended_command_waits_forever"] is False
    assert summary["project_input_command_waits_forever"] is True
    assert summary["window_found"] is False
    assert summary["display"]["monitor_count"] == 3
    assert summary["hud"]["detected"] is False
    assert summary["auto_configure"]["final_phase"] == "window_missing"
    assert summary["history_tail_count"] == 2


def test_live_readiness_status_handles_missing_inputs(tmp_path: Path) -> None:
    summary = export_live_readiness_status(
        readiness_path=tmp_path / "missing_readiness.json",
        auto_configure_path=tmp_path / "missing_auto.json",
        history_path=tmp_path / "missing_history.jsonl",
        screen_phase_path=tmp_path / "missing_screen_phase.json",
        window_diagnostics_path=tmp_path / "missing_live_window_diagnostics.json",
        project_input_plan_path=tmp_path / "missing_plan.json",
        execution_queue_path=tmp_path / "missing_queue.json",
    )

    assert summary["valid"] is True
    assert summary["ready"] is False
    assert summary["status"] == "missing_readiness_report"
    assert summary["screen_phase"] is None
    assert summary["operator_next_action"] == "run_live_readiness_queue"
    assert summary["wait_summary"]["stage"] == "waiting_for_dota_window"
    assert summary["wait_summary"]["operator_next_action"] == "run_live_readiness_queue"
    assert summary["recommended_command"] is None
    assert summary["history_tail_count"] == 0
