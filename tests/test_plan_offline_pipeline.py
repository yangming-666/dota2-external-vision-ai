from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.plan_offline_pipeline import PipelinePaths, plan_offline_pipeline


def touch(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("{}", encoding="utf-8")


def write_ocr_annotations(path: Path, expected_text: str, needs_manual_label: bool = False) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(
            {
                "samples": [
                    {
                        "image": "calibration_screenshot.png",
                        "field": "hero_level",
                        "roi": [10, 20, 30, 40],
                        "expected_text": expected_text,
                        "visible": True,
                        "needs_manual_label": needs_manual_label,
                    }
                ]
            }
        ),
        encoding="utf-8",
    )


def statuses(plan: dict) -> dict[str, str]:
    return {step["id"]: step["status"] for step in plan["steps"]}


def pipeline_paths(tmp_path: Path, config: Path | None = None, **overrides: Path) -> PipelinePaths:
    values = {
        "config": config or tmp_path / "config.local.json",
        "environment_check": tmp_path / "environment_check.json",
        "code_quality": tmp_path / "code_quality.json",
        "recording_readiness": tmp_path / "recording_readiness.json",
        "suggested_config": tmp_path / "config.suggested.json",
        "config_suggestion": tmp_path / "config_suggestion.json",
        "config_backup": tmp_path / "config.local.json.bak",
        "config_apply_summary": tmp_path / "config_apply_summary.json",
        "readiness_auto_configure": tmp_path / "readiness_auto_configure.json",
        "observations_dir": tmp_path / "observations",
        "dataset_dir": tmp_path / "dataset",
        "ocr_annotations": tmp_path / "ocr_annotations.json",
        "ocr_labels": tmp_path / "ocr_labels.csv",
        "ocr_image": tmp_path / "calibration_screenshot.png",
    }
    values.update(overrides)
    return PipelinePaths(**values)


def write_recording_readiness(path: Path, ready: bool, phase: str | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(
            {
                "format": "recording_readiness_v1",
                "ready": ready,
                "status": "ready" if ready else "waiting_for_dota_window",
                "phase_hint": {"phase": phase or ("in_game_hud" if ready else "window_missing")},
            }
        ),
        encoding="utf-8",
    )


def test_plan_starts_with_environment_and_readiness_when_config_exists(tmp_path: Path) -> None:
    config = tmp_path / "config.local.json"
    touch(config)
    paths = pipeline_paths(tmp_path, config=config)

    plan = plan_offline_pipeline(paths)
    state = statuses(plan)

    assert plan["format"] == "offline_pipeline_plan_v1"
    assert state["environment_check"] == "ready"
    assert state["code_quality_check"] == "ready"
    assert state["check_recording_readiness"] == "ready"
    assert state["record_observations"] == "blocked"
    assert state["auto_configure_readiness"] == "ready"
    assert state["suggest_config_from_readiness"] == "blocked"
    assert state["apply_config_suggestion"] == "blocked"
    assert state["evaluate_observations"] == "blocked"
    assert "environment_check" in plan["next_ready"]
    assert "code_quality_check" in plan["next_ready"]
    assert "check_recording_readiness" in plan["next_ready"]
    assert "auto_configure_readiness" in plan["next_ready"]
    assert "record_observations" not in plan["next_ready"]


def test_plan_marks_code_quality_done_when_report_exists(tmp_path: Path) -> None:
    config = tmp_path / "config.local.json"
    touch(config)
    paths = pipeline_paths(tmp_path, config=config)
    touch(paths.code_quality)

    plan = plan_offline_pipeline(paths)

    assert statuses(plan)["code_quality_check"] == "done"


def test_plan_unblocks_recording_when_readiness_is_ready(tmp_path: Path) -> None:
    config = tmp_path / "config.local.json"
    touch(config)
    paths = pipeline_paths(tmp_path, config=config)
    write_recording_readiness(paths.recording_readiness, ready=True)

    plan = plan_offline_pipeline(paths)
    state = statuses(plan)

    assert state["check_recording_readiness"] == "done"
    assert state["record_observations"] == "ready"
    assert "record_observations" in plan["next_ready"]


def test_plan_blocks_recording_when_readiness_is_waiting(tmp_path: Path) -> None:
    config = tmp_path / "config.local.json"
    touch(config)
    paths = pipeline_paths(tmp_path, config=config)
    write_recording_readiness(paths.recording_readiness, ready=False)

    plan = plan_offline_pipeline(paths)
    record_step = next(step for step in plan["steps"] if step["id"] == "record_observations")

    assert statuses(plan)["check_recording_readiness"] == "ready"
    assert record_step["status"] == "blocked"
    assert f"{paths.recording_readiness.as_posix()}:ready" in record_step["missing_inputs"]


def test_plan_suggests_config_when_readiness_has_auto_detected_bar_phase(tmp_path: Path) -> None:
    config = tmp_path / "config.local.json"
    touch(config)
    paths = pipeline_paths(tmp_path, config=config)
    write_recording_readiness(paths.recording_readiness, ready=False, phase="roi_mismatch_recalibration_available")

    plan = plan_offline_pipeline(paths)
    state = statuses(plan)
    suggest_step = next(step for step in plan["steps"] if step["id"] == "suggest_config_from_readiness")

    assert state["suggest_config_from_readiness"] == "ready"
    assert "tools/suggest_config_from_readiness.py" in suggest_step["command"]
    assert f"--out {paths.suggested_config.as_posix()}" in suggest_step["command"]


def test_plan_exposes_auto_configure_readiness_command(tmp_path: Path) -> None:
    config = tmp_path / "config.local.json"
    touch(config)
    paths = pipeline_paths(tmp_path, config=config)

    plan = plan_offline_pipeline(paths)
    auto_step = next(step for step in plan["steps"] if step["id"] == "auto_configure_readiness")

    assert auto_step["status"] == "ready"
    assert "tools/auto_configure_readiness.py" in auto_step["command"]
    assert f"--out {paths.readiness_auto_configure.as_posix()}" in auto_step["command"]


def test_plan_applies_config_suggestion_when_generated_files_exist(tmp_path: Path) -> None:
    config = tmp_path / "config.local.json"
    touch(config)
    paths = pipeline_paths(tmp_path, config=config)
    touch(paths.suggested_config)
    touch(paths.config_suggestion)

    plan = plan_offline_pipeline(paths)
    state = statuses(plan)
    apply_step = next(step for step in plan["steps"] if step["id"] == "apply_config_suggestion")

    assert state["apply_config_suggestion"] == "ready"
    assert "tools/apply_config_suggestion.py apply" in apply_step["command"]
    assert f"--backup {paths.config_backup.as_posix()}" in apply_step["command"]


def test_plan_marks_downstream_detection_steps_ready_when_inputs_exist(tmp_path: Path) -> None:
    config = tmp_path / "config.local.json"
    observations = tmp_path / "observations" / "observations.jsonl"
    cvat_manifest = tmp_path / "dataset" / "cvat_frames" / "manifest.json"
    detection_manifest = tmp_path / "dataset" / "detection_manifest.json"
    detection_predictions = tmp_path / "dataset" / "detection_predictions.json"
    for path in (config, observations, cvat_manifest, detection_manifest, detection_predictions):
        touch(path)
    paths = pipeline_paths(tmp_path, config=config)

    plan = plan_offline_pipeline(paths)
    state = statuses(plan)

    assert state["export_cvat_frames"] == "done"
    assert state["build_detection_dataset"] == "done"
    assert state["validate_detection_dataset"] == "ready"
    assert state["summarize_detection_annotation_plan"] == "ready"
    assert state["evaluate_detection_predictions"] == "ready"
    assert state["export_detection_overlays"] == "ready"


def test_plan_uses_static_detector_when_detector_config_exists(tmp_path: Path) -> None:
    config = tmp_path / "config.local.json"
    detection_manifest = tmp_path / "dataset" / "detection_manifest.json"
    detector_config = tmp_path / "detector_config.json"
    for path in (config, detection_manifest, detector_config):
        touch(path)
    paths = pipeline_paths(tmp_path, config=config, detector_config=detector_config)

    plan = plan_offline_pipeline(paths)
    export_step = next(step for step in plan["steps"] if step["id"] == "export_detection_predictions")

    assert export_step["status"] == "ready"
    assert "--engine static" in export_step["command"]
    assert f"--engine-config {detector_config.as_posix()}" in export_step["command"]


def test_plan_uses_rfdetr_candidate_with_missing_engine_skip_by_default(tmp_path: Path) -> None:
    config = tmp_path / "config.local.json"
    detection_manifest = tmp_path / "dataset" / "detection_manifest.json"
    for path in (config, detection_manifest):
        touch(path)
    paths = pipeline_paths(tmp_path, config=config, detector_config=tmp_path / "missing_detector_config.json")

    plan = plan_offline_pipeline(paths)
    export_step = next(step for step in plan["steps"] if step["id"] == "export_detection_predictions")

    assert export_step["status"] == "ready"
    assert "--engine rfdetr" in export_step["command"]
    assert "--allow-missing-engine" in export_step["command"]


def test_plan_seeds_ocr_annotations_when_config_and_image_exist(tmp_path: Path) -> None:
    config = tmp_path / "config.local.json"
    ocr_image = tmp_path / "calibration_screenshot.png"
    for path in (config, ocr_image):
        touch(path)
    paths = pipeline_paths(tmp_path, config=config, ocr_image=ocr_image)

    plan = plan_offline_pipeline(paths)
    state = statuses(plan)

    assert state["seed_ocr_annotations"] == "ready"
    assert state["export_ocr_label_sheet"] == "blocked"
    assert state["apply_ocr_labels"] == "blocked"
    assert state["build_ocr_samples"] == "blocked"
    seed_step = next(step for step in plan["steps"] if step["id"] == "seed_ocr_annotations")
    assert "tools/seed_ocr_annotations.py" in seed_step["command"]
    assert f"--image {ocr_image.as_posix()}" in seed_step["command"]


def test_plan_builds_ocr_samples_when_seed_annotations_exist(tmp_path: Path) -> None:
    config = tmp_path / "config.local.json"
    ocr_image = tmp_path / "calibration_screenshot.png"
    ocr_annotations = tmp_path / "ocr_annotations.json"
    for path in (config, ocr_image):
        touch(path)
    write_ocr_annotations(ocr_annotations, expected_text="7")
    paths = pipeline_paths(tmp_path, config=config, ocr_annotations=ocr_annotations, ocr_image=ocr_image)

    plan = plan_offline_pipeline(paths)
    state = statuses(plan)

    assert state["seed_ocr_annotations"] == "done"
    assert state["export_ocr_label_sheet"] == "ready"
    assert state["apply_ocr_labels"] == "blocked"
    assert state["build_ocr_samples"] == "ready"


def test_plan_exports_ocr_predictions_with_missing_engine_skip_enabled(tmp_path: Path) -> None:
    paths = pipeline_paths(tmp_path)
    touch(paths.ocr_samples)

    plan = plan_offline_pipeline(paths)
    step = next(item for item in plan["steps"] if item["id"] == "export_ocr_predictions")

    assert step["status"] in {"ready", "done"}
    assert "--engine rapidocr" in step["command"]
    assert "--allow-missing-engine" in step["command"]


def test_plan_blocks_ocr_samples_when_seed_annotations_need_manual_labels(tmp_path: Path) -> None:
    config = tmp_path / "config.local.json"
    ocr_image = tmp_path / "calibration_screenshot.png"
    ocr_annotations = tmp_path / "ocr_annotations.json"
    for path in (config, ocr_image):
        touch(path)
    write_ocr_annotations(ocr_annotations, expected_text="", needs_manual_label=True)
    paths = pipeline_paths(tmp_path, config=config, ocr_annotations=ocr_annotations, ocr_image=ocr_image)

    plan = plan_offline_pipeline(paths)
    build_step = next(step for step in plan["steps"] if step["id"] == "build_ocr_samples")

    assert statuses(plan)["export_ocr_label_sheet"] == "ready"
    assert statuses(plan)["apply_ocr_labels"] == "blocked"
    assert build_step["status"] == "blocked"
    assert f"{ocr_annotations.as_posix()}:manual_labels" in build_step["missing_inputs"]


def test_plan_applies_ocr_labels_when_label_file_exists(tmp_path: Path) -> None:
    config = tmp_path / "config.local.json"
    ocr_image = tmp_path / "calibration_screenshot.png"
    ocr_annotations = tmp_path / "ocr_annotations.json"
    ocr_labels = tmp_path / "ocr_labels.csv"
    for path in (config, ocr_image):
        touch(path)
    write_ocr_annotations(ocr_annotations, expected_text="", needs_manual_label=True)
    ocr_labels.write_text("field,expected_text\nhero_level,7\n", encoding="utf-8")
    paths = pipeline_paths(
        tmp_path,
        config=config,
        ocr_annotations=ocr_annotations,
        ocr_labels=ocr_labels,
        ocr_image=ocr_image,
    )

    plan = plan_offline_pipeline(paths)
    state = statuses(plan)

    assert state["apply_ocr_labels"] == "ready"
    apply_step = next(step for step in plan["steps"] if step["id"] == "apply_ocr_labels")
    assert f"--labels {ocr_labels.as_posix()}" in apply_step["command"]


def test_plan_blocks_empty_ocr_label_template_until_text_is_filled(tmp_path: Path) -> None:
    config = tmp_path / "config.local.json"
    ocr_image = tmp_path / "calibration_screenshot.png"
    ocr_annotations = tmp_path / "ocr_annotations.json"
    ocr_labels = tmp_path / "ocr_labels.csv"
    touch(config)
    touch(ocr_image)
    write_ocr_annotations(ocr_annotations, expected_text="", needs_manual_label=True)
    ocr_labels.write_text("id,field,expected_text,visible\n000000_hero_level,hero_level,,true\n", encoding="utf-8")
    paths = pipeline_paths(
        tmp_path,
        config=config,
        ocr_annotations=ocr_annotations,
        ocr_labels=ocr_labels,
        ocr_image=ocr_image,
    )

    plan = plan_offline_pipeline(paths)
    apply_step = next(step for step in plan["steps"] if step["id"] == "apply_ocr_labels")

    assert statuses(plan)["apply_ocr_labels"] == "blocked"
    assert f"{ocr_labels.as_posix()}:expected_text" in apply_step["missing_inputs"]


def test_plan_marks_ocr_label_sheet_done_when_export_exists(tmp_path: Path) -> None:
    config = tmp_path / "config.local.json"
    ocr_image = tmp_path / "calibration_screenshot.png"
    ocr_annotations = tmp_path / "ocr_annotations.json"
    for path in (config, ocr_image):
        touch(path)
    write_ocr_annotations(ocr_annotations, expected_text="", needs_manual_label=True)
    paths = pipeline_paths(tmp_path, config=config, ocr_annotations=ocr_annotations, ocr_image=ocr_image)
    touch(paths.ocr_label_sheet)

    plan = plan_offline_pipeline(paths)
    state = statuses(plan)

    assert state["export_ocr_label_sheet"] == "done"
    assert state["build_ocr_samples"] == "blocked"


def test_plan_marks_quality_gates_ready_when_reports_exist(tmp_path: Path) -> None:
    paths = pipeline_paths(tmp_path)
    for path in (
        paths.validation_summary,
        paths.observation_summary,
        paths.policy_replay,
        paths.detection_eval,
        paths.ocr_eval,
    ):
        touch(path)

    plan = plan_offline_pipeline(paths)
    state = statuses(plan)

    assert state["summarize_quality_gates"] in {"ready", "done"}


def test_plan_keeps_quality_gates_blocked_when_only_partial_output_exists(tmp_path: Path) -> None:
    paths = pipeline_paths(tmp_path)
    touch(paths.ocr_eval)
    paths.quality_gates.write_text('{"format":"quality_gates_v1","status":"partial"}\n', encoding="utf-8")

    plan = plan_offline_pipeline(paths)
    step = next(item for item in plan["steps"] if item["id"] == "summarize_quality_gates")

    assert step["status"] == "blocked"
    assert paths.validation_summary.as_posix() in step["missing_inputs"]
    assert paths.observation_summary.as_posix() in step["missing_inputs"]
    assert paths.policy_replay.as_posix() in step["missing_inputs"]
    assert paths.detection_eval.as_posix() in step["missing_inputs"]


def test_plan_summarizes_ocr_technical_eval_when_reports_exist(tmp_path: Path) -> None:
    paths = pipeline_paths(tmp_path)
    for path in (paths.ocr_samples, paths.ocr_predictions, paths.ocr_eval):
        touch(path)

    plan = plan_offline_pipeline(paths)
    step = next(item for item in plan["steps"] if item["id"] == "summarize_ocr_technical_eval")

    assert step["status"] in {"ready", "done"}
    assert "tools/summarize_ocr_technical_eval.py" in step["command"]
    assert f"--out {paths.ocr_technical_eval.as_posix()}" in step["command"]


def test_plan_summarizes_detection_technical_eval_when_reports_exist(tmp_path: Path) -> None:
    paths = pipeline_paths(tmp_path)
    for path in (paths.detection_manifest, paths.detection_predictions, paths.detection_eval):
        touch(path)

    plan = plan_offline_pipeline(paths)
    step = next(item for item in plan["steps"] if item["id"] == "summarize_detection_technical_eval")

    assert step["status"] == "ready"
    assert "tools/summarize_detection_technical_eval.py" in step["command"]
    assert f"--out {paths.detection_technical_eval.as_posix()}" in step["command"]


def test_plan_summarizes_detection_annotation_plan_when_manifest_exists(tmp_path: Path) -> None:
    paths = pipeline_paths(tmp_path)
    touch(paths.detection_manifest)

    plan = plan_offline_pipeline(paths)
    step = next(item for item in plan["steps"] if item["id"] == "summarize_detection_annotation_plan")

    assert step["status"] == "ready"
    assert "tools/summarize_detection_annotation_plan.py" in step["command"]
    assert f"--out {paths.detection_annotation_plan.as_posix()}" in step["command"]
