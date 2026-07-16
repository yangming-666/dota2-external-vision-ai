from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.plan_offline_pipeline import PipelinePaths  # noqa: E402
from tools.prepare_ocr_annotation_inputs import ORDERED_STEPS, prepare_ocr_annotation_inputs  # noqa: E402


def paths(tmp_path: Path) -> PipelinePaths:
    return PipelinePaths(
        config=tmp_path / "config.local.json",
        dataset_dir=tmp_path / "dataset",
        ocr_annotations=tmp_path / "ocr_annotations.json",
        ocr_labels=tmp_path / "ocr_labels.csv",
        ocr_image=tmp_path / "calibration_screenshot.png",
    )


def plan_with(statuses: dict[str, str]) -> dict:
    return {
        "format": "offline_pipeline_plan_v1",
        "steps": [
            {
                "id": step_id,
                "owner": "A10",
                "status": statuses.get(step_id, "blocked"),
                "missing_inputs": [] if statuses.get(step_id) != "blocked" else ["input"],
                "command": f"python tools/{step_id}.py",
            }
            for step_id in ORDERED_STEPS
        ],
    }


def test_prepare_ocr_annotation_inputs_reports_plan_without_execution(tmp_path: Path) -> None:
    calls: list[str] = []

    def planner(_paths):
        return plan_with({"seed_ocr_annotations": "ready"})

    def runner(*_args, **_kwargs):
        calls.append("run")
        return {"format": "pipeline_step_run_v1", "valid": True, "results": []}

    summary = prepare_ocr_annotation_inputs(paths(tmp_path), planner=planner, runner=runner)

    assert summary["format"] == "ocr_annotation_input_prep_v1"
    assert summary["execute"] is False
    assert summary["next_ready_step"] == "seed_ocr_annotations"
    assert calls == []


def test_prepare_ocr_annotation_inputs_executes_one_ready_step(tmp_path: Path) -> None:
    calls: list[str] = []

    def planner(_paths):
        return plan_with({"seed_ocr_annotations": "ready", "export_ocr_label_sheet": "blocked"})

    def runner(_paths, step_ids=None, execute=False):
        calls.extend(step_ids or [])
        return {"format": "pipeline_step_run_v1", "valid": True, "results": [{"id": step_ids[0], "status": "passed"}]}

    summary = prepare_ocr_annotation_inputs(paths(tmp_path), execute=True, planner=planner, runner=runner)

    assert calls == ["seed_ocr_annotations"]
    assert summary["valid"] is True
    assert len(summary["executions"]) == 1


def test_prepare_ocr_annotation_inputs_all_ready_stops_before_manual_labels_by_default(tmp_path: Path) -> None:
    call_count = 0
    calls: list[str] = []

    def planner(_paths):
        nonlocal call_count
        call_count += 1
        if call_count <= 3:
            return plan_with({"seed_ocr_annotations": "done", "export_ocr_label_sheet": "done", "apply_ocr_labels": "ready"})
        return plan_with({"seed_ocr_annotations": "done", "export_ocr_label_sheet": "done", "apply_ocr_labels": "done"})

    def runner(_paths, step_ids=None, execute=False):
        calls.extend(step_ids or [])
        return {"format": "pipeline_step_run_v1", "valid": True, "results": [{"id": step_ids[0], "status": "passed"}]}

    summary = prepare_ocr_annotation_inputs(paths(tmp_path), execute=True, all_ready=True, planner=planner, runner=runner)

    assert calls == []
    assert summary["valid"] is True
    assert summary["next_ready_step"] is None
    assert summary["skipped_manual_step"]["id"] == "apply_ocr_labels"


def test_prepare_ocr_annotation_inputs_can_include_manual_labels(tmp_path: Path) -> None:
    call_count = 0
    calls: list[str] = []

    def planner(_paths):
        nonlocal call_count
        call_count += 1
        if call_count <= 2:
            return plan_with({"seed_ocr_annotations": "done", "export_ocr_label_sheet": "done", "apply_ocr_labels": "ready"})
        return plan_with({"seed_ocr_annotations": "done", "export_ocr_label_sheet": "done", "apply_ocr_labels": "done"})

    def runner(_paths, step_ids=None, execute=False):
        calls.extend(step_ids or [])
        return {"format": "pipeline_step_run_v1", "valid": True, "results": [{"id": step_ids[0], "status": "passed"}]}

    summary = prepare_ocr_annotation_inputs(
        paths(tmp_path),
        execute=True,
        all_ready=True,
        include_manual_labels=True,
        planner=planner,
        runner=runner,
    )

    assert calls == ["apply_ocr_labels"]
    assert summary["valid"] is True


def test_prepare_ocr_annotation_inputs_stops_on_failed_result(tmp_path: Path) -> None:
    calls: list[str] = []

    def planner(_paths):
        return plan_with({"seed_ocr_annotations": "ready"})

    def runner(_paths, step_ids=None, execute=False):
        calls.extend(step_ids or [])
        return {"format": "pipeline_step_run_v1", "valid": False, "results": [{"id": step_ids[0], "status": "failed"}]}

    summary = prepare_ocr_annotation_inputs(paths(tmp_path), execute=True, all_ready=True, planner=planner, runner=runner)

    assert calls == ["seed_ocr_annotations"]
    assert summary["valid"] is False
