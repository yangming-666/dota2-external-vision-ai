from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Validate agent_runbook_v1 contents.")
    parser.add_argument("--runbook", type=Path, default=Path("docs/agent_runbook.json"))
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


def non_empty_string(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def resolve_briefing_path(runbook_path: Path, path_value: str) -> Path:
    path = Path(path_value)
    if path.is_absolute():
        return path
    local = runbook_path.parent / path
    if local.exists():
        return local
    return runbook_path.parent.parent / path


def expected_selected_tools_from_briefing(briefing_path: Path) -> list[dict[str, Any]] | None:
    if not briefing_path.exists():
        return None
    briefing = load_json(briefing_path)
    decisions = briefing.get("tool_selection_decisions")
    if not isinstance(decisions, list):
        return None
    return [
        {
            "subsystem_id": decision.get("subsystem_id"),
            "selected_tool": decision.get("selected_tool"),
            "adoption_status": decision.get("adoption_gate", {}).get("status")
            if isinstance(decision.get("adoption_gate"), dict)
            else None,
            "score_margin": decision.get("score_margin"),
        }
        for decision in decisions
        if isinstance(decision, dict)
    ]


def validate_action(action: Any, agent_id: str) -> list[dict[str, Any]]:
    issues: list[dict[str, Any]] = []
    if not isinstance(action, dict):
        return [issue("error", "missing_recommended_action", "agent must include recommended_action", agent_id)]
    kind = action.get("kind")
    status = action.get("status")
    if not non_empty_string(kind):
        issues.append(issue("error", "runbook_action_without_kind", "recommended_action.kind is required", agent_id))
    if status not in {"ready", "waiting"}:
        issues.append(
            issue(
                "error", "runbook_action_invalid_status", "recommended_action.status must be ready or waiting", agent_id
            )
        )
    if kind == "run_pipeline_step":
        if status != "ready":
            issues.append(
                issue("error", "pipeline_action_not_ready", "run_pipeline_step actions must be ready", agent_id)
            )
        if not non_empty_string(action.get("id")) or not non_empty_string(action.get("command")):
            issues.append(
                issue(
                    "error",
                    "pipeline_action_missing_command",
                    "run_pipeline_step actions must include id and command",
                    agent_id,
                )
            )
    elif kind == "prepare_dependencies":
        if status != "ready":
            issues.append(
                issue("error", "dependency_action_not_ready", "prepare_dependencies actions must be ready", agent_id)
            )
        if not non_empty_string(action.get("agent_id")) or not non_empty_string(action.get("command")):
            issues.append(
                issue(
                    "error",
                    "dependency_action_missing_command",
                    "prepare_dependencies actions must include agent_id and command",
                    agent_id,
                )
            )
        if action.get("install_command") is not None and not isinstance(action.get("install_command"), str):
            issues.append(
                issue(
                    "error",
                    "dependency_action_invalid_install_command",
                    "install_command must be a string when present",
                    agent_id,
                )
            )
    elif kind == "wait_for_or_prepare_input":
        if status != "waiting":
            issues.append(
                issue(
                    "error", "input_action_not_waiting", "wait_for_or_prepare_input actions must be waiting", agent_id
                )
            )
        if not non_empty_string(action.get("input_id")):
            issues.append(
                issue(
                    "error",
                    "input_action_missing_input_id",
                    "wait_for_or_prepare_input actions must include input_id",
                    agent_id,
                )
            )
        if not isinstance(action.get("wave"), int):
            issues.append(
                issue(
                    "error",
                    "input_action_missing_wave",
                    "wait_for_or_prepare_input actions must include wave",
                    agent_id,
                )
            )
    elif kind == "blocked":
        if not isinstance(action.get("blocker"), dict):
            issues.append(
                issue("error", "blocked_action_missing_blocker", "blocked actions must include blocker", agent_id)
            )
    elif kind == "acceptance_or_idle":
        if action.get("command") is not None and not isinstance(action.get("command"), str):
            issues.append(
                issue("error", "acceptance_action_invalid_command", "acceptance command must be a string", agent_id)
            )
    elif non_empty_string(kind):
        issues.append(issue("error", "unknown_runbook_action", f"unknown runbook action: {kind}", agent_id))
    return issues


def validate_agent_runbook(runbook_path: Path) -> dict[str, Any]:
    runbook = load_json(runbook_path)
    issues: list[dict[str, Any]] = []
    if runbook.get("format") != "agent_runbook_v1":
        issues.append(issue("error", "invalid_runbook_format", "runbook format must be agent_runbook_v1"))
    if runbook.get("valid") is not True:
        issues.append(issue("error", "runbook_not_marked_valid", "runbook.valid must be true"))
    agents = runbook.get("agents")
    if not isinstance(agents, list):
        agents = []
        issues.append(issue("error", "invalid_runbook_agents", "runbook agents must be a list"))
    if isinstance(runbook.get("agent_count"), int) and runbook["agent_count"] != len(agents):
        issues.append(issue("error", "agent_count_mismatch", "agent_count does not match agents length"))

    ready_agents = {agent for agent in runbook.get("ready_agents", []) if isinstance(agent, str)}
    waiting_agents = {agent for agent in runbook.get("waiting_agents", []) if isinstance(agent, str)}
    seen_agents: set[str] = set()
    for agent in agents:
        if not isinstance(agent, dict):
            issues.append(issue("error", "invalid_runbook_agent", "agent entry must be an object"))
            continue
        agent_id = agent.get("id") if isinstance(agent.get("id"), str) else None
        if agent_id is None:
            issues.append(issue("error", "runbook_agent_without_id", "agent entry must include id"))
            continue
        if agent_id in seen_agents:
            issues.append(issue("error", "duplicate_runbook_agent", f"duplicate runbook agent: {agent_id}", agent_id))
        seen_agents.add(agent_id)
        if agent_id in ready_agents and agent_id in waiting_agents:
            issues.append(
                issue("error", "runbook_agent_ready_and_waiting", "agent cannot be both ready and waiting", agent_id)
            )
        briefing_path_value = agent.get("briefing_path")
        briefing_path: Path | None = None
        if not non_empty_string(briefing_path_value):
            issues.append(
                issue("error", "runbook_agent_missing_briefing", "agent must include briefing_path", agent_id)
            )
        else:
            briefing_path = resolve_briefing_path(runbook_path, str(briefing_path_value))
        if not isinstance(agent.get("execution_unit_count"), int):
            issues.append(
                issue(
                    "error",
                    "runbook_agent_missing_execution_count",
                    "agent must include execution_unit_count",
                    agent_id,
                )
            )
        if not isinstance(agent.get("next_execution_units"), list):
            issues.append(
                issue(
                    "error",
                    "runbook_agent_missing_execution_units",
                    "agent must include next_execution_units",
                    agent_id,
                )
            )
        if not isinstance(agent.get("tool_selection_decision_count"), int):
            issues.append(
                issue(
                    "error",
                    "runbook_agent_missing_tool_decision_count",
                    "agent must include tool_selection_decision_count",
                    agent_id,
                )
            )
        selected_tools = agent.get("selected_tools")
        if not isinstance(selected_tools, list):
            issues.append(
                issue(
                    "error",
                    "runbook_agent_missing_selected_tools",
                    "agent must include selected_tools",
                    agent_id,
                )
            )
        elif briefing_path is not None:
            expected_tools = expected_selected_tools_from_briefing(briefing_path)
            if expected_tools is None:
                issues.append(
                    issue(
                        "error",
                        "runbook_agent_briefing_missing_tool_decisions",
                        "agent briefing must contain tool_selection_decisions for selected_tools validation",
                        agent_id,
                    )
                )
            else:
                if agent.get("tool_selection_decision_count") != len(expected_tools):
                    issues.append(
                        issue(
                            "error",
                            "runbook_agent_tool_decision_count_mismatch",
                            "tool_selection_decision_count must match briefing tool_selection_decisions length",
                            agent_id,
                        )
                    )
                if selected_tools != expected_tools:
                    issues.append(
                        issue(
                            "error",
                            "runbook_agent_selected_tools_mismatch",
                            "selected_tools must match briefing-derived final tool decisions",
                            agent_id,
                        )
                    )
        issues.extend(validate_action(agent.get("recommended_action"), agent_id))

    listed_agents = ready_agents | waiting_agents
    for agent_id in sorted(seen_agents - listed_agents):
        issues.append(
            issue("warning", "runbook_agent_not_listed_by_status", "agent not listed in ready/waiting sets", agent_id)
        )
    for agent_id in sorted(listed_agents - seen_agents):
        issues.append(
            issue("error", "runbook_status_unknown_agent", "ready/waiting set references unknown agent", agent_id)
        )

    error_count = sum(1 for item in issues if item["severity"] == "error")
    warning_count = sum(1 for item in issues if item["severity"] == "warning")
    return {
        "format": "agent_runbook_validation_v1",
        "valid": error_count == 0,
        "agent_count": len(agents),
        "error_count": error_count,
        "warning_count": warning_count,
        "issues": issues,
    }


def main() -> None:
    args = parse_args()
    summary = validate_agent_runbook(args.runbook)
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
