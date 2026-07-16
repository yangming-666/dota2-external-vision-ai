from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.plan_offline_pipeline import PipelinePaths
from tools.prepare_project_inputs import prepare_project_inputs
from tools.validate_project_input_prepare import validate_project_input_prepare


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


def write_json(path: Path, data: dict) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path


def test_validate_repo_project_input_prepare() -> None:
    summary = validate_project_input_prepare(ROOT / "project_input_prepare.json", PipelinePaths())

    assert summary["format"] == "project_input_prepare_validation_v1"
    assert summary["valid"] is True
    assert summary["error_count"] == 0


def test_validate_project_input_prepare_accepts_matching_generated_file(tmp_path: Path) -> None:
    pipeline_paths = paths(tmp_path)
    pipeline_paths.config.write_text("{}", encoding="utf-8")
    prepare_path = write_json(tmp_path / "project_input_prepare.json", prepare_project_inputs(pipeline_paths))

    summary = validate_project_input_prepare(prepare_path, pipeline_paths)

    assert summary["valid"] is True


def test_validate_project_input_prepare_rejects_stale_skip_reason(tmp_path: Path) -> None:
    pipeline_paths = paths(tmp_path)
    pipeline_paths.config.write_text("{}", encoding="utf-8")
    prepare = prepare_project_inputs(pipeline_paths)
    prepare["skipped_input"]["reason"] = "stale"
    prepare_path = write_json(tmp_path / "project_input_prepare.json", prepare)

    summary = validate_project_input_prepare(prepare_path, pipeline_paths)

    assert summary["valid"] is False
    assert any(issue["code"] == "project_input_prepare_skipped_input_mismatch" for issue in summary["issues"])


def test_validate_project_input_prepare_rejects_executed_artifact(tmp_path: Path) -> None:
    pipeline_paths = paths(tmp_path)
    pipeline_paths.config.write_text("{}", encoding="utf-8")
    prepare = prepare_project_inputs(pipeline_paths)
    prepare["execute"] = True
    prepare_path = write_json(tmp_path / "project_input_prepare.json", prepare)

    summary = validate_project_input_prepare(prepare_path, pipeline_paths)

    assert summary["valid"] is False
    assert any(issue["code"] == "project_input_prepare_execute_mismatch" for issue in summary["issues"])
    assert any(issue["code"] == "project_input_prepare_must_be_plan_only" for issue in summary["issues"])
