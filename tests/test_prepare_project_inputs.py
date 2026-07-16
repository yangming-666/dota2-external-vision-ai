from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.plan_offline_pipeline import PipelinePaths  # noqa: E402
from tools.prepare_project_inputs import prepare_project_inputs  # noqa: E402


def paths(tmp_path: Path) -> PipelinePaths:
    return PipelinePaths(
        config=tmp_path / "config.local.json",
        recording_readiness=tmp_path / "recording_readiness.json",
        observations_dir=tmp_path / "observations",
        dataset_dir=tmp_path / "dataset",
    )


def plan_with(inputs: list[dict]) -> dict:
    return {
        "format": "project_input_plan_v1",
        "valid": True,
        "input_count": len(inputs),
        "inputs": inputs,
    }


def input_entry(input_id: str, *, live: bool = False, manual: bool = False, command: str | None = None) -> dict:
    return {
        "id": input_id,
        "owner": "A8" if live else "A2",
        "live_required": live,
        "manual_required": manual,
        "commands": [{"step_id": input_id, "command": command or f"python tools/{input_id}.py"}],
    }


def test_prepare_project_inputs_does_not_cross_unresolved_dependencies(tmp_path: Path) -> None:
    def planner(_paths):
        observations = input_entry("observations", live=True)
        cvat_frames = input_entry("cvat_frames")
        cvat_frames["depends_on"] = ["observations"]
        return plan_with([observations, cvat_frames])

    summary = prepare_project_inputs(paths(tmp_path), planner=planner)

    assert summary["executions"] == []
    assert summary["skipped_input"]["id"] == "observations"
    assert summary["skipped_input"]["reason"].startswith("input requires live")


def test_prepare_project_inputs_skips_live_input_by_default(tmp_path: Path) -> None:
    def planner(_paths):
        return plan_with([input_entry("recording_readiness", live=True)])

    summary = prepare_project_inputs(paths(tmp_path), planner=planner)

    assert summary["format"] == "project_input_prepare_v1"
    assert summary["executions"] == []
    assert summary["skipped_input"]["id"] == "recording_readiness"
    assert "--include-live" in summary["skipped_input"]["reason"]


def test_prepare_project_inputs_plans_first_non_live_input(tmp_path: Path) -> None:
    def planner(_paths):
        return plan_with(
            [
                input_entry("recording_readiness", live=True),
                input_entry(
                    "cvat_frames",
                    command="python tools/export_cvat_frames.py --input observations --out dataset/cvat_frames",
                ),
            ]
        )

    summary = prepare_project_inputs(paths(tmp_path), planner=planner)

    assert summary["valid"] is True
    assert summary["executions"][0]["input_id"] == "cvat_frames"
    assert summary["executions"][0]["status"] == "planned"


def test_prepare_project_inputs_executes_all_ready_non_manual_inputs(tmp_path: Path) -> None:
    calls: list[str] = []
    plan_index = 0

    def planner(_paths):
        nonlocal plan_index
        plan_index += 1
        if plan_index <= 2:
            return plan_with([input_entry("cvat_frames")])
        if plan_index <= 3:
            return plan_with([input_entry("ocr_annotations")])
        return plan_with([input_entry("ocr_labels", manual=True)])

    def executor(entry, _command_entry):
        calls.append(entry["id"])
        return {"input_id": entry["id"], "status": "passed", "safe_to_execute": True}

    summary = prepare_project_inputs(
        paths(tmp_path),
        execute=True,
        all_ready=True,
        planner=planner,
        executor=executor,
    )

    assert calls == ["cvat_frames", "ocr_annotations"]
    assert summary["valid"] is True
    assert summary["skipped_input"]["id"] == "ocr_labels"
    assert "--include-manual" in summary["skipped_input"]["reason"]


def test_prepare_project_inputs_can_include_manual_helper(tmp_path: Path) -> None:
    calls: list[str] = []

    def planner(_paths):
        return plan_with([input_entry("ocr_labels", manual=True)])

    def executor(entry, _command_entry):
        calls.append(entry["id"])
        return {"input_id": entry["id"], "status": "passed", "safe_to_execute": True}

    summary = prepare_project_inputs(
        paths(tmp_path),
        execute=True,
        include_manual=True,
        planner=planner,
        executor=executor,
    )

    assert calls == ["ocr_labels"]
    assert summary["executions"][0]["status"] == "passed"
