from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.plan_offline_pipeline import PipelinePaths
from tools.prepare_detection_annotation_inputs import ORDERED_STEPS, PREP_FORMAT, prepare_detection_annotation_inputs
from tools.run_agent_acceptance import is_safe_acceptance_command

DETECTION_ANNOTATION_INPUT_PREP_VALIDATION_FORMAT = "detection_annotation_input_prep_validation_v1"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Validate detection_annotation_input_prep_v1.")
    parser.add_argument("--prep", type=Path, default=Path("detection_annotation_input_prep.json"))
    parser.add_argument("--config", type=Path, default=Path("config.local.json"))
    parser.add_argument("--recording-readiness", type=Path, default=Path("recording_readiness.json"))
    parser.add_argument("--suggested-config", type=Path, default=Path("config.suggested.json"))
    parser.add_argument("--config-suggestion", type=Path, default=Path("config_suggestion.json"))
    parser.add_argument("--config-backup", type=Path, default=Path("config.local.json.bak"))
    parser.add_argument("--config-apply-summary", type=Path, default=Path("config_apply_summary.json"))
    parser.add_argument("--readiness-auto-configure", type=Path, default=Path("readiness_auto_configure.json"))
    parser.add_argument("--observations", type=Path, default=Path("observations"))
    parser.add_argument("--dataset", type=Path, default=Path("dataset"))
    parser.add_argument("--cvat-xml", type=Path, default=Path("dataset/cvat_annotations.xml"))
    parser.add_argument("--out", type=Path, default=None)
    return parser.parse_args()


def paths_from_args(args: argparse.Namespace) -> PipelinePaths:
    return PipelinePaths(
        config=args.config,
        recording_readiness=args.recording_readiness,
        suggested_config=args.suggested_config,
        config_suggestion=args.config_suggestion,
        config_backup=args.config_backup,
        config_apply_summary=args.config_apply_summary,
        readiness_auto_configure=args.readiness_auto_configure,
        observations_dir=args.observations,
        dataset_dir=args.dataset,
        cvat_xml=args.cvat_xml,
    )


def load_json(path: Path) -> dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path} must contain a JSON object.")
    return data


def issue(code: str, message: str, expected: Any = None, actual: Any = None) -> dict[str, Any]:
    item: dict[str, Any] = {"severity": "error", "code": code, "message": message}
    if expected is not None:
        item["expected"] = expected
    if actual is not None:
        item["actual"] = actual
    return item


def validate_detection_annotation_input_prep(
    prep_path: Path = Path("detection_annotation_input_prep.json"),
    pipeline_paths: PipelinePaths | None = None,
) -> dict[str, Any]:
    paths = pipeline_paths or PipelinePaths()
    issues: list[dict[str, Any]] = []
    if not prep_path.exists():
        issues.append(issue("missing_detection_annotation_input_prep", f"{prep_path} does not exist."))
        actual: dict[str, Any] = {}
    else:
        actual = load_json(prep_path)

    expected = prepare_detection_annotation_inputs(paths)
    if actual.get("format") != PREP_FORMAT:
        issues.append(issue("invalid_format", f"detection annotation input prep format must be {PREP_FORMAT}."))
    for field in (
        "execute",
        "all_ready",
        "include_readiness_wait",
        "include_live_recording",
        "valid",
        "complete",
        "ordered_steps",
        "initial_ordered_steps",
        "next_ready_step",
        "next_blocker",
        "skipped_wait_step",
        "skipped_live_step",
        "executions",
        "outputs",
    ):
        if actual.get(field) != expected.get(field):
            issues.append(
                issue(
                    f"detection_annotation_input_prep_{field}_mismatch",
                    f"detection annotation input prep {field} does not match the current generated plan.",
                    expected.get(field),
                    actual.get(field),
                )
            )

    if actual.get("execute") is not False:
        issues.append(issue("detection_annotation_input_prep_must_be_plan_only", "contracted prep must be plan-only."))
    steps = actual.get("ordered_steps")
    if isinstance(steps, list):
        actual_ids = [step.get("id") for step in steps if isinstance(step, dict)]
        if actual_ids != ORDERED_STEPS:
            issues.append(issue("detection_annotation_input_prep_order_mismatch", "ordered steps are not canonical.", ORDERED_STEPS, actual_ids))
        for step in steps:
            if not isinstance(step, dict):
                continue
            command = step.get("command")
            if isinstance(command, str) and not is_safe_acceptance_command(command):
                issues.append(issue("detection_annotation_input_prep_unsafe_command", f"unsafe command: {command}"))
    else:
        issues.append(issue("detection_annotation_input_prep_steps_not_list", "ordered_steps must be a list."))

    error_count = len(issues)
    return {
        "format": DETECTION_ANNOTATION_INPUT_PREP_VALIDATION_FORMAT,
        "valid": error_count == 0,
        "source_detection_annotation_input_prep": prep_path.as_posix(),
        "error_count": error_count,
        "warning_count": 0,
        "issues": issues,
    }


def main() -> None:
    args = parse_args()
    summary = validate_detection_annotation_input_prep(args.prep, paths_from_args(args))
    text = json.dumps(summary, ensure_ascii=False, indent=2)
    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text + "\n", encoding="utf-8")
        print(f"wrote {args.out}")
    else:
        print(text)
    raise SystemExit(0 if summary["valid"] else 1)


if __name__ == "__main__":
    main()
