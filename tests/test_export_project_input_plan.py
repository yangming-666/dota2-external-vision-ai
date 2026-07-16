from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tests.test_plan_offline_pipeline import touch, write_recording_readiness  # noqa: E402
from tools.export_project_input_plan import export_project_input_plan, render_markdown  # noqa: E402
from tools.plan_offline_pipeline import PipelinePaths  # noqa: E402


def paths(tmp_path: Path) -> PipelinePaths:
    return PipelinePaths(
        config=tmp_path / "config.local.json",
        recording_readiness=tmp_path / "recording_readiness.json",
        observations_dir=tmp_path / "observations",
        dataset_dir=tmp_path / "dataset",
        ocr_annotations=tmp_path / "ocr_annotations.json",
        ocr_labels=tmp_path / "ocr_labels.csv",
        ocr_image=tmp_path / "calibration_screenshot.png",
    )


def test_project_input_plan_prioritizes_readiness_when_no_live_inputs_exist(tmp_path: Path) -> None:
    pipeline_paths = paths(tmp_path)
    touch(pipeline_paths.config)

    summary = export_project_input_plan(pipeline_paths)
    by_id = {item["id"]: item for item in summary["inputs"]}

    assert summary["format"] == "project_input_plan_v1"
    assert summary["valid"] is True
    assert summary["next_action"]["id"] == "recording_readiness"
    assert by_id["recording_readiness"]["live_required"] is True
    assert by_id["recording_readiness"]["owner"] == "A8"
    assert by_id["recording_readiness"]["commands"][0]["step_id"] == "refresh_live_status"
    assert "refresh_live_status.py" in by_id["recording_readiness"]["commands"][0]["command"]
    assert by_id["recording_readiness"]["commands"][1]["step_id"] == "ensure_dota2_window"
    assert "ensure_dota2_window.py" in by_id["recording_readiness"]["commands"][1]["command"]
    assert "--execute" in by_id["recording_readiness"]["commands"][1]["command"]
    assert by_id["recording_readiness"]["commands"][2]["step_id"] == "wait_for_recording_readiness"
    assert "run_live_readiness.py" in by_id["recording_readiness"]["commands"][2]["command"]
    assert "--launch-window" in by_id["recording_readiness"]["commands"][2]["command"]
    assert "--auto-configure-out readiness_auto_configure.json" in by_id["recording_readiness"]["commands"][2]["command"]
    assert "--max-reconfigurations 1" in by_id["recording_readiness"]["commands"][2]["command"]
    assert "--execute-recording" in by_id["recording_readiness"]["commands"][2]["command"]
    assert by_id["recording_readiness"]["commands"][3]["step_id"] == "live_window_diagnostics"
    assert "export_live_window_diagnostics.py" in by_id["recording_readiness"]["commands"][3]["command"]
    assert by_id["recording_readiness"]["commands"][4]["step_id"] == "bounded_live_readiness_probe"
    assert "--live-timeout 30" in by_id["recording_readiness"]["commands"][4]["command"]
    assert by_id["observations"]["depends_on"] == ["recording_readiness"]


def test_project_input_plan_moves_to_observations_after_readiness_is_ready(tmp_path: Path) -> None:
    pipeline_paths = paths(tmp_path)
    touch(pipeline_paths.config)
    write_recording_readiness(pipeline_paths.recording_readiness, ready=True)

    summary = export_project_input_plan(pipeline_paths)

    assert summary["next_action"]["id"] == "observations"
    assert summary["next_action"]["owner"] == "A2"
    assert summary["next_action"]["live_required"] is True


def test_project_input_plan_includes_detection_and_ocr_manual_inputs(tmp_path: Path) -> None:
    pipeline_paths = paths(tmp_path)
    touch(pipeline_paths.config)

    summary = export_project_input_plan(pipeline_paths)
    by_id = {item["id"]: item for item in summary["inputs"]}

    assert by_id["detection_manifest"]["manual_required"] is True
    assert by_id["detection_manifest"]["depends_on"] == ["cvat_frames"]
    assert by_id["ocr_labels"]["manual_required"] is True
    assert by_id["ocr_labels"]["owner"] == "A10"
    assert len(by_id["detection_manifest"]["missing_inputs"]) == len(set(by_id["detection_manifest"]["missing_inputs"]))


def test_project_input_plan_markdown_contains_command_table(tmp_path: Path) -> None:
    pipeline_paths = paths(tmp_path)
    touch(pipeline_paths.config)
    summary = export_project_input_plan(pipeline_paths)

    markdown = render_markdown(summary)

    assert "# Project Input Plan" in markdown
    assert "| Priority | Owner | Input | Live | Manual | Depends On | First Command |" in markdown
    assert "refresh_live_status.py" in markdown
