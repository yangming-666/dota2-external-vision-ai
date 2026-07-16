from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.plan_offline_pipeline import PipelinePaths
from tools.prepare_detection_annotation_inputs import prepare_detection_annotation_inputs
from tools.validate_detection_annotation_input_prep import validate_detection_annotation_input_prep


def paths(tmp_path: Path) -> PipelinePaths:
    return PipelinePaths(
        config=tmp_path / "config.local.json",
        recording_readiness=tmp_path / "recording_readiness.json",
        suggested_config=tmp_path / "config.suggested.json",
        config_suggestion=tmp_path / "config_suggestion.json",
        config_backup=tmp_path / "config.local.json.bak",
        config_apply_summary=tmp_path / "config_apply_summary.json",
        readiness_auto_configure=tmp_path / "readiness_auto_configure.json",
        observations_dir=tmp_path / "observations",
        dataset_dir=tmp_path / "dataset",
        cvat_xml=tmp_path / "dataset" / "cvat_annotations.xml",
    )


def write_json(path: Path, data: dict) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path


def test_validate_repo_detection_annotation_input_prep() -> None:
    summary = validate_detection_annotation_input_prep(ROOT / "detection_annotation_input_prep.json", PipelinePaths())

    assert summary["format"] == "detection_annotation_input_prep_validation_v1"
    assert summary["valid"] is True
    assert summary["error_count"] == 0


def test_validate_detection_annotation_input_prep_accepts_matching_generated_file(tmp_path: Path) -> None:
    pipeline_paths = paths(tmp_path)
    pipeline_paths.config.write_text("{}", encoding="utf-8")
    prep_path = write_json(tmp_path / "detection_annotation_input_prep.json", prepare_detection_annotation_inputs(pipeline_paths))

    summary = validate_detection_annotation_input_prep(prep_path, pipeline_paths)

    assert summary["valid"] is True


def test_validate_detection_annotation_input_prep_rejects_reordered_steps(tmp_path: Path) -> None:
    pipeline_paths = paths(tmp_path)
    pipeline_paths.config.write_text("{}", encoding="utf-8")
    prep = prepare_detection_annotation_inputs(pipeline_paths)
    prep["ordered_steps"] = list(reversed(prep["ordered_steps"]))
    prep_path = write_json(tmp_path / "detection_annotation_input_prep.json", prep)

    summary = validate_detection_annotation_input_prep(prep_path, pipeline_paths)

    assert summary["valid"] is False
    assert any(issue["code"] == "detection_annotation_input_prep_ordered_steps_mismatch" for issue in summary["issues"])
    assert any(issue["code"] == "detection_annotation_input_prep_order_mismatch" for issue in summary["issues"])


def test_validate_detection_annotation_input_prep_rejects_executed_artifact(tmp_path: Path) -> None:
    pipeline_paths = paths(tmp_path)
    pipeline_paths.config.write_text("{}", encoding="utf-8")
    prep = prepare_detection_annotation_inputs(pipeline_paths)
    prep["execute"] = True
    prep_path = write_json(tmp_path / "detection_annotation_input_prep.json", prep)

    summary = validate_detection_annotation_input_prep(prep_path, pipeline_paths)

    assert summary["valid"] is False
    assert any(issue["code"] == "detection_annotation_input_prep_execute_mismatch" for issue in summary["issues"])
    assert any(issue["code"] == "detection_annotation_input_prep_must_be_plan_only" for issue in summary["issues"])
