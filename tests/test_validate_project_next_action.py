from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tests.test_next_project_action import paths  # noqa: E402
from tests.test_plan_offline_pipeline import touch  # noqa: E402
from tools.next_project_action import build_next_action, render_markdown  # noqa: E402
from tools.validate_project_next_action import validate_project_next_action  # noqa: E402


def write_json(path: Path, data: dict) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return path


def queue(path: Path) -> Path:
    return write_json(
        path,
        {
            "format": "agent_execution_queue_v1",
            "parallel_groups": [
                {
                    "id": "acceptance_validation",
                    "description": "Safe per-agent acceptance checks.",
                    "agent_count": 1,
                    "agents": [{"agent_id": "A1"}],
                }
            ],
            "recommended_default_command": "python tools/run_agent_execution_queue.py --group live_readiness --execute --refresh",
        },
    )


def acceptance_run(path: Path) -> Path:
    return write_json(
        path,
        {
            "format": "agent_execution_queue_run_v1",
            "valid": True,
            "execute": True,
            "group": "acceptance_validation",
            "selected_count": 1,
            "results": [{"agent_id": "A1", "valid": True, "result": {"command_count": 1}}],
        },
    )


def live_status(path: Path, *, window_found: bool = False) -> Path:
    return write_json(
        path,
        {
            "format": "live_readiness_status_v1",
            "ready": False,
            "status": "waiting_for_dota_window",
            "phase": "window_missing",
            "window_found": window_found,
            "screen_phase": {
                "phase": "settings_or_menu_overlay",
                "confidence": 0.82,
                "operator_next_action": "close_menu_and_enter_local_practice_or_bot_game",
                "reasons": ["configured HUD ROIs are dark"],
                "source": "dota_screen_phase.json",
            },
            "operator_next_action": "open_dota2_window_and_enter_local_or_bot_game",
            "display": {"monitor_count": 3},
            "hud": {"detected": False},
        },
    )


def test_validate_project_next_action_accepts_matching_generated_file(tmp_path: Path) -> None:
    pipeline_paths = paths(tmp_path)
    touch(pipeline_paths.config)
    queue_path = queue(tmp_path / "queue.json")
    acceptance_path = acceptance_run(tmp_path / "acceptance.json")
    live_path = live_status(tmp_path / "live.json")
    generated = build_next_action(
        ROOT / "work_packages.json",
        pipeline_paths,
        live_path,
        queue_path,
        acceptance_path,
    )
    next_action_path = write_json(tmp_path / "project_next_action.json", generated)
    markdown_path = tmp_path / "project_next_action.md"
    markdown_path.write_text(render_markdown(generated), encoding="utf-8")

    summary = validate_project_next_action(
        project_next_action_path=next_action_path,
        project_next_action_markdown_path=markdown_path,
        work_packages_path=ROOT / "work_packages.json",
        pipeline_paths=pipeline_paths,
        live_readiness_status_path=live_path,
        agent_execution_queue_path=queue_path,
        acceptance_run_path=acceptance_path,
    )

    assert summary["format"] == "project_next_action_validation_v1"
    assert summary["valid"] is True
    assert summary["error_count"] == 0


def test_validate_project_next_action_rejects_stale_command(tmp_path: Path) -> None:
    pipeline_paths = paths(tmp_path)
    touch(pipeline_paths.config)
    queue_path = queue(tmp_path / "queue.json")
    acceptance_path = acceptance_run(tmp_path / "acceptance.json")
    live_path = live_status(tmp_path / "live.json")
    generated = build_next_action(
        ROOT / "work_packages.json",
        pipeline_paths,
        live_path,
        queue_path,
        acceptance_path,
    )
    generated["recommended"]["command"] = "python tools/check_recording_readiness.py"
    next_action_path = write_json(tmp_path / "project_next_action.json", generated)
    markdown_path = tmp_path / "project_next_action.md"
    markdown_path.write_text(render_markdown(generated), encoding="utf-8")

    summary = validate_project_next_action(
        project_next_action_path=next_action_path,
        project_next_action_markdown_path=markdown_path,
        work_packages_path=ROOT / "work_packages.json",
        pipeline_paths=pipeline_paths,
        live_readiness_status_path=live_path,
        agent_execution_queue_path=queue_path,
        acceptance_run_path=acceptance_path,
    )

    assert summary["valid"] is False
    assert any(issue["code"] == "recommended_command_mismatch" for issue in summary["issues"])


def test_validate_project_next_action_rejects_stale_acceptance_summary(tmp_path: Path) -> None:
    pipeline_paths = paths(tmp_path)
    touch(pipeline_paths.config)
    queue_path = queue(tmp_path / "queue.json")
    acceptance_path = acceptance_run(tmp_path / "acceptance.json")
    live_path = live_status(tmp_path / "live.json")
    generated = build_next_action(
        ROOT / "work_packages.json",
        pipeline_paths,
        live_path,
        queue_path,
        acceptance_path,
    )
    generated["recommended"]["latest_acceptance_validation"]["passed_agent_count"] = 0
    next_action_path = write_json(tmp_path / "project_next_action.json", generated)
    markdown_path = tmp_path / "project_next_action.md"
    markdown_path.write_text(render_markdown(generated), encoding="utf-8")

    summary = validate_project_next_action(
        project_next_action_path=next_action_path,
        project_next_action_markdown_path=markdown_path,
        work_packages_path=ROOT / "work_packages.json",
        pipeline_paths=pipeline_paths,
        live_readiness_status_path=live_path,
        agent_execution_queue_path=queue_path,
        acceptance_run_path=acceptance_path,
    )

    assert summary["valid"] is False
    assert any(issue["code"] == "latest_acceptance_passed_agent_count_mismatch" for issue in summary["issues"])


def test_validate_project_next_action_rejects_stale_screen_phase(tmp_path: Path) -> None:
    pipeline_paths = paths(tmp_path)
    touch(pipeline_paths.config)
    queue_path = queue(tmp_path / "queue.json")
    acceptance_path = acceptance_run(tmp_path / "acceptance.json")
    live_path = live_status(tmp_path / "live.json", window_found=True)
    generated = build_next_action(
        ROOT / "work_packages.json",
        pipeline_paths,
        live_path,
        queue_path,
        acceptance_path,
    )
    generated["recommended"]["live_readiness"]["screen_phase"]["phase"] = "stale_phase"
    next_action_path = write_json(tmp_path / "project_next_action.json", generated)
    markdown_path = tmp_path / "project_next_action.md"
    markdown_path.write_text(render_markdown(generated), encoding="utf-8")

    summary = validate_project_next_action(
        project_next_action_path=next_action_path,
        project_next_action_markdown_path=markdown_path,
        work_packages_path=ROOT / "work_packages.json",
        pipeline_paths=pipeline_paths,
        live_readiness_status_path=live_path,
        agent_execution_queue_path=queue_path,
        acceptance_run_path=acceptance_path,
    )

    assert summary["valid"] is False
    assert any(issue["code"] == "live_readiness_screen_phase_mismatch" for issue in summary["issues"])


def test_validate_project_next_action_rejects_stale_markdown(tmp_path: Path) -> None:
    pipeline_paths = paths(tmp_path)
    touch(pipeline_paths.config)
    queue_path = queue(tmp_path / "queue.json")
    acceptance_path = acceptance_run(tmp_path / "acceptance.json")
    live_path = live_status(tmp_path / "live.json")
    generated = build_next_action(
        ROOT / "work_packages.json",
        pipeline_paths,
        live_path,
        queue_path,
        acceptance_path,
    )
    next_action_path = write_json(tmp_path / "project_next_action.json", generated)
    markdown_path = tmp_path / "project_next_action.md"
    markdown_path.write_text("stale markdown\n", encoding="utf-8")

    summary = validate_project_next_action(
        project_next_action_path=next_action_path,
        project_next_action_markdown_path=markdown_path,
        work_packages_path=ROOT / "work_packages.json",
        pipeline_paths=pipeline_paths,
        live_readiness_status_path=live_path,
        agent_execution_queue_path=queue_path,
        acceptance_run_path=acceptance_path,
    )

    assert summary["valid"] is False
    assert any(issue["code"] == "project_next_action_markdown_mismatch" for issue in summary["issues"])


def test_validate_repo_project_next_action() -> None:
    summary = validate_project_next_action(
        project_next_action_path=ROOT / "docs" / "project_next_action.json",
        project_next_action_markdown_path=ROOT / "docs" / "project_next_action.md",
        work_packages_path=ROOT / "work_packages.json",
        pipeline_paths=paths(ROOT),
        live_readiness_status_path=ROOT / "live_readiness_status.json",
        agent_execution_queue_path=ROOT / "docs" / "agent_execution_queue.json",
        acceptance_run_path=ROOT / "agent_acceptance_validation_run.json",
    )

    assert summary["valid"] is True
