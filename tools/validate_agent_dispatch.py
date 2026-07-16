from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

VALIDATION_FORMAT = "agent_dispatch_validation_v1"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Validate agent_dispatch_board_v1 contents.")
    parser.add_argument("--dispatch", type=Path, default=Path("docs/agent_dispatch.json"))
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


def non_empty_string(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def validate_agent_entry(agent: dict[str, Any]) -> list[dict[str, Any]]:
    agent_id = agent.get("id") if isinstance(agent.get("id"), str) else None
    issues: list[dict[str, Any]] = []
    if agent_id is None:
        return [issue("error", "dispatch_agent_without_id", "dispatch agent must include id")]
    if not non_empty_string(agent.get("name")):
        issues.append(issue("error", "dispatch_agent_without_name", "dispatch agent must include name", agent_id))
    if agent.get("dispatch_status") not in {
        "ready",
        "waiting",
        "blocked",
        "pipeline_done",
        "needs_acceptance_review",
    }:
        issues.append(
            issue(
                "error",
                "dispatch_agent_invalid_status",
                "dispatch_status must be one of the known dispatch states",
                agent_id,
            )
        )
    if not non_empty_string(agent.get("briefing_path")):
        issues.append(
            issue("error", "dispatch_agent_missing_briefing_path", "dispatch agent must include briefing_path", agent_id)
        )
    if not isinstance(agent.get("pipeline_counts"), dict):
        issues.append(
            issue("error", "dispatch_agent_missing_pipeline_counts", "dispatch agent must include pipeline_counts", agent_id)
        )
    ready_steps = agent.get("ready_pipeline_steps")
    if not isinstance(ready_steps, list):
        issues.append(
            issue("error", "dispatch_agent_missing_ready_steps", "dispatch agent must include ready_pipeline_steps", agent_id)
        )
        ready_steps = []
    if agent.get("dispatch_status") == "ready" and not ready_steps:
        issues.append(
            issue("error", "dispatch_ready_without_steps", "ready agents must include ready_pipeline_steps", agent_id)
        )
    acceptance = agent.get("acceptance")
    if not isinstance(acceptance, dict):
        issues.append(issue("error", "dispatch_agent_missing_acceptance", "dispatch agent must include acceptance", agent_id))
    else:
        command_count = acceptance.get("command_count")
        safe_count = acceptance.get("safe_command_count")
        commands = acceptance.get("commands")
        if not isinstance(commands, list):
            commands = []
            issues.append(
                issue("error", "dispatch_acceptance_missing_commands", "acceptance must include commands", agent_id)
            )
        if command_count != len(commands):
            issues.append(
                issue(
                    "error",
                    "dispatch_acceptance_command_count_mismatch",
                    "acceptance.command_count must match commands length",
                    agent_id,
                )
            )
        if safe_count != sum(1 for command in commands if isinstance(command, dict) and command.get("safe_to_execute") is True):
            issues.append(
                issue(
                    "error",
                    "dispatch_acceptance_safe_count_mismatch",
                    "acceptance.safe_command_count must match safe commands",
                    agent_id,
                )
            )
        if safe_count != command_count:
            issues.append(
                issue(
                    "error",
                    "dispatch_acceptance_has_unsafe_commands",
                    "all dispatch acceptance commands must be safe",
                    agent_id,
                )
            )
    return issues


def validate_agent_dispatch(dispatch_path: Path) -> dict[str, Any]:
    issues: list[dict[str, Any]] = []
    if not dispatch_path.exists():
        issues.append(issue("error", "missing_agent_dispatch", f"{dispatch_path} does not exist."))
        return {
            "format": VALIDATION_FORMAT,
            "valid": False,
            "source_dispatch": dispatch_path.as_posix(),
            "agent_count": 0,
            "error_count": 1,
            "warning_count": 0,
            "issues": issues,
        }
    dispatch = load_json(dispatch_path)
    if dispatch.get("format") != "agent_dispatch_board_v1":
        issues.append(issue("error", "invalid_dispatch_format", "dispatch format must be agent_dispatch_board_v1"))
    agents = dispatch.get("agents")
    if not isinstance(agents, list):
        agents = []
        issues.append(issue("error", "invalid_dispatch_agents", "dispatch agents must be a list"))
    if isinstance(dispatch.get("agent_count"), int) and dispatch["agent_count"] != len(agents):
        issues.append(issue("error", "dispatch_agent_count_mismatch", "agent_count must match agents length"))

    seen: set[str] = set()
    for agent in agents:
        if not isinstance(agent, dict):
            issues.append(issue("error", "invalid_dispatch_agent", "dispatch agent entry must be an object"))
            continue
        agent_id = agent.get("id") if isinstance(agent.get("id"), str) else None
        if agent_id in seen:
            issues.append(issue("error", "duplicate_dispatch_agent", f"duplicate dispatch agent: {agent_id}", agent_id))
        elif agent_id is not None:
            seen.add(agent_id)
        issues.extend(validate_agent_entry(agent))

    ready_agents = sorted(agent.get("id") for agent in agents if isinstance(agent, dict) and agent.get("dispatch_status") == "ready")
    if dispatch.get("next_ready_agents") != ready_agents:
        issues.append(
            issue("error", "next_ready_agents_mismatch", "next_ready_agents must match agents with dispatch_status=ready")
        )
    status_counts = dispatch.get("status_counts")
    if not isinstance(status_counts, dict):
        issues.append(issue("error", "missing_status_counts", "dispatch must include status_counts"))
    else:
        expected_counts = {
            status: sum(1 for agent in agents if isinstance(agent, dict) and agent.get("dispatch_status") == status)
            for status in sorted({str(agent.get("dispatch_status")) for agent in agents if isinstance(agent, dict)})
        }
        if status_counts != expected_counts:
            issues.append(issue("error", "status_counts_mismatch", "status_counts must match agent dispatch statuses"))

    error_count = sum(1 for item in issues if item.get("severity") == "error")
    warning_count = sum(1 for item in issues if item.get("severity") == "warning")
    return {
        "format": VALIDATION_FORMAT,
        "valid": error_count == 0,
        "source_dispatch": dispatch_path.as_posix(),
        "agent_count": len(agents),
        "error_count": error_count,
        "warning_count": warning_count,
        "issues": issues,
    }


def main() -> None:
    args = parse_args()
    summary = validate_agent_dispatch(args.dispatch)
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
