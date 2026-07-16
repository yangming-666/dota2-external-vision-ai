from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

PROBE_RUN_VALIDATION_FORMAT = "live_readiness_probe_run_validation_v1"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Validate bounded live readiness probe diagnostics.")
    parser.add_argument("--run", type=Path, default=Path("live_readiness_probe_run.json"))
    parser.add_argument("--live-readiness-status", type=Path, default=Path("live_readiness_status.json"))
    parser.add_argument("--out", type=Path, default=None)
    return parser.parse_args()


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


def timeout_value(command: str) -> float | None:
    match = re.search(r"--timeout\s+([0-9]+(?:\.[0-9]+)?)", command)
    return float(match.group(1)) if match else None


def validate_live_readiness_probe_run(
    *,
    run_path: Path = Path("live_readiness_probe_run.json"),
    live_readiness_status_path: Path = Path("live_readiness_status.json"),
) -> dict[str, Any]:
    issues: list[dict[str, Any]] = []
    if not run_path.exists():
        issues.append(issue("missing_live_readiness_probe_run", f"{run_path} does not exist."))
        run: dict[str, Any] = {}
    else:
        run = load_json(run_path)

    if run.get("format") != "agent_execution_queue_run_v1":
        issues.append(issue("invalid_probe_run_format", "probe run must use agent_execution_queue_run_v1."))
    if run.get("group") != "live_readiness":
        issues.append(issue("invalid_probe_run_group", "probe run group must be live_readiness."))
    if run.get("execute") is not True:
        issues.append(issue("probe_run_not_executed", "probe run must be executed."))
    if run.get("live_probe") is not True:
        issues.append(issue("probe_run_not_marked_probe", "probe run must be marked live_probe=true."))
    if run.get("valid") is not True:
        issues.append(issue("probe_run_not_valid", "probe run should be valid when diagnostics were produced."))
    timeout = run.get("live_timeout_override_seconds")
    if not isinstance(timeout, (int, float)) or timeout <= 0:
        issues.append(issue("probe_timeout_missing", "probe run must include a positive live timeout override."))

    results = run.get("results")
    if not isinstance(results, list) or len(results) != 1:
        issues.append(issue("probe_result_count_mismatch", "probe run must contain exactly one live readiness result."))
        entry: dict[str, Any] = {}
    else:
        entry = results[0] if isinstance(results[0], dict) else {}
    if entry.get("agent_id") != "A8":
        issues.append(issue("probe_agent_mismatch", "live readiness probe must be owned by A8.", "A8", entry.get("agent_id")))
    if entry.get("action_kind") != "run_pipeline_step":
        issues.append(issue("probe_action_kind_mismatch", "probe action must run a pipeline step."))
    if entry.get("target") != "check_recording_readiness":
        issues.append(issue("probe_target_mismatch", "probe target must be check_recording_readiness."))
    if entry.get("valid") is not True:
        issues.append(issue("probe_entry_not_valid", "probe result entry must be valid."))

    result = entry.get("result") if isinstance(entry, dict) else None
    if not isinstance(result, dict):
        issues.append(issue("probe_missing_nested_result", "probe result must include nested command result."))
        result = {}
    command = result.get("command")
    if not isinstance(command, str):
        issues.append(issue("probe_missing_command", "probe command must be recorded."))
        command = ""
    if "tools/auto_configure_readiness.py" not in command.replace("\\", "/"):
        issues.append(issue("probe_command_not_auto_configure", "probe must run auto_configure_readiness."))
    if "--execute-recording" in command:
        issues.append(issue("probe_command_records_observations", "probe command must not execute observation recording."))
    command_timeout = timeout_value(command)
    if command_timeout is None or command_timeout <= 0:
        issues.append(issue("probe_command_timeout_missing", "probe command must use a positive timeout."))
    if isinstance(timeout, (int, float)) and command_timeout is not None and abs(float(timeout) - command_timeout) > 0.001:
        issues.append(issue("probe_timeout_mismatch", "run timeout and command timeout must match.", timeout, command_timeout))
    if result.get("exit_code") in {2, 3}:
        if result.get("diagnostic_result") is not True or result.get("status") != "waiting":
            issues.append(issue("probe_not_ready_not_diagnostic", "not-ready probe exit must be normalized as waiting diagnostics."))
    elif result.get("exit_code") == 0:
        if result.get("status") not in {"passed", "waiting"}:
            issues.append(issue("probe_ready_status_invalid", "ready probe must have a passed or waiting status."))
    else:
        issues.append(issue("probe_unexpected_exit_code", "probe exit code must be 0, 2, or 3.", [0, 2, 3], result.get("exit_code")))

    if live_readiness_status_path.exists():
        status = load_json(live_readiness_status_path)
        if status.get("format") != "live_readiness_status_v1":
            issues.append(issue("invalid_live_readiness_status_format", "live readiness status has invalid format."))
        if result.get("exit_code") in {2, 3} and status.get("ready") is True:
            issues.append(issue("probe_waiting_but_status_ready", "waiting probe contradicts ready live status."))

    error_count = len(issues)
    return {
        "format": PROBE_RUN_VALIDATION_FORMAT,
        "valid": error_count == 0,
        "source_live_readiness_probe_run": run_path.as_posix(),
        "source_live_readiness_status": live_readiness_status_path.as_posix(),
        "error_count": error_count,
        "warning_count": 0,
        "issues": issues,
    }


def main() -> None:
    args = parse_args()
    summary = validate_live_readiness_probe_run(
        run_path=args.run,
        live_readiness_status_path=args.live_readiness_status,
    )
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
