from __future__ import annotations

import argparse
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class PipelinePaths:
    config: Path = Path("config.local.json")
    environment_check: Path = Path("environment_check.json")
    code_quality: Path = Path("code_quality.json")
    recording_readiness: Path = Path("recording_readiness.json")
    suggested_config: Path = Path("config.suggested.json")
    config_suggestion: Path = Path("config_suggestion.json")
    config_backup: Path = Path("config.local.json.bak")
    config_apply_summary: Path = Path("config_apply_summary.json")
    readiness_auto_configure: Path = Path("readiness_auto_configure.json")
    observations_dir: Path = Path("observations")
    dataset_dir: Path = Path("dataset")
    cvat_xml: Path = Path("dataset/cvat_annotations.xml")
    detector_config: Path = Path("detector_config.json")
    ocr_annotations: Path = Path("ocr_annotations.json")
    ocr_labels: Path = Path("ocr_labels.csv")
    ocr_image: Path = Path("calibration_screenshot.png")

    @property
    def observations_jsonl(self) -> Path:
        return self.observations_dir / "observations.jsonl"

    @property
    def observation_manifest(self) -> Path:
        return self.observations_dir / "manifest.json"

    @property
    def observation_summary(self) -> Path:
        return self.observations_dir / "summary.json"

    @property
    def policy_replay(self) -> Path:
        return self.observations_dir / "policy_replay.json"

    @property
    def cvat_manifest(self) -> Path:
        return self.dataset_dir / "cvat_frames" / "manifest.json"

    @property
    def detection_manifest(self) -> Path:
        return self.dataset_dir / "detection_manifest.json"

    @property
    def detection_annotation_plan(self) -> Path:
        return Path("docs/detection_annotation_plan.json")

    @property
    def validation_summary(self) -> Path:
        return self.dataset_dir / "validation_summary.json"

    @property
    def coco_annotations(self) -> Path:
        return self.dataset_dir / "coco" / "annotations.json"

    @property
    def detection_predictions(self) -> Path:
        return self.dataset_dir / "detection_predictions.json"

    @property
    def detection_eval(self) -> Path:
        return self.dataset_dir / "detection_eval.json"

    @property
    def detection_overlays(self) -> Path:
        return self.dataset_dir / "detection_overlays" / "manifest.json"

    @property
    def ocr_samples(self) -> Path:
        return self.dataset_dir / "ocr_samples.json"

    @property
    def ocr_label_sheet(self) -> Path:
        return self.dataset_dir / "ocr_label_sheet" / "manifest.json"

    @property
    def ocr_predictions(self) -> Path:
        return self.dataset_dir / "ocr_predictions.json"

    @property
    def ocr_eval(self) -> Path:
        return self.dataset_dir / "ocr_eval.json"

    @property
    def quality_gates(self) -> Path:
        return Path("quality_gates.json")

    @property
    def ocr_technical_eval(self) -> Path:
        return Path("docs/ocr_technical_eval.json")

    @property
    def detection_technical_eval(self) -> Path:
        return Path("docs/detection_technical_eval.json")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Plan the offline observation/dataset/evaluation pipeline.")
    parser.add_argument("--config", type=Path, default=Path("config.local.json"))
    parser.add_argument("--code-quality", type=Path, default=Path("code_quality.json"))
    parser.add_argument("--recording-readiness", type=Path, default=Path("recording_readiness.json"))
    parser.add_argument("--suggested-config", type=Path, default=Path("config.suggested.json"))
    parser.add_argument("--config-suggestion", type=Path, default=Path("config_suggestion.json"))
    parser.add_argument("--config-backup", type=Path, default=Path("config.local.json.bak"))
    parser.add_argument("--config-apply-summary", type=Path, default=Path("config_apply_summary.json"))
    parser.add_argument("--readiness-auto-configure", type=Path, default=Path("readiness_auto_configure.json"))
    parser.add_argument("--observations", type=Path, default=Path("observations"))
    parser.add_argument("--dataset", type=Path, default=Path("dataset"))
    parser.add_argument("--cvat-xml", type=Path, default=Path("dataset/cvat_annotations.xml"))
    parser.add_argument("--detector-config", type=Path, default=Path("detector_config.json"))
    parser.add_argument("--ocr-annotations", type=Path, default=Path("ocr_annotations.json"))
    parser.add_argument("--ocr-labels", type=Path, default=Path("ocr_labels.csv"))
    parser.add_argument("--ocr-image", type=Path, default=Path("calibration_screenshot.png"))
    parser.add_argument("--out", type=Path, default=None)
    return parser.parse_args()


def exists(path: Path) -> bool:
    return path.exists()


def ps(path: Path) -> str:
    return path.as_posix()


def step(
    step_id: str,
    owner: str,
    description: str,
    inputs: list[Path],
    outputs: list[Path],
    command: str,
    optional_inputs: list[Path] | None = None,
    extra_missing_inputs: list[str] | None = None,
    force_ready_when_inputs_present: bool = False,
    block_when_inputs_missing: bool = False,
) -> dict[str, Any]:
    optional_inputs = optional_inputs or []
    extra_missing_inputs = extra_missing_inputs or []
    missing_inputs = [ps(path) for path in inputs if not exists(path)]
    missing_inputs.extend(extra_missing_inputs)
    present_outputs = [path for path in outputs if exists(path)]
    if block_when_inputs_missing and missing_inputs:
        status = "blocked"
    elif force_ready_when_inputs_present and not missing_inputs:
        status = "ready"
    elif present_outputs and len(present_outputs) == len(outputs):
        status = "done"
    elif missing_inputs:
        status = "blocked"
    else:
        status = "ready"
    return {
        "id": step_id,
        "owner": owner,
        "description": description,
        "status": status,
        "inputs": [ps(path) for path in inputs],
        "optional_inputs": [ps(path) for path in optional_inputs],
        "missing_inputs": missing_inputs,
        "outputs": [ps(path) for path in outputs],
        "command": command,
    }


def ocr_annotations_need_manual_labels(path: Path) -> bool:
    if not exists(path):
        return False
    try:
        with path.open("r", encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, json.JSONDecodeError):
        return True

    samples = data.get("samples")
    if not isinstance(samples, list) or not samples:
        return True

    for sample in samples:
        if not isinstance(sample, dict):
            return True
        visible = sample.get("visible", True)
        expected_text = sample.get("expected_text", "")
        if sample.get("needs_manual_label") is True:
            return True
        if visible is True and (not isinstance(expected_text, str) or not expected_text.strip()):
            return True
    return False


def ocr_labels_need_expected_text(path: Path) -> bool:
    if not exists(path):
        return False
    try:
        import csv

        text = path.read_text(encoding="utf-8-sig")
        reader = csv.DictReader(text.splitlines())
        if reader.fieldnames is None:
            return True
        if "expected_text" not in reader.fieldnames:
            return True
        has_rows = False
        for row in reader:
            has_rows = True
            visible = str(row.get("visible", "true")).strip().lower()
            if visible not in {"0", "false", "no", "n"} and not str(row.get("expected_text", "")).strip():
                return True
        return not has_rows
    except OSError:
        return True


def recording_readiness_ready(path: Path) -> bool:
    if not exists(path):
        return False
    try:
        with path.open("r", encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, json.JSONDecodeError):
        return False
    return data.get("format") == "recording_readiness_v1" and data.get("ready") is True


def recording_readiness_phase(path: Path) -> str | None:
    if not exists(path):
        return None
    try:
        with path.open("r", encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, json.JSONDecodeError):
        return None
    phase_hint = data.get("phase_hint")
    if isinstance(phase_hint, dict) and isinstance(phase_hint.get("phase"), str):
        return phase_hint["phase"]
    return None


def build_detection_dataset_command(paths: PipelinePaths) -> str:
    command = (
        "python tools/build_detection_dataset.py "
        f"--frames-manifest {ps(paths.cvat_manifest)} "
        f"--out {ps(paths.detection_manifest)}"
    )
    if exists(paths.cvat_xml):
        command += f" --cvat-xml {ps(paths.cvat_xml)}"
    return command


def export_detection_predictions_command(paths: PipelinePaths) -> str:
    command = (
        "python tools/export_detection_predictions.py "
        f"--manifest {ps(paths.detection_manifest)} "
        "--engine rfdetr "
        f"--out {ps(paths.detection_predictions)} "
        "--allow-missing-engine"
    )
    if exists(paths.detector_config):
        command = (
            "python tools/export_detection_predictions.py "
            f"--manifest {ps(paths.detection_manifest)} "
            "--engine static "
            f"--engine-config {ps(paths.detector_config)} "
            f"--out {ps(paths.detection_predictions)}"
        )
    return command


def plan_offline_pipeline(paths: PipelinePaths) -> dict[str, Any]:
    steps = [
        step(
            "environment_check",
            "A8",
            "Validate Python, dependencies, and config schema.",
            [paths.config],
            [paths.environment_check],
            f"python tools/check_environment.py --config {ps(paths.config)} --out {ps(paths.environment_check)}",
        ),
        step(
            "code_quality_check",
            "A8",
            "Run ruff lint and format checks when the dev tool is installed.",
            [Path("pyproject.toml")],
            [paths.code_quality],
            f"python tools/check_code_quality.py --out {ps(paths.code_quality)}",
        ),
        step(
            "check_recording_readiness",
            "A8",
            "Check whether Dota 2 window and in-game HUD are ready for recording.",
            [paths.config],
            [paths.recording_readiness],
            (
                "python tools/check_recording_readiness.py "
                f"--config {ps(paths.config)} "
                f"--out {ps(paths.recording_readiness)} "
                "--debug-dir readiness_debug"
            ),
            force_ready_when_inputs_present=not recording_readiness_ready(paths.recording_readiness),
        ),
        step(
            "record_observations",
            "A2",
            "Record read-only screenshots and observations.",
            [paths.config, paths.recording_readiness],
            [paths.observations_jsonl, paths.observation_manifest],
            f"python record_observations.py --config {ps(paths.config)} --out {ps(paths.observations_dir)} --seconds 300 --fps 1",
            extra_missing_inputs=(
                [f"{ps(paths.recording_readiness)}:ready"]
                if exists(paths.recording_readiness) and not recording_readiness_ready(paths.recording_readiness)
                else []
            ),
        ),
        step(
            "auto_configure_readiness",
            "A8",
            "Wait for Dota 2 readiness, auto-apply safe HUD ROI suggestions, and re-check.",
            [paths.config],
            [paths.readiness_auto_configure],
            (
                "python tools/auto_configure_readiness.py "
                f"--config {ps(paths.config)} "
                f"--readiness {ps(paths.recording_readiness)} "
                f"--suggested {ps(paths.suggested_config)} "
                f"--suggestion-summary {ps(paths.config_suggestion)} "
                f"--backup {ps(paths.config_backup)} "
                f"--apply-summary {ps(paths.config_apply_summary)} "
                f"--out {ps(paths.readiness_auto_configure)}"
            ),
        ),
        step(
            "suggest_config_from_readiness",
            "A8",
            "Generate a suggested config from readiness auto-detected HUD bar candidates.",
            [paths.config, paths.recording_readiness],
            [paths.suggested_config, paths.config_suggestion],
            (
                "python tools/suggest_config_from_readiness.py "
                f"--config {ps(paths.config)} "
                f"--readiness {ps(paths.recording_readiness)} "
                f"--out {ps(paths.suggested_config)} "
                f"--summary {ps(paths.config_suggestion)}"
            ),
            extra_missing_inputs=(
                [f"{ps(paths.recording_readiness)}:phase=roi_mismatch_recalibration_available"]
                if exists(paths.recording_readiness)
                and recording_readiness_phase(paths.recording_readiness) != "roi_mismatch_recalibration_available"
                else []
            ),
            block_when_inputs_missing=True,
        ),
        step(
            "apply_config_suggestion",
            "A8",
            "Apply a generated config suggestion after schema validation and backup.",
            [paths.config, paths.suggested_config, paths.config_suggestion],
            [paths.config_backup, paths.config_apply_summary],
            (
                "python tools/apply_config_suggestion.py apply "
                f"--config {ps(paths.config)} "
                f"--suggested {ps(paths.suggested_config)} "
                f"--suggestion-summary {ps(paths.config_suggestion)} "
                f"--backup {ps(paths.config_backup)} "
                f"--out {ps(paths.config_apply_summary)}"
            ),
            block_when_inputs_missing=True,
        ),
        step(
            "evaluate_observations",
            "A6",
            "Evaluate HUD stability and action safety from observations.",
            [paths.observations_jsonl],
            [paths.observation_summary],
            f"python tools/evaluate_observations.py --input {ps(paths.observations_jsonl)} --out {ps(paths.observation_summary)}",
        ),
        step(
            "replay_policy",
            "A6",
            "Replay current policy against recorded observations.",
            [paths.observations_jsonl, paths.config],
            [paths.policy_replay],
            f"python tools/replay_policy.py --input {ps(paths.observations_jsonl)} --config {ps(paths.config)} --out {ps(paths.policy_replay)}",
        ),
        step(
            "export_cvat_frames",
            "A2",
            "Export sampled screenshots for CVAT annotation.",
            [paths.observations_jsonl],
            [paths.cvat_manifest],
            f"python tools/export_cvat_frames.py --input {ps(paths.observations_dir)} --out {ps(paths.dataset_dir / 'cvat_frames')} --every 5",
        ),
        step(
            "build_detection_dataset",
            "A2",
            "Build detection_manifest_v1 from CVAT frames and optional annotations.",
            [paths.cvat_manifest],
            [paths.detection_manifest],
            build_detection_dataset_command(paths),
            optional_inputs=[paths.cvat_xml],
        ),
        step(
            "validate_detection_dataset",
            "A2",
            "Validate detection manifest before training/export.",
            [paths.detection_manifest],
            [paths.validation_summary],
            f"python tools/validate_detection_dataset.py --input {ps(paths.detection_manifest)} --out {ps(paths.validation_summary)}",
        ),
        step(
            "summarize_detection_annotation_plan",
            "A2",
            "Summarize the next CVAT labeling batch for detector evaluation.",
            [paths.detection_manifest],
            [paths.detection_annotation_plan],
            (
                "python tools/summarize_detection_annotation_plan.py "
                f"--manifest {ps(paths.detection_manifest)} "
                f"--out {ps(paths.detection_annotation_plan)}"
            ),
        ),
        step(
            "export_coco_detection",
            "A2",
            "Export COCO annotations for external training stacks.",
            [paths.detection_manifest],
            [paths.coco_annotations],
            f"python tools/export_coco_detection.py --input {ps(paths.detection_manifest)} --out {ps(paths.coco_annotations)}",
        ),
        step(
            "export_detection_predictions",
            "A3",
            "Run detector adapter and export detection_predictions_v1.",
            [paths.detection_manifest],
            [paths.detection_predictions],
            export_detection_predictions_command(paths),
            optional_inputs=[paths.detector_config],
        ),
        step(
            "evaluate_detection_predictions",
            "A6",
            "Evaluate detection predictions against annotations.",
            [paths.detection_manifest, paths.detection_predictions],
            [paths.detection_eval],
            f"python tools/evaluate_detection_predictions.py --manifest {ps(paths.detection_manifest)} --predictions {ps(paths.detection_predictions)} --out {ps(paths.detection_eval)}",
        ),
        step(
            "export_detection_overlays",
            "A6",
            "Render GT/prediction overlay images for manual review.",
            [paths.detection_manifest, paths.detection_predictions],
            [paths.detection_overlays],
            f"python tools/export_detection_overlays.py --manifest {ps(paths.detection_manifest)} --predictions {ps(paths.detection_predictions)} --out {ps(paths.dataset_dir / 'detection_overlays')}",
        ),
        step(
            "summarize_detection_technical_eval",
            "A3",
            "Summarize RF-DETR detector technical fit and next action.",
            [paths.detection_manifest, paths.detection_predictions, paths.detection_eval],
            [paths.detection_technical_eval],
            (
                "python tools/summarize_detection_technical_eval.py "
                f"--manifest {ps(paths.detection_manifest)} "
                f"--predictions {ps(paths.detection_predictions)} "
                f"--eval {ps(paths.detection_eval)} "
                f"--out {ps(paths.detection_technical_eval)}"
            ),
        ),
        step(
            "seed_ocr_annotations",
            "A10",
            "Seed OCR annotation draft from calibrated HUD ROIs and a screenshot.",
            [paths.config, paths.ocr_image],
            [paths.ocr_annotations],
            (
                "python tools/seed_ocr_annotations.py "
                f"--config {ps(paths.config)} "
                f"--image {ps(paths.ocr_image)} "
                f"--out {ps(paths.ocr_annotations)}"
            ),
        ),
        step(
            "export_ocr_label_sheet",
            "A10",
            "Export cropped HUD OCR ROIs and an HTML label sheet for manual transcription.",
            [paths.ocr_annotations],
            [paths.ocr_label_sheet],
            f"python tools/export_ocr_label_sheet.py --annotations {ps(paths.ocr_annotations)} --out {ps(paths.dataset_dir / 'ocr_label_sheet')}",
        ),
        step(
            "apply_ocr_labels",
            "A10",
            "Apply manual OCR labels from CSV/TSV into ocr_annotations.json.",
            [paths.ocr_annotations, paths.ocr_labels],
            [paths.ocr_annotations],
            f"python tools/apply_ocr_labels.py --annotations {ps(paths.ocr_annotations)} --labels {ps(paths.ocr_labels)} --out {ps(paths.ocr_annotations)}",
            extra_missing_inputs=(
                [f"{ps(paths.ocr_labels)}:expected_text"]
                if ocr_annotations_need_manual_labels(paths.ocr_annotations)
                and ocr_labels_need_expected_text(paths.ocr_labels)
                else []
            ),
            force_ready_when_inputs_present=ocr_annotations_need_manual_labels(paths.ocr_annotations),
            block_when_inputs_missing=True,
        ),
        step(
            "build_ocr_samples",
            "A10",
            "Build OCR regression samples from manual annotations.",
            [paths.ocr_annotations],
            [paths.ocr_samples],
            f"python tools/build_ocr_samples.py --annotations {ps(paths.ocr_annotations)} --out {ps(paths.ocr_samples)}",
            extra_missing_inputs=(
                [f"{ps(paths.ocr_annotations)}:manual_labels"]
                if ocr_annotations_need_manual_labels(paths.ocr_annotations)
                else []
            ),
        ),
        step(
            "export_ocr_predictions",
            "A10",
            "Run OCR adapter and export ocr_predictions_v1.",
            [paths.ocr_samples],
            [paths.ocr_predictions],
            (
                "python tools/export_ocr_predictions.py "
                f"--samples {ps(paths.ocr_samples)} "
                "--engine rapidocr "
                f"--out {ps(paths.ocr_predictions)} "
                "--allow-missing-engine"
            ),
        ),
        step(
            "evaluate_ocr_samples",
            "A10",
            "Evaluate OCR predictions against visible samples.",
            [paths.ocr_samples, paths.ocr_predictions],
            [paths.ocr_eval],
            f"python tools/evaluate_ocr_samples.py --samples {ps(paths.ocr_samples)} --predictions {ps(paths.ocr_predictions)} --out {ps(paths.ocr_eval)}",
        ),
        step(
            "summarize_ocr_technical_eval",
            "A10",
            "Summarize RapidOCR technical fit and next action.",
            [paths.ocr_samples, paths.ocr_predictions, paths.ocr_eval],
            [paths.ocr_technical_eval],
            (
                "python tools/summarize_ocr_technical_eval.py "
                f"--samples {ps(paths.ocr_samples)} "
                f"--predictions {ps(paths.ocr_predictions)} "
                f"--eval {ps(paths.ocr_eval)} "
                f"--out {ps(paths.ocr_technical_eval)}"
            ),
        ),
        step(
            "summarize_quality_gates",
            "A6",
            "Summarize offline quality gates from generated reports.",
            [
                paths.validation_summary,
                paths.observation_summary,
                paths.policy_replay,
                paths.detection_eval,
                paths.ocr_eval,
            ],
            [paths.quality_gates],
            (
                "python tools/summarize_quality_gates.py "
                f"--dataset-validation {ps(paths.validation_summary)} "
                f"--observation-summary {ps(paths.observation_summary)} "
                f"--policy-replay {ps(paths.policy_replay)} "
                f"--detection-eval {ps(paths.detection_eval)} "
                f"--ocr-eval {ps(paths.ocr_eval)} "
                f"--out {ps(paths.quality_gates)}"
            ),
            block_when_inputs_missing=True,
        ),
    ]
    counts = {status: sum(1 for item in steps if item["status"] == status) for status in ("done", "ready", "blocked")}
    return {
        "format": "offline_pipeline_plan_v1",
        "step_count": len(steps),
        "counts": counts,
        "next_ready": [item["id"] for item in steps if item["status"] == "ready"],
        "steps": steps,
    }


def main() -> None:
    args = parse_args()
    paths = PipelinePaths(
        config=args.config,
        environment_check=Path("environment_check.json"),
        code_quality=args.code_quality,
        recording_readiness=args.recording_readiness,
        suggested_config=args.suggested_config,
        config_suggestion=args.config_suggestion,
        config_backup=args.config_backup,
        config_apply_summary=args.config_apply_summary,
        readiness_auto_configure=args.readiness_auto_configure,
        observations_dir=args.observations,
        dataset_dir=args.dataset,
        cvat_xml=args.cvat_xml,
        detector_config=args.detector_config,
        ocr_annotations=args.ocr_annotations,
        ocr_labels=args.ocr_labels,
        ocr_image=args.ocr_image,
    )
    plan = plan_offline_pipeline(paths)
    text = json.dumps(plan, ensure_ascii=False, indent=2)
    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text + "\n", encoding="utf-8")
        print(f"wrote {args.out}")
    else:
        print(text)


if __name__ == "__main__":
    main()
