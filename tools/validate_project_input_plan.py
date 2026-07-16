from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.export_project_input_plan import INPUT_PLAN_FORMAT
from tools.run_agent_acceptance import is_safe_acceptance_command


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Validate project_input_plan_v1 execution contract.")
    parser.add_argument("--project-input-plan", type=Path, default=Path("docs/project_input_plan.json"))
    parser.add_argument("--out", type=Path, default=None)
    return parser.parse_args()


def load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def issue(severity: str, code: str, message: str, **extra: Any) -> dict[str, Any]:
    result = {"severity": severity, "code": code, "message": message}
    result.update(extra)
    return result


def command_values(entry: dict[str, Any]) -> list[str]:
    commands = entry.get("commands")
    if not isinstance(commands, list):
        return []
    return [
        str(command.get("command"))
        for command in commands
        if isinstance(command, dict) and isinstance(command.get("command"), str)
    ]


def input_ids(summary: dict[str, Any]) -> set[str]:
    return {
        str(entry.get("id"))
        for entry in summary.get("inputs", [])
        if isinstance(entry, dict) and isinstance(entry.get("id"), str)
    }


def find_entry(summary: dict[str, Any], input_id: str) -> dict[str, Any] | None:
    for entry in summary.get("inputs", []):
        if isinstance(entry, dict) and entry.get("id") == input_id:
            return entry
    return None


def validate_project_input_plan(path: Path) -> dict[str, Any]:
    issues: list[dict[str, Any]] = []
    if not path.is_file():
        issues.append(issue("error", "missing_project_input_plan", f"missing project input plan: {path}"))
        return {
            "format": "project_input_plan_validation_v1",
            "valid": False,
            "error_count": 1,
            "warning_count": 0,
            "issues": issues,
        }

    summary = load_json(path)
    if summary.get("format") != INPUT_PLAN_FORMAT:
        issues.append(
            issue(
                "error",
                "invalid_project_input_plan_format",
                f"expected {INPUT_PLAN_FORMAT}, got {summary.get('format')}",
            )
        )
    if summary.get("valid") is not True:
        issues.append(issue("error", "project_input_plan_not_valid", "project input plan valid flag is not true"))

    ids = input_ids(summary)
    if len(ids) != len([entry for entry in summary.get("inputs", []) if isinstance(entry, dict)]):
        issues.append(issue("error", "duplicate_or_invalid_input_id", "input ids must be unique strings"))

    for entry in summary.get("inputs", []):
        if not isinstance(entry, dict):
            issues.append(issue("error", "invalid_input_entry", "input entries must be objects"))
            continue
        input_id = entry.get("id")
        if not isinstance(input_id, str) or not input_id:
            issues.append(issue("error", "invalid_input_id", "input id must be a non-empty string"))
            continue
        if not isinstance(entry.get("owner"), str) or not entry.get("owner"):
            issues.append(
                issue("error", "invalid_input_owner", "input owner must be a non-empty string", input_id=input_id)
            )
        for field in ("live_required", "manual_required"):
            if not isinstance(entry.get(field), bool):
                issues.append(issue("error", "invalid_input_gate", f"{field} must be boolean", input_id=input_id))
        dependencies = entry.get("depends_on", [])
        if not isinstance(dependencies, list) or any(not isinstance(value, str) for value in dependencies):
            issues.append(
                issue("error", "invalid_input_dependencies", "depends_on must be a list of strings", input_id=input_id)
            )
        for command in command_values(entry):
            if not is_safe_acceptance_command(command):
                issues.append(
                    issue("error", "unsafe_project_input_command", f"unsafe command: {command}", input_id=input_id)
                )

    next_action = summary.get("next_action")
    if isinstance(next_action, dict) and next_action.get("kind") == "none":
        pass
    elif not isinstance(next_action, dict) or not isinstance(next_action.get("id"), str):
        issues.append(issue("error", "invalid_next_action", "next_action must be an input object or kind=none"))
    else:
        next_id = str(next_action["id"])
        next_entry = find_entry(summary, next_id)
        if next_entry is None:
            issues.append(
                issue("error", "next_action_not_in_inputs", "next_action id is not present in inputs", input_id=next_id)
            )
        else:
            unresolved_dependencies = [
                value for value in next_entry.get("depends_on", []) if isinstance(value, str) and value in ids
            ]
            if unresolved_dependencies:
                issues.append(
                    issue(
                        "error",
                        "next_action_has_unresolved_dependencies",
                        "next_action must not depend on another currently missing input",
                        input_id=next_id,
                        unresolved_dependencies=unresolved_dependencies,
                    )
                )

    readiness = find_entry(summary, "recording_readiness")
    if readiness is not None:
        commands = command_values(readiness)
        joined_commands = "\n".join(commands)
        required_flags = [
            "tools/refresh_live_status.py",
            "tools/ensure_dota2_window.py",
            "--execute",
            "tools/run_live_readiness.py",
            "--launch-window",
            "--auto-configure-out",
            "--execute-recording",
            "--max-reconfigurations",
            "--live-probe",
        ]
        missing_flags = [flag for flag in required_flags if flag not in joined_commands]
        if missing_flags:
            issues.append(
                issue(
                    "error",
                    "recording_readiness_not_auto_configuring",
                    "recording_readiness commands must include status refresh, auto-configure, bounded probe, and recording after HUD readiness",
                    missing_flags=missing_flags,
                )
            )
        if readiness.get("live_required") is not True or readiness.get("manual_required") is not False:
            issues.append(
                issue(
                    "error",
                    "recording_readiness_gate_mismatch",
                    "recording_readiness must be live-required and non-manual",
                )
            )

    error_count = sum(1 for item in issues if item["severity"] == "error")
    warning_count = sum(1 for item in issues if item["severity"] == "warning")
    return {
        "format": "project_input_plan_validation_v1",
        "valid": error_count == 0,
        "error_count": error_count,
        "warning_count": warning_count,
        "issues": issues,
    }


def main() -> None:
    args = parse_args()
    summary = validate_project_input_plan(args.project_input_plan)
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
