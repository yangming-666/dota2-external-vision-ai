from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.plan_offline_pipeline import PipelinePaths
from tools.prepare_ocr_annotation_inputs import prepare_ocr_annotation_inputs
from tools.validate_ocr_annotation_input_prep import validate_ocr_annotation_input_prep


def paths(tmp_path: Path) -> PipelinePaths:
    return PipelinePaths(
        config=tmp_path / "config.local.json",
        dataset_dir=tmp_path / "dataset",
        ocr_annotations=tmp_path / "ocr_annotations.json",
        ocr_labels=tmp_path / "ocr_labels.csv",
        ocr_image=tmp_path / "calibration_screenshot.png",
    )


def write_json(path: Path, data: dict) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path


def test_validate_repo_ocr_annotation_input_prep() -> None:
    summary = validate_ocr_annotation_input_prep(ROOT / "ocr_annotation_input_prep.json", PipelinePaths())

    assert summary["format"] == "ocr_annotation_input_prep_validation_v1"
    assert summary["valid"] is True
    assert summary["error_count"] == 0


def test_validate_ocr_annotation_input_prep_accepts_matching_generated_file(tmp_path: Path) -> None:
    pipeline_paths = paths(tmp_path)
    pipeline_paths.config.write_text("{}", encoding="utf-8")
    prep_path = write_json(tmp_path / "ocr_annotation_input_prep.json", prepare_ocr_annotation_inputs(pipeline_paths))

    summary = validate_ocr_annotation_input_prep(prep_path, pipeline_paths)

    assert summary["valid"] is True


def test_validate_ocr_annotation_input_prep_rejects_reordered_steps(tmp_path: Path) -> None:
    pipeline_paths = paths(tmp_path)
    pipeline_paths.config.write_text("{}", encoding="utf-8")
    prep = prepare_ocr_annotation_inputs(pipeline_paths)
    prep["ordered_steps"] = list(reversed(prep["ordered_steps"]))
    prep_path = write_json(tmp_path / "ocr_annotation_input_prep.json", prep)

    summary = validate_ocr_annotation_input_prep(prep_path, pipeline_paths)

    assert summary["valid"] is False
    assert any(issue["code"] == "ocr_annotation_input_prep_ordered_steps_mismatch" for issue in summary["issues"])
    assert any(issue["code"] == "ocr_annotation_input_prep_order_mismatch" for issue in summary["issues"])


def test_validate_ocr_annotation_input_prep_rejects_executed_artifact(tmp_path: Path) -> None:
    pipeline_paths = paths(tmp_path)
    pipeline_paths.config.write_text("{}", encoding="utf-8")
    prep = prepare_ocr_annotation_inputs(pipeline_paths)
    prep["execute"] = True
    prep_path = write_json(tmp_path / "ocr_annotation_input_prep.json", prep)

    summary = validate_ocr_annotation_input_prep(prep_path, pipeline_paths)

    assert summary["valid"] is False
    assert any(issue["code"] == "ocr_annotation_input_prep_execute_mismatch" for issue in summary["issues"])
    assert any(issue["code"] == "ocr_annotation_input_prep_must_be_plan_only" for issue in summary["issues"])

