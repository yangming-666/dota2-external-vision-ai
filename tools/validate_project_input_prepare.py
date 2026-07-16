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
from tools.prepare_project_inputs import PREPARE_PROJECT_INPUTS_FORMAT, prepare_project_inputs
from tools.run_agent_acceptance import is_safe_acceptance_command

PROJECT_INPUT_PREPARE_VALIDATION_FORMAT = "project_input_prepare_validation_v1"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Validate project_input_prepare_v1 against current project inputs.")
    parser.add_argument("--prepare", type=Path, default=Path("project_input_prepare.json"))
    parser.add_argument("--config", type=Path, default=Path("config.local.json"))
    parser.add_argument("--recording-readiness", type=Path, default=Path("recording_readiness.json"))
    parser.add_argument("--observations", type=Path, default=Path("observations"))
    parser.add_argument("--dataset", type=Path, default=Path("dataset"))
    parser.add_argument("--ocr-annotations", type=Path, default=Path("ocr_annotations.json"))
    parser.add_argument("--ocr-labels", type=Path, default=Path("ocr_labels.csv"))
    parser.add_argument("--ocr-image", type=Path, default=Path("calibration_screenshot.png"))
    parser.add_argument("--out", type=Path, default=None)
    return parser.parse_args()


def paths_from_args(args: argparse.Namespace) -> PipelinePaths:
    return PipelinePaths(
        config=args.config,
        recording_readiness=args.recording_readiness,
        observations_dir=args.observations,
        dataset_dir=args.dataset,
        ocr_annotations=args.ocr_annotations,
        ocr_labels=args.ocr_labels,
        ocr_image=args.ocr_image,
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


def validate_project_input_prepare(
    prepare_path: Path = Path("project_input_prepare.json"),
    pipeline_paths: PipelinePaths | None = None,
) -> dict[str, Any]:
    issues: list[dict[str, Any]] = []
    paths = pipeline_paths or PipelinePaths()
    if not prepare_path.exists():
        issues.append(issue("missing_project_input_prepare", f"{prepare_path} does not exist."))
        actual: dict[str, Any] = {}
    else:
        actual = load_json(prepare_path)

    expected = prepare_project_inputs(paths)
    if actual.get("format") != PREPARE_PROJECT_INPUTS_FORMAT:
        issues.append(issue("invalid_format", f"project input prepare format must be {PREPARE_PROJECT_INPUTS_FORMAT}."))
    for field in (
        "execute",
        "all_ready",
        "include_live",
        "include_manual",
        "valid",
        "initial_input_count",
        "final_input_count",
        "next_input",
        "next_command",
        "skipped_input",
        "executions",
    ):
        if actual.get(field) != expected.get(field):
            issues.append(
                issue(
                    f"project_input_prepare_{field}_mismatch",
                    f"project input prepare {field} does not match the current generated prepare plan.",
                    expected.get(field),
                    actual.get(field),
                )
            )

    if actual.get("execute") is not False:
        issues.append(issue("project_input_prepare_must_be_plan_only", "contracted prepare artifact must be plan-only."))
    executions = actual.get("executions")
    if isinstance(executions, list):
        for execution in executions:
            if not isinstance(execution, dict):
                issues.append(issue("project_input_prepare_invalid_execution", "executions must be objects."))
                continue
            command = execution.get("command")
            if isinstance(command, str) and not is_safe_acceptance_command(command):
                issues.append(issue("project_input_prepare_unsafe_command", f"unsafe command: {command}"))
    else:
        issues.append(issue("project_input_prepare_executions_not_list", "executions must be a list."))

    skipped = actual.get("skipped_input")
    if actual.get("next_input") is None and skipped is None and actual.get("final_input_count", 0) > 0:
        issues.append(
            issue(
                "project_input_prepare_missing_skip_reason",
                "prepare plan with unresolved inputs must explain the skipped input.",
            )
        )

    error_count = len(issues)
    return {
        "format": PROJECT_INPUT_PREPARE_VALIDATION_FORMAT,
        "valid": error_count == 0,
        "source_project_input_prepare": prepare_path.as_posix(),
        "error_count": error_count,
        "warning_count": 0,
        "issues": issues,
    }


def main() -> None:
    args = parse_args()
    summary = validate_project_input_prepare(args.prepare, paths_from_args(args))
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
