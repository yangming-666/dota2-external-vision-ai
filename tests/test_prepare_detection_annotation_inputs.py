from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.plan_offline_pipeline import PipelinePaths  # noqa: E402
from tools.prepare_detection_annotation_inputs import (  # noqa: E402
    ORDERED_STEPS,
    prepare_detection_annotation_inputs,
)


def paths(tmp_path: Path) -> PipelinePaths:
    return PipelinePaths(
        config=tmp_path / "config.local.json",
        recording_readiness=tmp_path / "recording_readiness.json",
        readiness_auto_configure=tmp_path / "readiness_auto_configure.json",
        observations_dir=tmp_path / "observations",
        dataset_dir=tmp_path / "dataset",
    )


def plan_with(statuses: dict[str, str]) -> dict:
    return {
        "format": "offline_pipeline_plan_v1",
        "steps": [
            {
                "id": step_id,
                "owner": "A8" if step_id == "auto_configure_readiness" else "A2",
                "status": statuses.get(step_id, "blocked"),
                "missing_inputs": [] if statuses.get(step_id) != "blocked" else ["input"],
                "command": f"python tools/{step_id}.py",
            }
            for step_id in ORDERED_STEPS
        ],
    }


def test_prepare_detection_annotation_inputs_reports_plan_without_execution(tmp_path: Path) -> None:
    calls: list[str] = []

    def planner(_paths):
        return plan_with({"auto_configure_readiness": "ready"})

    def runner(*_args, **_kwargs):
        calls.append("run")
        return {"format": "pipeline_step_run_v1", "valid": True, "results": []}

    summary = prepare_detection_annotation_inputs(paths(tmp_path), planner=planner, runner=runner)

    assert summary["format"] == "detection_annotation_input_prep_v1"
    assert summary["execute"] is False
    assert summary["next_ready_step"] is None
    assert summary["skipped_wait_step"]["id"] == "auto_configure_readiness"
    assert calls == []


def test_prepare_detection_annotation_inputs_executes_one_ready_step(tmp_path: Path) -> None:
    calls: list[str] = []

    def planner(_paths):
        return plan_with({"auto_configure_readiness": "ready", "record_observations": "blocked"})

    def runner(_paths, step_ids=None, execute=False):
        calls.extend(step_ids or [])
        return {"format": "pipeline_step_run_v1", "valid": True, "results": [{"id": step_ids[0], "status": "passed"}]}

    summary = prepare_detection_annotation_inputs(
        paths(tmp_path),
        execute=True,
        include_readiness_wait=True,
        planner=planner,
        runner=runner,
    )

    assert calls == ["auto_configure_readiness"]
    assert summary["valid"] is True
    assert len(summary["executions"]) == 1


def test_prepare_detection_annotation_inputs_all_ready_stops_before_readiness_wait_by_default(tmp_path: Path) -> None:
    calls: list[str] = []

    def planner(_paths):
        return plan_with({"auto_configure_readiness": "ready"})

    def runner(_paths, step_ids=None, execute=False):
        calls.extend(step_ids or [])
        return {"format": "pipeline_step_run_v1", "valid": True, "results": [{"id": step_ids[0], "status": "passed"}]}

    summary = prepare_detection_annotation_inputs(
        paths(tmp_path),
        execute=True,
        all_ready=True,
        planner=planner,
        runner=runner,
    )

    assert calls == []
    assert summary["valid"] is True
    assert summary["next_ready_step"] is None
    assert summary["skipped_wait_step"]["id"] == "auto_configure_readiness"


def test_prepare_detection_annotation_inputs_all_ready_stops_before_live_recording_by_default(tmp_path: Path) -> None:
    call_count = 0
    calls: list[str] = []

    def planner(_paths):
        nonlocal call_count
        call_count += 1
        if call_count <= 2:
            return plan_with({"auto_configure_readiness": "ready"})
        if call_count <= 4:
            return plan_with({"auto_configure_readiness": "done", "record_observations": "ready"})
        return plan_with({"auto_configure_readiness": "done", "record_observations": "done"})

    def runner(_paths, step_ids=None, execute=False):
        calls.extend(step_ids or [])
        return {"format": "pipeline_step_run_v1", "valid": True, "results": [{"id": step_ids[0], "status": "passed"}]}

    summary = prepare_detection_annotation_inputs(
        paths(tmp_path),
        execute=True,
        all_ready=True,
        include_readiness_wait=True,
        planner=planner,
        runner=runner,
    )

    assert calls == ["auto_configure_readiness"]
    assert summary["valid"] is True
    assert summary["next_ready_step"] is None
    assert summary["skipped_wait_step"]["id"] == "record_observations"


def test_prepare_detection_annotation_inputs_can_include_live_recording(tmp_path: Path) -> None:
    call_count = 0
    calls: list[str] = []

    def planner(_paths):
        nonlocal call_count
        call_count += 1
        if call_count <= 2:
            return plan_with({"auto_configure_readiness": "ready"})
        if call_count <= 4:
            return plan_with({"auto_configure_readiness": "done", "record_observations": "ready"})
        return plan_with({"auto_configure_readiness": "done", "record_observations": "done"})

    def runner(_paths, step_ids=None, execute=False):
        calls.extend(step_ids or [])
        return {"format": "pipeline_step_run_v1", "valid": True, "results": [{"id": step_ids[0], "status": "passed"}]}

    summary = prepare_detection_annotation_inputs(
        paths(tmp_path),
        execute=True,
        all_ready=True,
        include_readiness_wait=True,
        include_live_recording=True,
        planner=planner,
        runner=runner,
    )

    assert calls[:2] == ["auto_configure_readiness", "record_observations"]
    assert summary["valid"] is True
    assert summary["skipped_wait_step"] is None


def test_prepare_detection_annotation_inputs_stops_on_waiting_result(tmp_path: Path) -> None:
    calls: list[str] = []

    def planner(_paths):
        return plan_with({"auto_configure_readiness": "ready"})

    def runner(_paths, step_ids=None, execute=False):
        calls.extend(step_ids or [])
        return {"format": "pipeline_step_run_v1", "valid": True, "results": [{"id": step_ids[0], "status": "waiting"}]}

    summary = prepare_detection_annotation_inputs(
        paths(tmp_path),
        execute=True,
        all_ready=True,
        include_readiness_wait=True,
        planner=planner,
        runner=runner,
    )

    assert calls == ["auto_configure_readiness"]
    assert summary["executions"][0]["results"][0]["status"] == "waiting"
