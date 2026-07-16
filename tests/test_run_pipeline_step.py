from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.plan_offline_pipeline import PipelinePaths
from tools.run_pipeline_step import classify_executed_step, run_pipeline_steps, select_ready_steps


def touch(path: Path, text: str = "{}") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def pipeline_paths(tmp_path: Path) -> PipelinePaths:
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


def test_select_ready_steps_defaults_to_first_ready_step() -> None:
    plan = {
        "steps": [
            {"id": "first", "owner": "A1", "status": "ready"},
            {"id": "second", "owner": "A2", "status": "ready"},
        ]
    }

    selected = select_ready_steps(plan)

    assert [step["id"] for step in selected] == ["first"]


def test_select_ready_steps_filters_by_agent_and_step() -> None:
    plan = {
        "steps": [
            {"id": "environment_check", "owner": "A8", "status": "ready"},
            {"id": "record_observations", "owner": "A2", "status": "ready"},
            {"id": "blocked", "owner": "A2", "status": "blocked"},
        ]
    }

    assert [step["id"] for step in select_ready_steps(plan, agent_ids=["A2"], all_ready=True)] == [
        "record_observations"
    ]
    assert [step["id"] for step in select_ready_steps(plan, step_ids=["environment_check"])] == ["environment_check"]


def test_select_ready_steps_rejects_unknown_ids() -> None:
    plan = {"steps": [{"id": "environment_check", "owner": "A8", "status": "ready"}]}

    with pytest.raises(ValueError, match="unknown step"):
        select_ready_steps(plan, step_ids=["missing"])
    with pytest.raises(ValueError, match="unknown agent"):
        select_ready_steps(plan, agent_ids=["A99"])


def test_run_pipeline_steps_plans_ready_step_without_execution(tmp_path: Path) -> None:
    paths = pipeline_paths(tmp_path)
    touch(paths.config)

    summary = run_pipeline_steps(paths, step_ids=["environment_check"])

    assert summary["format"] == "pipeline_step_run_v1"
    assert summary["execute"] is False
    assert summary["selected_step_count"] == 1
    assert summary["results"][0]["id"] == "environment_check"
    assert summary["results"][0]["status"] == "planned"
    assert summary["results"][0]["safe_to_execute"] is True


def test_run_pipeline_steps_executes_safe_ready_step(tmp_path: Path) -> None:
    config = tmp_path / "config.local.json"
    touch(
        config,
        json.dumps(
            {
                "capture": {"source": "dota_window", "window_title": "Dota 2"},
                "perception": {"rois": {}},
                "strategy": {},
                "input": {"backend": "dry_run"},
                "safety": {},
            }
        ),
    )
    paths = pipeline_paths(tmp_path)

    summary = run_pipeline_steps(paths, step_ids=["environment_check"], execute=True)

    assert summary["valid"] is True
    assert summary["results"][0]["status"] == "passed"
    assert (tmp_path / "environment_check.json").is_file()


def test_run_pipeline_steps_does_not_select_blocked_step(tmp_path: Path) -> None:
    paths = pipeline_paths(tmp_path)
    touch(paths.config)

    summary = run_pipeline_steps(paths, step_ids=["build_ocr_samples"])

    assert summary["selected_step_count"] == 0
    assert summary["results"] == []


def test_classify_readiness_exit_code_two_as_waiting(tmp_path: Path) -> None:
    report = tmp_path / "recording_readiness.json"
    touch(
        report,
        json.dumps(
            {
                "format": "recording_readiness_v1",
                "ready": False,
                "status": "waiting_for_dota_window",
                "reason": "Dota 2 window was not found.",
                "phase_hint": {"phase": "window_missing"},
            }
        ),
    )

    status, details = classify_executed_step(
        {"id": "check_recording_readiness", "outputs": [report.as_posix()]},
        {"exit_code": 2},
    )

    assert status == "waiting"
    assert details["readiness_status"] == "waiting_for_dota_window"
    assert details["readiness_ready"] is False
    assert details["readiness_phase"] == "window_missing"


def test_classify_auto_configure_exit_code_two_as_waiting(tmp_path: Path) -> None:
    summary = tmp_path / "readiness_auto_configure.json"
    touch(
        summary,
        json.dumps(
            {
                "format": "recording_readiness_auto_configure_v1",
                "ready": False,
                "status": "timeout",
                "final_readiness_status": "waiting_for_dota_window",
                "final_reason": "waiting",
                "final_phase": "window_missing",
                "reconfiguration_count": 0,
            }
        ),
    )

    status, details = classify_executed_step(
        {"id": "auto_configure_readiness", "outputs": [summary.as_posix()]},
        {"exit_code": 2},
    )

    assert status == "waiting"
    assert details["auto_configure_status"] == "timeout"
    assert details["readiness_phase"] == "window_missing"


def test_classify_other_nonzero_exit_code_as_failed() -> None:
    status, details = classify_executed_step({"id": "environment_check"}, {"exit_code": 2})

    assert status == "failed"
    assert details == {}
