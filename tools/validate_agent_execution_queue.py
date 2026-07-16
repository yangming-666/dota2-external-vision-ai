from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.next_project_action import LIVE_READINESS_QUEUE_COMMAND


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Validate agent_execution_queue_v1 contents.")
    parser.add_argument("--queue", type=Path, default=Path("docs/agent_execution_queue.json"))
    parser.add_argument("--out", type=Path, default=None)
    return parser.parse_args()


def load_json(path: Path) -> dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path} must contain a JSON object.")
    return data


def issue(severity: str, code: str, message: str, agent_id: str | None = None) -> dict[str, Any]:
    result: dict[str, Any] = {"severity": severity, "code": code, "message": message}
    if agent_id is not None:
        result["agent_id"] = agent_id
    return result


def validate_entry(entry: Any, *, expected_status: str | None = None) -> list[dict[str, Any]]:
    issues: list[dict[str, Any]] = []
    if not isinstance(entry, dict):
        return [issue("error", "invalid_queue_entry", "queue entry must be an object")]
    agent_id = entry.get("agent_id") if isinstance(entry.get("agent_id"), str) else None
    if agent_id is None:
        issues.append(issue("error", "queue_entry_missing_agent", "queue entry must include agent_id"))
    if expected_status is not None and entry.get("action_status") != expected_status:
        issues.append(
            issue(
                "error",
                "queue_entry_wrong_status",
                f"queue entry must have action_status={expected_status}",
                agent_id,
            )
        )
    if not isinstance(entry.get("priority"), int):
        issues.append(
            issue("error", "queue_entry_missing_priority", "queue entry must include integer priority", agent_id)
        )
    if entry.get("action_status") == "ready":
        if not isinstance(entry.get("command"), str) or not entry.get("command", "").strip():
            issues.append(
                issue("error", "ready_entry_missing_command", "ready queue entry must include command", agent_id)
            )
        if entry.get("safe_to_run_with_runner") is not True:
            issues.append(
                issue(
                    "error",
                    "ready_entry_not_runner_safe",
                    "ready queue entries must be safe to run through run_ready_agent",
                    agent_id,
                )
            )
    return issues


def group_by_id(queue: dict[str, Any]) -> dict[str, dict[str, Any]]:
    groups = queue.get("parallel_groups")
    if not isinstance(groups, list):
        return {}
    return {str(group["id"]): group for group in groups if isinstance(group, dict) and isinstance(group.get("id"), str)}


def validate_agent_execution_queue(queue_path: Path) -> dict[str, Any]:
    queue = load_json(queue_path)
    issues: list[dict[str, Any]] = []
    if queue.get("format") != "agent_execution_queue_v1":
        issues.append(issue("error", "invalid_queue_format", "queue format must be agent_execution_queue_v1"))
    if queue.get("valid") is not True:
        issues.append(issue("error", "queue_not_marked_valid", "queue.valid must be true"))

    immediate = queue.get("immediate")
    waiting = queue.get("waiting")
    if not isinstance(immediate, list):
        immediate = []
        issues.append(issue("error", "invalid_immediate_queue", "queue.immediate must be a list"))
    if not isinstance(waiting, list):
        waiting = []
        issues.append(issue("error", "invalid_waiting_queue", "queue.waiting must be a list"))
    for entry in immediate:
        issues.extend(validate_entry(entry, expected_status="ready"))
    for entry in waiting:
        issues.extend(validate_entry(entry, expected_status="waiting"))

    if isinstance(queue.get("ready_count"), int) and queue["ready_count"] != len(immediate):
        issues.append(issue("error", "ready_count_mismatch", "ready_count does not match immediate length"))
    if isinstance(queue.get("waiting_count"), int) and queue["waiting_count"] != len(waiting):
        issues.append(issue("error", "waiting_count_mismatch", "waiting_count does not match waiting length"))
    if isinstance(queue.get("agent_count"), int) and queue["agent_count"] != len(immediate) + len(waiting):
        issues.append(issue("error", "queue_agent_count_mismatch", "agent_count does not match entries"))

    if immediate:
        first = immediate[0] if isinstance(immediate[0], dict) else {}
        default_command = queue.get("recommended_default_command")
        default_matches_first = default_command == first.get("command")
        default_matches_live_wrapper = (
            first.get("live_required") is True and default_command == LIVE_READINESS_QUEUE_COMMAND
        )
        if not default_matches_first and not default_matches_live_wrapper:
            issues.append(
                issue("error", "default_command_mismatch", "default command must match first immediate entry")
            )

    groups = group_by_id(queue)
    for required in ("dependency_prepare", "local_non_live", "live_readiness"):
        if required not in groups:
            issues.append(issue("error", "missing_parallel_group", f"missing parallel group: {required}"))

    dependency_group = groups.get("dependency_prepare", {})
    for entry in dependency_group.get("agents", []) if isinstance(dependency_group.get("agents"), list) else []:
        if isinstance(entry, dict) and entry.get("action_kind") != "prepare_dependencies":
            issues.append(
                issue("error", "dependency_group_wrong_action", "dependency group may only contain dependency actions")
            )
        if isinstance(entry, dict) and entry.get("live_required") is True:
            issues.append(
                issue("error", "dependency_group_live_action", "dependency group cannot contain live actions")
            )

    live_group = groups.get("live_readiness", {})
    for entry in live_group.get("agents", []) if isinstance(live_group.get("agents"), list) else []:
        if isinstance(entry, dict) and entry.get("live_required") is not True:
            issues.append(issue("error", "live_group_non_live_action", "live group may only contain live actions"))
        if isinstance(entry, dict) and entry.get("action_kind") == "prepare_dependencies":
            issues.append(
                issue("error", "live_group_dependency_action", "live group cannot contain dependency actions")
            )
        if isinstance(entry, dict) and entry.get("target") == "check_recording_readiness":
            command = str(entry.get("command") or "")
            required_fragments = [
                "tools/run_live_readiness.py",
                "--launch-window",
                "--auto-configure-out",
                "--execute-recording",
                "--max-reconfigurations",
            ]
            if any(fragment not in command.replace("\\", "/") for fragment in required_fragments):
                issues.append(
                    issue(
                        "error",
                        "live_readiness_missing_auto_configure",
                        "live readiness queue must use auto-configure + wait + recording command",
                        entry.get("agent_id") if isinstance(entry.get("agent_id"), str) else None,
                    )
                )

    error_count = sum(1 for item in issues if item["severity"] == "error")
    warning_count = sum(1 for item in issues if item["severity"] == "warning")
    return {
        "format": "agent_execution_queue_validation_v1",
        "valid": error_count == 0,
        "agent_count": len(immediate) + len(waiting),
        "error_count": error_count,
        "warning_count": warning_count,
        "issues": issues,
    }


def main() -> None:
    args = parse_args()
    summary = validate_agent_execution_queue(args.queue)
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
