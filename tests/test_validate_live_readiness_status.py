from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.export_live_readiness_status import export_live_readiness_status
from tools.validate_live_readiness_status import validate_live_readiness_status


def write_json(path: Path, data: dict) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path


def write_status_inputs(tmp_path: Path) -> dict[str, Path]:
    paths = {
        "readiness_path": tmp_path / "recording_readiness.json",
        "auto_configure_path": tmp_path / "readiness_auto_configure.json",
        "history_path": tmp_path / "recording_readiness_history.jsonl",
        "screen_phase_path": tmp_path / "dota_screen_phase.json",
        "window_diagnostics_path": tmp_path / "live_window_diagnostics.json",
        "project_input_plan_path": tmp_path / "docs" / "project_input_plan.json",
        "execution_queue_path": tmp_path / "docs" / "agent_execution_queue.json",
    }
    write_json(
        paths["readiness_path"],
        {
            "format": "recording_readiness_v1",
            "valid": True,
            "ready": False,
            "status": "waiting_for_in_game_hud",
            "reason": "Dota 2 window exists, but stable in-game HUD health/mana bars were not detected.",
            "phase_hint": {"phase": "non_game_hud_screen"},
            "display": {
                "monitor_count": 2,
                "monitors": [
                    {"index": 1, "left": 0, "top": 0, "width": 1920, "height": 1080, "primary": True},
                    {"index": 2, "left": 1920, "top": 0, "width": 1920, "height": 1080, "primary": False},
                ],
                "window_monitor": {"index": 1, "left": 0, "top": 0, "width": 1920, "height": 1080, "primary": True},
                "window_spans_multiple_monitors": False,
            },
            "hud": {"stable_frames": 0, "max_stable_frames": 0, "stable_frames_required": 3, "detected": False},
        },
    )
    write_json(
        paths["auto_configure_path"],
        {
            "format": "recording_readiness_auto_configure_v1",
            "ready": False,
            "status": "timeout",
            "attempt_count": 1,
            "reconfiguration_count": 0,
            "final_phase": "non_game_hud_screen",
        },
    )
    paths["history_path"].write_text(json.dumps({"attempt": 1, "phase": "non_game_hud_screen"}) + "\n", encoding="utf-8")
    write_json(
        paths["screen_phase_path"],
        {
            "format": "dota_screen_phase_v1",
            "valid": True,
            "classification": {
                "phase": "settings_or_menu_overlay",
                "confidence": 0.82,
                "operator_next_action": "close_menu_and_enter_local_practice_or_bot_game",
                "reasons": ["configured HUD ROIs are dark"],
            },
        },
    )
    write_json(
        paths["window_diagnostics_path"],
        {
            "format": "live_window_diagnostics_v1",
            "valid": True,
            "target_title": "Dota 2",
            "window_found": True,
            "monitor_count": 2,
            "matching_window_count": 1,
            "process_window_candidate_count": 1,
            "operator_next_action": "run_live_readiness_queue",
            "found_window": {"title": "Dota 2"},
            "processes": {
                "dota_process_running": True,
                "steam_process_running": True,
            },
        },
    )
    write_json(
        paths["project_input_plan_path"],
        {
            "next_action": {
                "id": "recording_readiness",
                "owner": "A8",
                "live_required": True,
                "manual_required": False,
                "commands": [{"command": "python tools/auto_configure_readiness.py --timeout 0"}],
            }
        },
    )
    write_json(
        paths["execution_queue_path"],
        {"recommended_default_command": "python tools/run_agent_execution_queue.py --group live_readiness --execute --refresh"},
    )
    return paths


def test_validate_repo_live_readiness_status() -> None:
    summary = validate_live_readiness_status(
        status_path=ROOT / "live_readiness_status.json",
        readiness_path=ROOT / "recording_readiness.json",
        auto_configure_path=ROOT / "readiness_auto_configure.json",
        history_path=ROOT / "recording_readiness_history.jsonl",
        screen_phase_path=ROOT / "dota_screen_phase.json",
        window_diagnostics_path=ROOT / "live_window_diagnostics.json",
        project_input_plan_path=ROOT / "docs" / "project_input_plan.json",
        execution_queue_path=ROOT / "docs" / "agent_execution_queue.json",
    )

    assert summary["format"] == "live_readiness_status_validation_v1"
    assert summary["valid"] is True
    assert summary["error_count"] == 0


def test_validate_live_readiness_status_accepts_matching_generated_file(tmp_path: Path) -> None:
    paths = write_status_inputs(tmp_path)
    status = export_live_readiness_status(**paths)
    status_path = write_json(tmp_path / "live_readiness_status.json", status)

    summary = validate_live_readiness_status(status_path=status_path, **paths)

    assert summary["valid"] is True


def test_validate_live_readiness_status_rejects_stale_operator_action(tmp_path: Path) -> None:
    paths = write_status_inputs(tmp_path)
    status = export_live_readiness_status(**paths)
    status["operator_next_action"] = "stale"
    status_path = write_json(tmp_path / "live_readiness_status.json", status)

    summary = validate_live_readiness_status(status_path=status_path, **paths)

    assert summary["valid"] is False
    assert any(issue["code"] == "live_readiness_status_operator_next_action_mismatch" for issue in summary["issues"])


def test_validate_live_readiness_status_rejects_bad_monitor_count(tmp_path: Path) -> None:
    paths = write_status_inputs(tmp_path)
    status = export_live_readiness_status(**paths)
    status["display"]["monitor_count"] = 99
    status_path = write_json(tmp_path / "live_readiness_status.json", status)

    summary = validate_live_readiness_status(status_path=status_path, **paths)

    assert summary["valid"] is False
    assert any(issue["code"] == "live_readiness_status_display_mismatch" for issue in summary["issues"])
    assert any(issue["code"] == "live_readiness_monitor_count_mismatch" for issue in summary["issues"])
