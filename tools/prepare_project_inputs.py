from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.export_project_input_plan import export_project_input_plan
from tools.plan_offline_pipeline import PipelinePaths
from tools.run_agent_acceptance import is_safe_acceptance_command, run_command

PREPARE_PROJECT_INPUTS_FORMAT = "project_input_prepare_v1"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Prepare the next safe project input from project_input_plan_v1.")
    parser.add_argument("--execute", action="store_true", help="Execute eligible commands. Default only reports plan.")
    parser.add_argument("--all-ready", action="store_true", help="Continue through eligible inputs until blocked.")
    parser.add_argument(
        "--include-live", action="store_true", help="Allow live Dota-window readiness/recording inputs."
    )
    parser.add_argument(
        "--include-manual", action="store_true", help="Allow commands for inputs marked manual_required."
    )
    parser.add_argument("--config", type=Path, default=Path("config.local.json"))
    parser.add_argument("--recording-readiness", type=Path, default=Path("recording_readiness.json"))
    parser.add_argument("--observations", type=Path, default=Path("observations"))
    parser.add_argument("--dataset", type=Path, default=Path("dataset"))
    parser.add_argument("--ocr-annotations", type=Path, default=Path("ocr_annotations.json"))
    parser.add_argument("--ocr-labels", type=Path, default=Path("ocr_labels.csv"))
    parser.add_argument("--ocr-image", type=Path, default=Path("calibration_screenshot.png"))
    parser.add_argument("--out", type=Path, default=Path("project_input_prepare.json"))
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


def skip_reason(entry: dict[str, Any], *, include_live: bool, include_manual: bool) -> str | None:
    if entry.get("live_required") is True and not include_live:
        return "input requires live Dota 2 window/HUD; pass --include-live to execute it"
    if entry.get("manual_required") is True and not include_manual:
        return "input requires manual labeling/transcription; pass --include-manual to run its helper command"
    return None


def first_command(entry: dict[str, Any]) -> dict[str, Any] | None:
    commands = entry.get("commands")
    if not isinstance(commands, list):
        return None
    for command in commands:
        if isinstance(command, dict) and isinstance(command.get("command"), str):
            return command
    return None


def next_eligible_input(
    input_plan: dict[str, Any], *, include_live: bool, include_manual: bool
) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
    first_skipped: dict[str, Any] | None = None
    unresolved_inputs = {
        str(entry.get("id"))
        for entry in input_plan.get("inputs", [])
        if isinstance(entry, dict) and isinstance(entry.get("id"), str)
    }
    for entry in input_plan.get("inputs", []):
        if not isinstance(entry, dict):
            continue
        dependencies = [value for value in entry.get("depends_on", []) if isinstance(value, str)]
        unresolved_dependencies = [value for value in dependencies if value in unresolved_inputs]
        if unresolved_dependencies:
            if first_skipped is None:
                first_skipped = {
                    "id": entry.get("id"),
                    "owner": entry.get("owner"),
                    "reason": "input dependencies are still unresolved",
                    "unresolved_dependencies": unresolved_dependencies,
                }
            continue
        reason = skip_reason(entry, include_live=include_live, include_manual=include_manual)
        if reason is not None:
            if first_skipped is None:
                first_skipped = {"id": entry.get("id"), "owner": entry.get("owner"), "reason": reason}
            continue
        if first_command(entry) is not None:
            return entry, first_skipped
    return None, first_skipped


def command_result(entry: dict[str, Any], command_entry: dict[str, Any], *, execute: bool) -> dict[str, Any]:
    command = str(command_entry.get("command", ""))
    safe = is_safe_acceptance_command(command)
    result: dict[str, Any] = {
        "input_id": entry.get("id"),
        "owner": entry.get("owner"),
        "step_id": command_entry.get("step_id"),
        "command": command,
        "safe_to_execute": safe,
        "status": "planned",
    }
    if execute:
        if not safe:
            result["status"] = "unsafe"
            result["exit_code"] = None
        else:
            run = run_command(command, ROOT)
            result.update(run)
            result["status"] = "passed" if run["exit_code"] == 0 else "failed"
    return result


def prepare_project_inputs(
    paths: PipelinePaths,
    *,
    execute: bool = False,
    all_ready: bool = False,
    include_live: bool = False,
    include_manual: bool = False,
    planner: Callable[[PipelinePaths], dict[str, Any]] = export_project_input_plan,
    executor: Callable[[dict[str, Any], dict[str, Any]], dict[str, Any]] | None = None,
) -> dict[str, Any]:
    initial_plan = planner(paths)
    executions: list[dict[str, Any]] = []

    while True:
        current_plan = planner(paths)
        entry, skipped = next_eligible_input(current_plan, include_live=include_live, include_manual=include_manual)
        if entry is None:
            skipped_input = skipped
            break
        command_entry = first_command(entry)
        if command_entry is None:
            skipped_input = skipped
            break
        if executor is None:
            result = command_result(entry, command_entry, execute=execute)
        else:
            result = executor(entry, command_entry)
        executions.append(result)
        if not execute or result.get("status") != "passed" or not all_ready:
            skipped_input = skipped
            break

    final_plan = planner(paths)
    next_entry, final_skipped = next_eligible_input(
        final_plan, include_live=include_live, include_manual=include_manual
    )
    next_command = first_command(next_entry) if next_entry is not None else None
    failed = [item for item in executions if item.get("status") in {"failed", "unsafe"}]
    return {
        "format": PREPARE_PROJECT_INPUTS_FORMAT,
        "execute": execute,
        "all_ready": all_ready,
        "include_live": include_live,
        "include_manual": include_manual,
        "valid": not failed,
        "initial_input_count": initial_plan.get("input_count", 0),
        "final_input_count": final_plan.get("input_count", 0),
        "next_input": {"id": next_entry.get("id"), "owner": next_entry.get("owner")} if next_entry else None,
        "next_command": next_command,
        "skipped_input": final_skipped or skipped_input,
        "executions": executions,
    }


def main() -> None:
    args = parse_args()
    summary = prepare_project_inputs(
        paths_from_args(args),
        execute=args.execute,
        all_ready=args.all_ready,
        include_live=args.include_live,
        include_manual=args.include_manual,
    )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {args.out}")
    raise SystemExit(0 if summary["valid"] else 1)


if __name__ == "__main__":
    main()
