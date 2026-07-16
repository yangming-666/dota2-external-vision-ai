from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tests.test_run_pipeline_step import pipeline_paths
from tools.export_project_input_plan import wait_for_recording_readiness_command
from tools.run_agent_execution_queue import (
    command_with_live_timeout,
    command_with_window_timeout,
    command_without_window_launch,
    command_without_recording,
    run_agent_execution_queue,
    select_queue_entries,
)


def write_json(path: Path, data: dict) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def queue(path: Path) -> Path:
    dependency = {
        "agent_id": "A10",
        "action_kind": "prepare_dependencies",
        "action_status": "ready",
        "priority": 20,
        "target": "A10",
        "command": "python tools/run_ready_agent.py --agent A10 --execute --refresh",
        "safe_to_run_with_runner": True,
        "live_required": False,
        "manual_required": False,
    }
    live = {
        "agent_id": "A8",
        "action_kind": "run_pipeline_step",
        "action_status": "ready",
        "priority": 10,
        "target": "check_recording_readiness",
        "command": "python tools/run_ready_agent.py --agent A8 --execute --refresh",
        "safe_to_run_with_runner": True,
        "live_required": True,
        "manual_required": False,
    }
    return write_json(
        path,
        {
            "format": "agent_execution_queue_v1",
            "valid": True,
            "agent_count": 2,
            "ready_count": 2,
            "waiting_count": 0,
            "immediate": [live, dependency],
            "parallel_groups": [
                {"id": "dependency_prepare", "agents": [dependency], "agent_count": 1},
                {"id": "local_non_live", "agents": [dependency], "agent_count": 1},
                {
                    "id": "acceptance_validation",
                    "agents": [
                        {
                            "agent_id": "A5",
                            "action_kind": "acceptance_validation",
                            "action_status": "ready",
                            "priority": 35,
                            "target": "A5",
                            "command": "python tools/run_agent_acceptance.py --agent A5 --execute",
                            "safe_to_run_with_runner": True,
                            "live_required": False,
                            "manual_required": False,
                        }
                    ],
                    "agent_count": 1,
                },
                {"id": "live_readiness", "agents": [live], "agent_count": 1},
            ],
            "waiting": [],
            "recommended_default_command": live["command"],
        },
    )


def test_select_queue_entries_filters_by_group_and_agent(tmp_path: Path) -> None:
    data = json.loads(queue(tmp_path / "queue.json").read_text(encoding="utf-8"))

    selected = select_queue_entries(data, group_id="dependency_prepare", agent_ids=["A10"])

    assert [entry["agent_id"] for entry in selected] == ["A10"]
    with pytest.raises(ValueError, match="not in selected queue group"):
        select_queue_entries(data, group_id="dependency_prepare", agent_ids=["A8"])


def test_run_agent_execution_queue_plans_immediate_group(tmp_path: Path) -> None:
    summary = run_agent_execution_queue(
        queue_path=queue(tmp_path / "queue.json"),
        runbook_path=tmp_path / "runbook.json",
        work_packages_path=ROOT / "work_packages.json",
        open_source_stack_path=ROOT / "open_source_stack.json",
        dependency_decisions_path=ROOT / "dependency_decisions.json",
        dependency_plan_path=tmp_path / "dependency_install_plan.json",
        dependency_matrix_path=tmp_path / "dependency_matrix.json",
        pipeline_paths=pipeline_paths(tmp_path),
    )

    assert summary["format"] == "agent_execution_queue_run_v1"
    assert summary["valid"] is True
    assert summary["execute"] is False
    assert summary["selected_count"] == 2
    assert [item["status"] for item in summary["results"]] == ["planned", "planned"]


def test_run_agent_execution_queue_rejects_mixed_immediate_execute(tmp_path: Path) -> None:
    summary = run_agent_execution_queue(
        queue_path=queue(tmp_path / "queue.json"),
        runbook_path=tmp_path / "runbook.json",
        work_packages_path=ROOT / "work_packages.json",
        open_source_stack_path=ROOT / "open_source_stack.json",
        dependency_decisions_path=ROOT / "dependency_decisions.json",
        dependency_plan_path=tmp_path / "dependency_install_plan.json",
        dependency_matrix_path=tmp_path / "dependency_matrix.json",
        pipeline_paths=pipeline_paths(tmp_path),
        execute=True,
    )

    assert summary["valid"] is False
    assert "explicit --group" in summary["reason"]


def test_run_agent_execution_queue_executes_selected_group_with_injected_runner(tmp_path: Path) -> None:
    calls: list[dict] = []

    def runner(**kwargs) -> dict:
        calls.append(kwargs)
        return {"format": "ready_agent_run_v1", "valid": True, "status": "executed"}

    summary = run_agent_execution_queue(
        queue_path=queue(tmp_path / "queue.json"),
        runbook_path=tmp_path / "runbook.json",
        work_packages_path=ROOT / "work_packages.json",
        open_source_stack_path=ROOT / "open_source_stack.json",
        dependency_decisions_path=ROOT / "dependency_decisions.json",
        dependency_plan_path=tmp_path / "dependency_install_plan.json",
        dependency_matrix_path=tmp_path / "dependency_matrix.json",
        pipeline_paths=pipeline_paths(tmp_path),
        group_id="dependency_prepare",
        execute=True,
        agent_runner=runner,
    )

    assert summary["valid"] is True
    assert summary["selected_count"] == 1
    assert calls[0]["agent_id"] == "A10"
    assert calls[0]["execute"] is True


def test_run_agent_execution_queue_executes_acceptance_group_with_injected_runner(tmp_path: Path) -> None:
    calls: list[dict] = []

    def acceptance_runner(path: Path, agent_ids: list[str] | None = None, execute: bool = False) -> dict:
        calls.append({"path": path, "agent_ids": agent_ids, "execute": execute})
        return {"format": "agent_acceptance_plan_v1", "valid": True, "results": []}

    summary = run_agent_execution_queue(
        queue_path=queue(tmp_path / "queue.json"),
        runbook_path=tmp_path / "runbook.json",
        work_packages_path=ROOT / "work_packages.json",
        open_source_stack_path=ROOT / "open_source_stack.json",
        dependency_decisions_path=ROOT / "dependency_decisions.json",
        dependency_plan_path=tmp_path / "dependency_install_plan.json",
        dependency_matrix_path=tmp_path / "dependency_matrix.json",
        pipeline_paths=pipeline_paths(tmp_path),
        group_id="acceptance_validation",
        execute=True,
        acceptance_runner=acceptance_runner,
    )

    assert summary["valid"] is True
    assert summary["selected_count"] == 1
    assert calls == [{"path": ROOT / "work_packages.json", "agent_ids": ["A5"], "execute": True}]
    assert summary["results"][0]["action_kind"] == "acceptance_validation"


def test_run_agent_execution_queue_executes_auto_readiness_command_directly(tmp_path: Path) -> None:
    data_path = queue(tmp_path / "queue.json")
    data = json.loads(data_path.read_text(encoding="utf-8"))
    live = data["parallel_groups"][3]["agents"][0]
    live["command"] = wait_for_recording_readiness_command()
    data["immediate"][0]["command"] = live["command"]
    data_path.write_text(json.dumps(data), encoding="utf-8")
    calls: list[dict] = []

    def direct_runner(entry: dict, cwd: Path) -> dict:
        calls.append({"entry": entry, "cwd": cwd})
        return {"format": "direct_queue_command_run_v1", "valid": True, "status": "passed"}

    def agent_runner(**_kwargs) -> dict:
        raise AssertionError("auto readiness should not go through run_ready_agent")

    summary = run_agent_execution_queue(
        queue_path=data_path,
        runbook_path=tmp_path / "runbook.json",
        work_packages_path=ROOT / "work_packages.json",
        open_source_stack_path=ROOT / "open_source_stack.json",
        dependency_decisions_path=ROOT / "dependency_decisions.json",
        dependency_plan_path=tmp_path / "dependency_install_plan.json",
        dependency_matrix_path=tmp_path / "dependency_matrix.json",
        pipeline_paths=pipeline_paths(tmp_path),
        group_id="live_readiness",
        execute=True,
        agent_runner=agent_runner,
        direct_command_runner=direct_runner,
    )

    assert summary["valid"] is True
    assert calls[0]["entry"]["agent_id"] == "A8"
    assert "tools/run_live_readiness.py" in calls[0]["entry"]["command"]


def test_command_with_live_timeout_overrides_existing_timeout() -> None:
    command = wait_for_recording_readiness_command()

    updated = command_with_live_timeout(command, 5)

    assert "--timeout 5" in updated
    assert "--timeout 0" not in updated
    assert "--execute-recording" in updated


def test_command_without_recording_removes_execute_recording_flag() -> None:
    command = wait_for_recording_readiness_command()

    updated = command_without_recording(command)

    assert "--execute-recording" not in updated
    assert "--record-seconds 300" in updated


def test_command_without_window_launch_removes_launch_flag() -> None:
    command = wait_for_recording_readiness_command()

    updated = command_without_window_launch(command)

    assert "--launch-window" not in updated
    assert "tools/run_live_readiness.py" in updated


def test_command_with_window_timeout_overrides_existing_window_timeout() -> None:
    command = wait_for_recording_readiness_command()

    updated = command_with_window_timeout(command, 9)

    assert "--window-timeout 9" in updated
    assert "--window-timeout 120" not in updated


def test_run_agent_execution_queue_can_bound_live_readiness_probe(tmp_path: Path) -> None:
    data_path = queue(tmp_path / "queue.json")
    data = json.loads(data_path.read_text(encoding="utf-8"))
    live = data["parallel_groups"][3]["agents"][0]
    live["command"] = wait_for_recording_readiness_command()
    data["immediate"][0]["command"] = live["command"]
    data_path.write_text(json.dumps(data), encoding="utf-8")
    calls: list[dict] = []

    def direct_runner(entry: dict, cwd: Path) -> dict:
        calls.append({"entry": entry, "cwd": cwd})
        return {"format": "direct_queue_command_run_v1", "valid": True, "status": "passed"}

    summary = run_agent_execution_queue(
        queue_path=data_path,
        runbook_path=tmp_path / "runbook.json",
        work_packages_path=ROOT / "work_packages.json",
        open_source_stack_path=ROOT / "open_source_stack.json",
        dependency_decisions_path=ROOT / "dependency_decisions.json",
        dependency_plan_path=tmp_path / "dependency_install_plan.json",
        dependency_matrix_path=tmp_path / "dependency_matrix.json",
        pipeline_paths=pipeline_paths(tmp_path),
        group_id="live_readiness",
        execute=True,
        direct_command_runner=direct_runner,
        live_timeout=7,
        live_probe=True,
    )

    assert summary["valid"] is True
    assert summary["live_timeout_override_seconds"] == 7
    assert summary["live_probe"] is True
    assert calls[0]["entry"]["live_timeout_override_seconds"] == 7
    assert calls[0]["entry"]["live_probe"] is True
    assert "--timeout 7" in calls[0]["entry"]["command"]
    assert "--window-timeout 7" in calls[0]["entry"]["command"]
    assert "--timeout 0" not in calls[0]["entry"]["command"]
    assert "--window-timeout 120" not in calls[0]["entry"]["command"]
    assert "--execute-recording" not in calls[0]["entry"]["command"]
    assert "--launch-window" not in calls[0]["entry"]["command"]


def test_run_agent_execution_queue_treats_live_probe_not_ready_as_valid_diagnostic(tmp_path: Path) -> None:
    data_path = queue(tmp_path / "queue.json")
    data = json.loads(data_path.read_text(encoding="utf-8"))
    live = data["parallel_groups"][3]["agents"][0]
    live["command"] = wait_for_recording_readiness_command()
    data["immediate"][0]["command"] = live["command"]
    data_path.write_text(json.dumps(data), encoding="utf-8")
    paths = pipeline_paths(tmp_path)
    write_json(
        paths.recording_readiness,
        {
            "format": "recording_readiness_v1",
            "ready": False,
            "status": "waiting_for_in_game_hud",
            "reason": "Dota 2 window exists, but stable in-game HUD health/mana bars were not detected.",
            "phase_hint": {
                "phase": "hud_not_detected",
                "next_action": "Enter a local practice/replay game and wait until the bottom in-game HUD is visible.",
            },
            "window": {"title": "Dota 2", "left": 0, "top": 0, "width": 1920, "height": 1080},
            "display": {"monitor_count": 2},
            "hud": {"detected": False, "stable_frames": 1, "stable_frames_required": 3},
        },
    )
    write_json(
        paths.readiness_auto_configure,
        {
            "format": "recording_readiness_auto_configure_v1",
            "ready": False,
            "status": "timeout",
            "final_phase": "hud_not_detected",
        },
    )

    def direct_runner(_entry: dict, _cwd: Path) -> dict:
        return {
            "format": "direct_queue_command_run_v1",
            "valid": False,
            "status": "failed",
            "exit_code": 2,
            "stdout_tail": "{\"status\":\"timeout\"}",
            "stderr_tail": "",
        }

    summary = run_agent_execution_queue(
        queue_path=data_path,
        runbook_path=tmp_path / "runbook.json",
        work_packages_path=ROOT / "work_packages.json",
        open_source_stack_path=ROOT / "open_source_stack.json",
        dependency_decisions_path=ROOT / "dependency_decisions.json",
        dependency_plan_path=tmp_path / "dependency_install_plan.json",
        dependency_matrix_path=tmp_path / "dependency_matrix.json",
        pipeline_paths=paths,
        group_id="live_readiness",
        execute=True,
        direct_command_runner=direct_runner,
        live_timeout=5,
        live_probe=True,
    )

    result = summary["results"][0]["result"]
    assert summary["valid"] is True
    assert summary["results"][0]["valid"] is True
    assert result["status"] == "waiting"
    assert result["valid"] is True
    assert result["diagnostic_result"] is True
    assert result["live_wait_state"]["phase"] == "hud_not_detected"
    assert result["live_wait_state"]["readiness_status"] == "waiting_for_in_game_hud"
    assert result["live_wait_state"]["window_found"] is True
    assert result["live_wait_state"]["monitor_count"] == 2
    assert result["live_wait_state"]["hud_stable_frames"] == 1
    assert result["live_wait_state"]["hud_required_frames"] == 3


def test_run_agent_execution_queue_keeps_non_probe_not_ready_as_failed(tmp_path: Path) -> None:
    data_path = queue(tmp_path / "queue.json")
    data = json.loads(data_path.read_text(encoding="utf-8"))
    live = data["parallel_groups"][3]["agents"][0]
    live["command"] = wait_for_recording_readiness_command()
    data["immediate"][0]["command"] = live["command"]
    data_path.write_text(json.dumps(data), encoding="utf-8")

    def direct_runner(_entry: dict, _cwd: Path) -> dict:
        return {"format": "direct_queue_command_run_v1", "valid": False, "status": "failed", "exit_code": 2}

    summary = run_agent_execution_queue(
        queue_path=data_path,
        runbook_path=tmp_path / "runbook.json",
        work_packages_path=ROOT / "work_packages.json",
        open_source_stack_path=ROOT / "open_source_stack.json",
        dependency_decisions_path=ROOT / "dependency_decisions.json",
        dependency_plan_path=tmp_path / "dependency_install_plan.json",
        dependency_matrix_path=tmp_path / "dependency_matrix.json",
        pipeline_paths=pipeline_paths(tmp_path),
        group_id="live_readiness",
        execute=True,
        direct_command_runner=direct_runner,
    )

    assert summary["valid"] is False
    assert summary["results"][0]["result"]["status"] == "failed"


def test_run_agent_execution_queue_refreshes_once_after_group(tmp_path: Path) -> None:
    refresh_calls: list[dict] = []

    def refresher(**kwargs) -> dict:
        refresh_calls.append(kwargs)
        return {"format": "agent_artifacts_refresh_v1", "valid": True}

    summary = run_agent_execution_queue(
        queue_path=queue(tmp_path / "queue.json"),
        runbook_path=tmp_path / "runbook.json",
        work_packages_path=ROOT / "work_packages.json",
        open_source_stack_path=ROOT / "open_source_stack.json",
        dependency_decisions_path=ROOT / "dependency_decisions.json",
        dependency_plan_path=tmp_path / "dependency_install_plan.json",
        dependency_matrix_path=tmp_path / "dependency_matrix.json",
        pipeline_paths=pipeline_paths(tmp_path),
        group_id="dependency_prepare",
        refresh=True,
        artifact_refresher=refresher,
    )

    assert summary["valid"] is True
    assert summary["artifact_refresh"]["format"] == "agent_artifacts_refresh_v1"
    assert len(refresh_calls) == 1
