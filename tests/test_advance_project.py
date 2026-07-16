from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tests.test_next_project_action import paths  # noqa: E402
from tests.test_plan_offline_pipeline import touch  # noqa: E402
from tools.advance_project import advance_project  # noqa: E402
from tools.next_project_action import LIVE_READINESS_QUEUE_COMMAND  # noqa: E402


def next_action(step_id: str = "auto_configure_readiness", safe: bool = True) -> dict:
    return {
        "format": "project_next_action_v1",
        "recommended": {
            "kind": "pipeline_step",
            "id": step_id,
            "owner": "A8",
            "command": f"python tools/{step_id}.py",
            "safe_to_execute": safe,
        },
        "ready_alternatives": [],
        "blocked": [],
    }


def queue_next_action(safe: bool = True) -> dict:
    return {
        "format": "project_next_action_v1",
        "recommended": {
            "kind": "agent_execution_queue",
            "id": "live_readiness",
            "owner": "A8",
            "command": LIVE_READINESS_QUEUE_COMMAND,
            "safe_to_execute": safe,
        },
        "ready_alternatives": [],
        "blocked": [],
    }


def test_advance_project_plans_without_execution(tmp_path: Path) -> None:
    pipeline_paths = paths(tmp_path)
    touch(pipeline_paths.config)

    summary = advance_project(
        work_packages_path=ROOT / "work_packages.json",
        open_source_stack_path=ROOT / "open_source_stack.json",
        dependency_decisions_path=ROOT / "dependency_decisions.json",
        pipeline_paths=pipeline_paths,
        next_action_builder=lambda *_args: next_action(),
    )

    assert summary["format"] == "project_advance_v1"
    assert summary["execute"] is False
    assert summary["recommended"]["id"] == "auto_configure_readiness"
    assert summary["execution"] is None


def test_advance_project_executes_recommended_safe_step(tmp_path: Path) -> None:
    pipeline_paths = paths(tmp_path)
    calls: list[dict] = []

    def runner(paths_arg, step_ids=None, execute=False, **_kwargs) -> dict:
        calls.append({"paths": paths_arg, "step_ids": step_ids, "execute": execute})
        return {"format": "pipeline_step_run_v1", "valid": True, "results": [{"id": step_ids[0], "status": "passed"}]}

    summary = advance_project(
        work_packages_path=ROOT / "work_packages.json",
        open_source_stack_path=ROOT / "open_source_stack.json",
        dependency_decisions_path=ROOT / "dependency_decisions.json",
        pipeline_paths=pipeline_paths,
        execute=True,
        next_action_builder=lambda *_args: next_action("environment_check"),
        pipeline_runner=runner,
    )

    assert summary["valid"] is True
    assert calls == [{"paths": pipeline_paths, "step_ids": ["environment_check"], "execute": True}]
    assert summary["execution"]["results"][0]["id"] == "environment_check"


def test_advance_project_executes_live_readiness_queue_command(tmp_path: Path) -> None:
    pipeline_paths = paths(tmp_path)
    calls: list[dict] = []

    def command_runner(command: str, cwd: Path) -> dict:
        calls.append({"command": command, "cwd": cwd})
        return {"exit_code": 0, "stdout_tail": "ok", "stderr_tail": "", "duration_seconds": 0.1}

    summary = advance_project(
        work_packages_path=ROOT / "work_packages.json",
        open_source_stack_path=ROOT / "open_source_stack.json",
        dependency_decisions_path=ROOT / "dependency_decisions.json",
        pipeline_paths=pipeline_paths,
        execute=True,
        next_action_builder=lambda *_args: queue_next_action(),
        command_runner=command_runner,
    )

    assert summary["valid"] is True
    assert calls == [{"command": LIVE_READINESS_QUEUE_COMMAND, "cwd": ROOT}]
    assert summary["execution"]["format"] == "project_command_run_v1"
    assert summary["execution"]["status"] == "passed"


def test_advance_project_rejects_unsafe_recommendation(tmp_path: Path) -> None:
    summary = advance_project(
        work_packages_path=ROOT / "work_packages.json",
        open_source_stack_path=ROOT / "open_source_stack.json",
        dependency_decisions_path=ROOT / "dependency_decisions.json",
        pipeline_paths=paths(tmp_path),
        execute=True,
        next_action_builder=lambda *_args: next_action("unsafe_step", safe=False),
    )

    assert summary["valid"] is False
    assert summary["execution"]["reason"] == "recommended action is not safe to execute"


def test_advance_project_refreshes_artifacts_when_requested(tmp_path: Path) -> None:
    pipeline_paths = paths(tmp_path)
    calls: list[tuple] = []

    def refresher(*args, **_kwargs) -> dict:
        calls.append(args)
        return {"format": "agent_artifacts_refresh_v1", "valid": True}

    summary = advance_project(
        work_packages_path=ROOT / "work_packages.json",
        open_source_stack_path=ROOT / "open_source_stack.json",
        dependency_decisions_path=ROOT / "dependency_decisions.json",
        pipeline_paths=pipeline_paths,
        refresh=True,
        next_action_builder=lambda *_args: next_action(),
        artifact_refresher=refresher,
    )

    assert summary["valid"] is True
    assert summary["artifact_refresh"]["format"] == "agent_artifacts_refresh_v1"
    assert calls
