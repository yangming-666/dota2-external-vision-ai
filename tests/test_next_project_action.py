from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tests.test_plan_offline_pipeline import touch, write_recording_readiness  # noqa: E402
from tools.next_project_action import (  # noqa: E402
    ACCEPTANCE_VALIDATION_QUEUE_COMMAND,
    LIVE_READINESS_PROBE_COMMAND,
    LIVE_READINESS_QUEUE_COMMAND,
    build_next_action,
    render_markdown,
)
from tools.plan_offline_pipeline import PipelinePaths  # noqa: E402


def paths(tmp_path: Path) -> PipelinePaths:
    return PipelinePaths(
        config=tmp_path / "config.local.json",
        environment_check=tmp_path / "environment_check.json",
        code_quality=tmp_path / "code_quality.json",
        recording_readiness=tmp_path / "recording_readiness.json",
        suggested_config=tmp_path / "config.suggested.json",
        config_suggestion=tmp_path / "config_suggestion.json",
        config_backup=tmp_path / "config.local.json.bak",
        config_apply_summary=tmp_path / "config_apply_summary.json",
        readiness_auto_configure=tmp_path / "readiness_auto_configure.json",
        observations_dir=tmp_path / "observations",
        dataset_dir=tmp_path / "dataset",
        ocr_annotations=tmp_path / "ocr_annotations.json",
        ocr_labels=tmp_path / "ocr_labels.csv",
        ocr_image=tmp_path / "calibration_screenshot.png",
    )


def test_next_action_prefers_auto_configure_over_raw_readiness_check(tmp_path: Path) -> None:
    pipeline_paths = paths(tmp_path)
    touch(pipeline_paths.config)

    summary = build_next_action(ROOT / "work_packages.json", pipeline_paths)

    assert summary["format"] == "project_next_action_v1"
    assert summary["recommended"]["kind"] == "agent_execution_queue"
    assert summary["recommended"]["id"] == "live_readiness"
    assert summary["recommended"]["owner"] == "A8"
    assert summary["recommended"]["command"] == LIVE_READINESS_QUEUE_COMMAND
    assert summary["recommended"]["bounded_probe_command"] == LIVE_READINESS_PROBE_COMMAND
    assert summary["recommended"]["safe_to_execute"] is True
    assert {item["id"] for item in summary["ready_alternatives"]} >= {
        "check_recording_readiness",
        "code_quality_check",
        "auto_configure_readiness",
    }


def test_next_action_includes_live_readiness_diagnostics_when_available(tmp_path: Path) -> None:
    pipeline_paths = paths(tmp_path)
    touch(pipeline_paths.config)
    live_status = tmp_path / "live_readiness_status.json"
    live_status.write_text(
        json.dumps(
            {
                "format": "live_readiness_status_v1",
                "valid": True,
                "ready": False,
                "status": "waiting_for_dota_window",
                "phase": "window_missing",
                "screen_phase": {
                    "phase": "settings_or_menu_overlay",
                    "confidence": 0.82,
                    "operator_next_action": "close_menu_and_enter_local_practice_or_bot_game",
                    "reasons": ["configured HUD ROIs are dark"],
                    "source": "dota_screen_phase.json",
                },
                "reason": "Dota 2 window was not found.",
                "operator_next_action": "open_dota2_window_and_enter_local_or_bot_game",
                "window_found": False,
                "project_input_command_waits_forever": True,
                "display": {"monitor_count": 3},
                "hud": {"detected": False, "stable_frames": 0},
                "auto_configure": {"status": "timeout", "final_phase": "window_missing"},
                "window_diagnostics": {
                    "window_found": False,
                    "dota_process_running": False,
                    "steam_process_running": True,
                    "operator_next_action": "launch_dota2_from_steam_or_restore_client",
                },
            }
        )
        + "\n",
        encoding="utf-8",
    )

    summary = build_next_action(ROOT / "work_packages.json", pipeline_paths, live_status)
    diagnostics = summary["recommended"]["live_readiness"]

    assert summary["source_live_readiness_status"] == live_status.as_posix()
    assert diagnostics["phase"] == "window_missing"
    assert diagnostics["screen_phase"] is None
    assert diagnostics["operator_next_action"] == "open_dota2_window_and_enter_local_or_bot_game"
    assert diagnostics["monitor_count"] == 3
    assert diagnostics["window_found"] is False
    assert diagnostics["window_diagnostics"]["dota_process_running"] is False
    assert diagnostics["window_diagnostics"]["steam_process_running"] is True
    assert diagnostics["window_diagnostics"]["operator_next_action"] == "launch_dota2_from_steam_or_restore_client"
    assert diagnostics["hud_detected"] is False
    assert diagnostics["project_input_command_waits_forever"] is True
    assert diagnostics["auto_configure_final_phase"] == "window_missing"


def test_next_action_includes_acceptance_group_while_waiting_for_live_readiness(tmp_path: Path) -> None:
    pipeline_paths = paths(tmp_path)
    touch(pipeline_paths.config)
    queue = tmp_path / "agent_execution_queue.json"
    queue.write_text(
        json.dumps(
            {
                "format": "agent_execution_queue_v1",
                "parallel_groups": [
                    {
                        "id": "acceptance_validation",
                        "description": "Safe per-agent acceptance checks.",
                        "agent_count": 10,
                        "agents": [],
                    }
                ],
            }
        )
        + "\n",
        encoding="utf-8",
    )

    summary = build_next_action(
        ROOT / "work_packages.json",
        pipeline_paths,
        agent_execution_queue_path=queue,
    )
    waiting_actions = summary["recommended"]["while_waiting_actions"]

    assert summary["source_agent_execution_queue"] == queue.as_posix()
    assert waiting_actions[0]["id"] == "acceptance_validation"
    assert waiting_actions[0]["command"] == ACCEPTANCE_VALIDATION_QUEUE_COMMAND
    assert waiting_actions[0]["safe_to_execute"] is True
    assert waiting_actions[0]["agent_count"] == 10
    assert waiting_actions[0]["live_required"] is False


def test_next_action_includes_latest_acceptance_run_summary(tmp_path: Path) -> None:
    pipeline_paths = paths(tmp_path)
    touch(pipeline_paths.config)
    acceptance_run = tmp_path / "agent_acceptance_validation_run.json"
    acceptance_run.write_text(
        json.dumps(
            {
                "format": "agent_execution_queue_run_v1",
                "valid": True,
                "execute": True,
                "group": "acceptance_validation",
                "selected_count": 2,
                "results": [
                    {
                        "agent_id": "A1",
                        "valid": True,
                        "result": {"format": "agent_acceptance_plan_v1", "command_count": 1},
                    },
                    {
                        "agent_id": "A2",
                        "valid": True,
                        "result": {"format": "agent_acceptance_plan_v1", "command_count": 2},
                    },
                ],
            }
        )
        + "\n",
        encoding="utf-8",
    )

    summary = build_next_action(
        ROOT / "work_packages.json",
        pipeline_paths,
        acceptance_run_path=acceptance_run,
    )
    latest = summary["recommended"]["latest_acceptance_validation"]

    assert summary["source_acceptance_run"] == acceptance_run.as_posix()
    assert latest["valid"] is True
    assert latest["passed_agent_count"] == 2
    assert latest["failed_agent_count"] == 0
    assert latest["command_count"] == 3
    assert latest["passed_agents"] == ["A1", "A2"]


def test_next_action_recommends_recording_after_readiness_is_ready(tmp_path: Path) -> None:
    pipeline_paths = paths(tmp_path)
    touch(pipeline_paths.config)
    write_recording_readiness(pipeline_paths.recording_readiness, ready=True)

    summary = build_next_action(ROOT / "work_packages.json", pipeline_paths)

    assert summary["recommended"]["id"] == "record_observations"
    assert summary["recommended"]["owner"] == "A2"


def test_next_action_routes_raw_readiness_check_through_live_queue(tmp_path: Path) -> None:
    pipeline_paths = paths(tmp_path)
    touch(pipeline_paths.config)
    touch(pipeline_paths.readiness_auto_configure)

    summary = build_next_action(ROOT / "work_packages.json", pipeline_paths)

    assert summary["recommended"]["kind"] == "agent_execution_queue"
    assert summary["recommended"]["id"] == "live_readiness"
    assert summary["recommended"]["command"] == LIVE_READINESS_QUEUE_COMMAND


def test_next_action_reports_blocked_inputs(tmp_path: Path) -> None:
    pipeline_paths = paths(tmp_path)
    touch(pipeline_paths.config)

    summary = build_next_action(ROOT / "work_packages.json", pipeline_paths)
    blocked_by_id = {item["id"]: item for item in summary["blocked"]}

    assert "record_observations" in blocked_by_id
    assert "recording_readiness.json" in json.dumps(blocked_by_id["record_observations"])


def test_next_action_markdown_contains_command(tmp_path: Path) -> None:
    pipeline_paths = paths(tmp_path)
    touch(pipeline_paths.config)
    summary = build_next_action(ROOT / "work_packages.json", pipeline_paths)

    markdown = render_markdown(summary)

    assert "# Next Project Action" in markdown
    assert "tools/run_agent_execution_queue.py --group live_readiness --execute --refresh" in markdown
    assert "--live-timeout 30" in markdown
    assert "--live-probe" in markdown


def test_next_action_markdown_contains_live_readiness_diagnostics(tmp_path: Path) -> None:
    summary = {
        "ready_step_count": 1,
        "blocked_step_count": 2,
        "recommended": {
            "id": "live_readiness",
            "command": LIVE_READINESS_QUEUE_COMMAND,
            "bounded_probe_command": LIVE_READINESS_PROBE_COMMAND,
            "reason": "test",
            "live_readiness": {
                "phase": "window_missing",
                "screen_phase": {
                    "phase": "settings_or_menu_overlay",
                    "confidence": 0.82,
                },
                "operator_next_action": "open_dota2_window_and_enter_local_or_bot_game",
                "monitor_count": 3,
                "hud_detected": False,
                "window_diagnostics": {
                    "dota_process_running": False,
                    "steam_process_running": True,
                    "operator_next_action": "launch_dota2_from_steam_or_restore_client",
                },
            },
            "while_waiting_actions": [
                {
                    "id": "acceptance_validation",
                    "description": "Safe per-agent acceptance checks.",
                    "command": ACCEPTANCE_VALIDATION_QUEUE_COMMAND,
                }
            ],
            "latest_acceptance_validation": {
                "valid": True,
                "passed_agent_count": 10,
                "selected_count": 10,
                "command_count": 12,
            },
        },
    }

    markdown = render_markdown(summary)

    assert "Live readiness:" in markdown
    assert "Bounded live probe:" in markdown
    assert LIVE_READINESS_PROBE_COMMAND in markdown
    assert "window_missing" in markdown
    assert "settings_or_menu_overlay" in markdown
    assert "open_dota2_window_and_enter_local_or_bot_game" in markdown
    assert "Dota process running" in markdown
    assert "launch_dota2_from_steam_or_restore_client" in markdown
    assert "While waiting:" in markdown
    assert ACCEPTANCE_VALIDATION_QUEUE_COMMAND in markdown
    assert "Latest acceptance validation:" in markdown
    assert "10/10" in markdown
