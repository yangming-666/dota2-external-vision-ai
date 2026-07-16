from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tests.test_run_pipeline_step import pipeline_paths
from tools.run_ready_agent import run_agent_action, select_agent


def write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data), encoding="utf-8")


def runbook(path: Path) -> Path:
    write_json(
        path,
        {
            "format": "agent_runbook_v1",
            "valid": True,
            "ready_agents": ["A8"],
            "agents": [
                {
                    "id": "A8",
                    "name": "Pipeline/Infra",
                    "dispatch_status": "ready",
                    "recommended_action": {
                        "kind": "run_pipeline_step",
                        "status": "ready",
                        "id": "environment_check",
                        "command": "python tools/check_environment.py --config config.local.json --out environment_check.json",
                        "reason": "Dispatch has a ready pipeline step.",
                    },
                },
                {
                    "id": "A2",
                    "name": "Dataset/Annotation",
                    "dispatch_status": "waiting",
                    "recommended_action": {
                        "kind": "wait_for_or_prepare_input",
                        "status": "waiting",
                        "input_id": "observations",
                        "reason": "No ready pipeline step; follow the execution wave dependency.",
                    },
                },
            ],
        },
    )
    return path


def dependency_runbook(path: Path) -> Path:
    write_json(
        path,
        {
            "format": "agent_runbook_v1",
            "valid": True,
            "ready_agents": ["A10", "A8"],
            "agents": [
                {
                    "id": "A10",
                    "name": "HUD OCR",
                    "dispatch_status": "waiting",
                    "recommended_action": {
                        "kind": "prepare_dependencies",
                        "status": "ready",
                        "agent_id": "A10",
                        "subsystem_id": "hud_ocr",
                        "command": "python tools/prepare_agent_dependencies.py --agent A10",
                        "install_command": "pip install -e .[rapidocr]",
                        "reason": "Recommended open-source dependency modules are missing for this agent.",
                    },
                },
                {
                    "id": "A8",
                    "name": "Pipeline/Infra",
                    "dispatch_status": "ready",
                    "recommended_action": {
                        "kind": "run_pipeline_step",
                        "status": "ready",
                        "id": "environment_check",
                        "command": "python tools/check_environment.py --config config.local.json --out environment_check.json",
                    },
                },
            ],
        },
    )
    return path


def test_select_agent_defaults_to_first_ready_agent(tmp_path: Path) -> None:
    data = json.loads(runbook(tmp_path / "runbook.json").read_text(encoding="utf-8"))

    selected = select_agent(data, None)

    assert selected["id"] == "A8"


def test_select_agent_prefers_ready_pipeline_step_over_dependency_preparation(tmp_path: Path) -> None:
    data = json.loads(dependency_runbook(tmp_path / "runbook.json").read_text(encoding="utf-8"))

    selected = select_agent(data, None)

    assert selected["id"] == "A8"


def test_select_agent_rejects_waiting_agent_without_override(tmp_path: Path) -> None:
    data = json.loads(runbook(tmp_path / "runbook.json").read_text(encoding="utf-8"))

    with pytest.raises(ValueError, match="not ready"):
        select_agent(data, "A2")


def test_run_agent_action_plans_ready_pipeline_step(tmp_path: Path) -> None:
    paths = pipeline_paths(tmp_path)
    calls: list[dict] = []

    def runner(paths_arg, step_ids=None, execute=False, **_kwargs) -> dict:
        calls.append({"paths": paths_arg, "step_ids": step_ids, "execute": execute})
        return {"format": "pipeline_step_run_v1", "valid": True, "results": [{"id": step_ids[0]}]}

    summary = run_agent_action(
        runbook_path=runbook(tmp_path / "runbook.json"),
        work_packages_path=ROOT / "work_packages.json",
        pipeline_paths=paths,
        pipeline_runner=runner,
    )

    assert summary["format"] == "ready_agent_run_v1"
    assert summary["valid"] is True
    assert summary["agent"]["id"] == "A8"
    assert summary["action_safe_to_execute"] is True
    assert calls == [{"paths": paths, "step_ids": ["environment_check"], "execute": False}]


def test_run_agent_action_executes_ready_pipeline_step(tmp_path: Path) -> None:
    paths = pipeline_paths(tmp_path)
    calls: list[bool] = []

    def runner(_paths_arg, step_ids=None, execute=False, **_kwargs) -> dict:
        calls.append(execute)
        return {"format": "pipeline_step_run_v1", "valid": True, "results": [{"id": step_ids[0]}]}

    summary = run_agent_action(
        runbook_path=runbook(tmp_path / "runbook.json"),
        work_packages_path=ROOT / "work_packages.json",
        pipeline_paths=paths,
        execute=True,
        pipeline_runner=runner,
    )

    assert summary["status"] == "executed"
    assert calls == [True]


def test_run_agent_action_can_inspect_waiting_agent(tmp_path: Path) -> None:
    summary = run_agent_action(
        runbook_path=runbook(tmp_path / "runbook.json"),
        work_packages_path=ROOT / "work_packages.json",
        pipeline_paths=pipeline_paths(tmp_path),
        agent_id="A2",
        allow_waiting=True,
    )

    assert summary["valid"] is True
    assert summary["agent"]["id"] == "A2"
    assert summary["status"] == "waiting"
    assert summary["execution"] is None


def test_run_agent_action_plans_dependency_preparation_for_selected_agent(tmp_path: Path) -> None:
    calls: list[dict] = []

    def preparer(**kwargs) -> dict:
        calls.append(kwargs)
        return {"format": "agent_dependency_prepare_v1", "valid": True, "results": []}

    summary = run_agent_action(
        runbook_path=dependency_runbook(tmp_path / "runbook.json"),
        work_packages_path=ROOT / "work_packages.json",
        pipeline_paths=pipeline_paths(tmp_path),
        agent_id="A10",
        dependency_preparer=preparer,
        dependency_plan_path=tmp_path / "dependency_install_plan.json",
        dependency_matrix_path=tmp_path / "dependency_matrix.json",
    )

    assert summary["valid"] is True
    assert summary["agent"]["id"] == "A10"
    assert summary["action"]["kind"] == "prepare_dependencies"
    assert summary["status"] == "planned"
    assert calls[0]["agent_ids"] == ["A10"]
    assert calls[0]["execute"] is False


def test_run_agent_action_refreshes_artifacts_when_requested(tmp_path: Path) -> None:
    refresh_calls: list[dict] = []

    def runner(_paths_arg, step_ids=None, execute=False, **_kwargs) -> dict:
        return {"format": "pipeline_step_run_v1", "valid": True, "results": [{"id": step_ids[0]}]}

    def refresher(**kwargs) -> dict:
        refresh_calls.append(kwargs)
        return {"format": "agent_artifacts_refresh_v1", "valid": True}

    summary = run_agent_action(
        runbook_path=runbook(tmp_path / "runbook.json"),
        work_packages_path=ROOT / "work_packages.json",
        open_source_stack_path=ROOT / "open_source_stack.json",
        dependency_decisions_path=ROOT / "dependency_decisions.json",
        pipeline_paths=pipeline_paths(tmp_path),
        refresh=True,
        pipeline_runner=runner,
        artifact_refresher=refresher,
    )

    assert summary["valid"] is True
    assert summary["refresh"] is True
    assert summary["artifact_refresh"]["format"] == "agent_artifacts_refresh_v1"
    assert refresh_calls[0]["work_packages_path"] == ROOT / "work_packages.json"
