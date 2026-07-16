from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.run_agent_acceptance import build_agent_acceptance

ACCEPTANCE_RUN_VALIDATION_FORMAT = "agent_acceptance_run_validation_v1"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Validate the latest executed agent acceptance queue result.")
    parser.add_argument("--run", type=Path, default=Path("agent_acceptance_validation_run.json"))
    parser.add_argument("--work-packages", type=Path, default=Path("work_packages.json"))
    parser.add_argument("--out", type=Path, default=None)
    return parser.parse_args()


def load_json(path: Path) -> dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path} must contain a JSON object.")
    return data


def issue(severity: str, code: str, message: str, agent_id: str | None = None) -> dict[str, Any]:
    item: dict[str, Any] = {"severity": severity, "code": code, "message": message}
    if agent_id is not None:
        item["agent_id"] = agent_id
    return item


def expected_commands_by_agent(work_packages_path: Path) -> dict[str, list[str]]:
    plan = build_agent_acceptance(work_packages_path, execute=False)
    grouped: dict[str, list[str]] = {}
    for item in plan.get("results", []):
        if not isinstance(item, dict):
            continue
        agent_id = item.get("agent_id")
        command = item.get("command")
        if isinstance(agent_id, str) and isinstance(command, str):
            grouped.setdefault(agent_id, []).append(command)
    return grouped


def executed_commands(entry: dict[str, Any]) -> list[dict[str, Any]]:
    result = entry.get("result")
    if not isinstance(result, dict):
        return []
    commands = result.get("results")
    if not isinstance(commands, list):
        return []
    return [command for command in commands if isinstance(command, dict)]


def validate_agent_acceptance_run(run_path: Path, work_packages_path: Path) -> dict[str, Any]:
    expected = expected_commands_by_agent(work_packages_path)
    expected_agents = set(expected)
    issues: list[dict[str, Any]] = []

    if not run_path.exists():
        issues.append(issue("error", "missing_acceptance_run", f"{run_path} does not exist."))
        return {
            "format": ACCEPTANCE_RUN_VALIDATION_FORMAT,
            "valid": False,
            "source_run": run_path.as_posix(),
            "source_work_packages": work_packages_path.as_posix(),
            "expected_agent_count": len(expected_agents),
            "covered_agent_count": 0,
            "expected_command_count": sum(len(commands) for commands in expected.values()),
            "passed_command_count": 0,
            "error_count": 1,
            "warning_count": 0,
            "issues": issues,
        }

    run = load_json(run_path)
    if run.get("format") != "agent_execution_queue_run_v1":
        issues.append(issue("error", "invalid_run_format", "run format must be agent_execution_queue_run_v1."))
    if run.get("group") != "acceptance_validation":
        issues.append(issue("error", "invalid_run_group", "run group must be acceptance_validation."))
    if run.get("execute") is not True:
        issues.append(issue("error", "run_not_executed", "acceptance validation run must be executed, not planned."))
    if run.get("valid") is not True:
        issues.append(issue("error", "run_not_valid", "acceptance validation run is not marked valid."))

    results = run.get("results")
    if not isinstance(results, list):
        results = []
        issues.append(issue("error", "missing_results", "acceptance validation run must contain results."))

    entries_by_agent: dict[str, dict[str, Any]] = {}
    for entry in results:
        if not isinstance(entry, dict):
            continue
        agent_id = entry.get("agent_id")
        if not isinstance(agent_id, str):
            issues.append(issue("error", "missing_agent_id", "result entry is missing agent_id."))
            continue
        if agent_id in entries_by_agent:
            issues.append(issue("error", "duplicate_agent_result", "agent has duplicate run results.", agent_id))
        entries_by_agent[agent_id] = entry

    covered_agents = set(entries_by_agent)
    for agent_id in sorted(expected_agents - covered_agents):
        issues.append(issue("error", "missing_agent_result", "agent acceptance result is missing.", agent_id))
    for agent_id in sorted(covered_agents - expected_agents):
        issues.append(issue("error", "unexpected_agent_result", "agent is not present in work_packages.", agent_id))

    passed_command_count = 0
    for agent_id in sorted(expected_agents & covered_agents):
        entry = entries_by_agent[agent_id]
        if entry.get("valid") is not True:
            issues.append(issue("error", "agent_run_not_valid", "agent acceptance result is not valid.", agent_id))
        result = entry.get("result")
        if not isinstance(result, dict) or result.get("valid") is not True:
            issues.append(issue("error", "agent_acceptance_plan_not_valid", "nested acceptance plan failed.", agent_id))
        actual_commands = executed_commands(entry)
        actual_by_command = {str(command.get("command")): command for command in actual_commands}
        expected_agent_commands = expected[agent_id]
        if len(actual_commands) != len(expected_agent_commands):
            issues.append(
                issue(
                    "error",
                    "agent_command_count_mismatch",
                    f"expected {len(expected_agent_commands)} commands, got {len(actual_commands)}.",
                    agent_id,
                )
            )
        for command in expected_agent_commands:
            actual = actual_by_command.get(command)
            if actual is None:
                issues.append(issue("error", "missing_command_result", f"missing command result: {command}", agent_id))
                continue
            if actual.get("safe_to_execute") is not True:
                issues.append(issue("error", "unsafe_command_result", f"command was not safe: {command}", agent_id))
            if actual.get("status") != "passed":
                issues.append(issue("error", "command_not_passed", f"command did not pass: {command}", agent_id))
            if actual.get("exit_code") != 0:
                issues.append(issue("error", "command_nonzero_exit", f"command exit was nonzero: {command}", agent_id))
            if (
                actual.get("safe_to_execute") is True
                and actual.get("status") == "passed"
                and actual.get("exit_code") == 0
            ):
                passed_command_count += 1

    error_count = sum(1 for item in issues if item.get("severity") == "error")
    warning_count = sum(1 for item in issues if item.get("severity") == "warning")
    return {
        "format": ACCEPTANCE_RUN_VALIDATION_FORMAT,
        "valid": error_count == 0,
        "source_run": run_path.as_posix(),
        "source_work_packages": work_packages_path.as_posix(),
        "expected_agent_count": len(expected_agents),
        "covered_agent_count": len(expected_agents & covered_agents),
        "expected_command_count": sum(len(commands) for commands in expected.values()),
        "passed_command_count": passed_command_count,
        "error_count": error_count,
        "warning_count": warning_count,
        "issues": issues,
    }


def main() -> None:
    args = parse_args()
    summary = validate_agent_acceptance_run(args.run, args.work_packages)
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
