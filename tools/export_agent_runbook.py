from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

RUNBOOK_FORMAT = "agent_runbook_v1"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Export a consolidated per-agent execution runbook.")
    parser.add_argument("--dispatch", type=Path, default=Path("docs/agent_dispatch.json"))
    parser.add_argument("--execution-plan", type=Path, default=Path("docs/agent_execution_plan.json"))
    parser.add_argument("--backlog", type=Path, default=Path("docs/agent_backlog.json"))
    parser.add_argument("--briefings", type=Path, default=Path("docs/agent_briefings/manifest.json"))
    parser.add_argument("--out", type=Path, default=Path("docs/agent_runbook.json"))
    parser.add_argument("--markdown", type=Path, default=Path("docs/agent_runbook.md"))
    return parser.parse_args()


def load_json(path: Path) -> dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path} must contain a JSON object.")
    return data


def index_by_id(items: Any) -> dict[str, dict[str, Any]]:
    if not isinstance(items, list):
        return {}
    return {item["id"]: item for item in items if isinstance(item, dict) and isinstance(item.get("id"), str)}


def tasks_by_agent(backlog: dict[str, Any]) -> dict[str, list[dict[str, Any]]]:
    result: dict[str, list[dict[str, Any]]] = {}
    for agent in backlog.get("agents", []):
        if not isinstance(agent, dict) or not isinstance(agent.get("id"), str):
            continue
        tasks = agent.get("tasks", [])
        result[agent["id"]] = [task for task in tasks if isinstance(task, dict)] if isinstance(tasks, list) else []
    return result


def execution_units_by_agent(execution_plan: dict[str, Any]) -> dict[str, list[dict[str, Any]]]:
    result: dict[str, list[dict[str, Any]]] = {}
    for wave in execution_plan.get("waves", []):
        if not isinstance(wave, dict):
            continue
        for unit in wave.get("units", []):
            if not isinstance(unit, dict):
                continue
            for agent_id in unit.get("affected_agents", []):
                if isinstance(agent_id, str):
                    result.setdefault(agent_id, []).append(unit)
    for units in result.values():
        units.sort(key=lambda item: (int(item.get("wave", 0)), int(item.get("priority", 0)), str(item.get("input_id"))))
    return result


def read_briefing(path_value: str | None) -> dict[str, Any]:
    if not path_value:
        return {}
    path = Path(path_value)
    if not path.exists():
        return {}
    return load_json(path)


def dependency_install_actions(briefing: dict[str, Any]) -> list[dict[str, Any]]:
    actions = briefing.get("dependency_install_actions")
    return [action for action in actions if isinstance(action, dict)] if isinstance(actions, list) else []


def tool_selection_decisions(briefing: dict[str, Any]) -> list[dict[str, Any]]:
    decisions = briefing.get("tool_selection_decisions")
    return [decision for decision in decisions if isinstance(decision, dict)] if isinstance(decisions, list) else []


def selected_tool_summary(decisions: list[dict[str, Any]]) -> list[dict[str, Any]]:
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
    ]


def first_dependency_prepare_action(agent_id: str, actions: list[dict[str, Any]]) -> dict[str, Any] | None:
    candidates = [
        action
        for action in actions
        if action.get("action") == "install_python_modules" and isinstance(action.get("command"), str)
    ]
    if not candidates:
        return None
    candidates.sort(key=lambda item: (str(item.get("risk_level", "")), str(item.get("subsystem_id", ""))))
    return {
        "kind": "prepare_dependencies",
        "status": "ready",
        "agent_id": agent_id,
        "subsystem_id": candidates[0].get("subsystem_id"),
        "command": f"python tools/prepare_agent_dependencies.py --agent {agent_id}",
        "install_command": candidates[0].get("command"),
        "reason": "Recommended open-source dependency modules are missing for this agent.",
    }


def first_blocker(tasks: list[dict[str, Any]]) -> dict[str, Any] | None:
    blocked = [
        task
        for task in tasks
        if str(task.get("kind", "")).startswith("blocked") or task.get("kind") == "dependency_blocker"
    ]
    if not blocked:
        return None
    blocked.sort(key=lambda item: (-int(item.get("priority", 0)), str(item.get("title"))))
    task = blocked[0]
    detail = task.get("detail") if isinstance(task.get("detail"), dict) else {}
    return {
        "kind": task.get("kind"),
        "title": task.get("title"),
        "missing_inputs": detail.get("missing_inputs", []),
        "blocked_until": detail.get("blocked_until", []),
        "missing_python_modules": detail.get("missing_python_modules", []),
    }


def next_execution_unit(agent_id: str, units: list[dict[str, Any]], current_wave: int) -> dict[str, Any] | None:
    owned = [unit for unit in units if unit.get("owner") == agent_id]
    candidates = owned or units
    if not candidates:
        return None
    current_or_later = [unit for unit in candidates if int(unit.get("wave", 0)) >= current_wave]
    values = current_or_later or candidates
    return values[0]


def runbook_action(
    agent_id: str,
    dispatch_entry: dict[str, Any],
    units: list[dict[str, Any]],
    tasks: list[dict[str, Any]],
    current_wave: int,
    install_actions: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    ready_steps = dispatch_entry.get("ready_pipeline_steps")
    if isinstance(ready_steps, list) and ready_steps:
        step = ready_steps[0]
        return {
            "kind": "run_pipeline_step",
            "status": "ready",
            "id": step.get("id"),
            "command": step.get("command"),
            "reason": "Dispatch has a ready pipeline step.",
        }
    dependency_action = first_dependency_prepare_action(agent_id, install_actions or [])
    if dependency_action is not None:
        return dependency_action
    unit = next_execution_unit(agent_id, units, current_wave)
    blocker = first_blocker(tasks)
    if unit is not None:
        return {
            "kind": "wait_for_or_prepare_input",
            "status": "waiting",
            "input_id": unit.get("input_id"),
            "wave": unit.get("wave"),
            "owner": unit.get("owner"),
            "depends_on": unit.get("depends_on", []),
            "first_command": unit.get("first_command"),
            "missing_inputs": unit.get("missing_inputs", []),
            "reason": "No ready pipeline step; follow the execution wave dependency.",
        }
    if blocker is not None:
        return {
            "kind": "blocked",
            "status": "waiting",
            "blocker": blocker,
            "reason": "No execution unit is assigned; backlog has a blocker.",
        }
    acceptance = dispatch_entry.get("acceptance") if isinstance(dispatch_entry.get("acceptance"), dict) else {}
    commands = acceptance.get("commands") if isinstance(acceptance.get("commands"), list) else []
    command = commands[0].get("command") if commands and isinstance(commands[0], dict) else None
    return {
        "kind": "acceptance_or_idle",
        "status": "waiting",
        "command": command,
        "reason": "No ready pipeline step or execution input; run acceptance before code changes.",
    }


def export_agent_runbook(
    dispatch_path: Path,
    execution_plan_path: Path,
    backlog_path: Path,
    briefings_path: Path,
) -> dict[str, Any]:
    dispatch = load_json(dispatch_path)
    execution_plan = load_json(execution_plan_path)
    backlog = load_json(backlog_path)
    briefings = load_json(briefings_path)

    dispatch_agents = index_by_id(dispatch.get("agents", []))
    briefing_entries = index_by_id(briefings.get("briefings", []))
    task_groups = tasks_by_agent(backlog)
    unit_groups = execution_units_by_agent(execution_plan)
    current_wave = (
        int(execution_plan.get("next_wave", {}).get("wave", 1))
        if isinstance(execution_plan.get("next_wave"), dict)
        else 1
    )

    agents: list[dict[str, Any]] = []
    for agent_id in sorted(set(dispatch_agents) | set(briefing_entries) | set(task_groups) | set(unit_groups)):
        dispatch_entry = dispatch_agents.get(agent_id, {})
        briefing_path = dispatch_entry.get("briefing_path") or briefing_entries.get(agent_id, {}).get("path")
        briefing = read_briefing(str(briefing_path)) if briefing_path else {}
        units = unit_groups.get(agent_id, [])
        tasks = task_groups.get(agent_id, [])
        install_actions = dependency_install_actions(briefing)
        decisions = tool_selection_decisions(briefing)
        agents.append(
            {
                "id": agent_id,
                "name": dispatch_entry.get("name") or briefing_entries.get(agent_id, {}).get("name"),
                "dispatch_status": dispatch_entry.get("dispatch_status"),
                "briefing_path": briefing_path,
                "acceptance_commands": dispatch_entry.get("acceptance", {}).get("commands", [])
                if isinstance(dispatch_entry.get("acceptance"), dict)
                else [],
                "execution_unit_count": len(units),
                "next_execution_units": units[:3],
                "dependency_install_action_count": len(install_actions),
                "tool_selection_decision_count": len(decisions),
                "selected_tools": selected_tool_summary(decisions),
                "backlog_task_count": len(tasks),
                "first_blocker": first_blocker(tasks),
                "recommended_action": runbook_action(
                    agent_id, dispatch_entry, units, tasks, current_wave, install_actions
                ),
            }
        )

    ready_agents = [agent["id"] for agent in agents if agent.get("recommended_action", {}).get("status") == "ready"]
    waiting_agents = [agent["id"] for agent in agents if agent.get("recommended_action", {}).get("status") != "ready"]
    return {
        "format": RUNBOOK_FORMAT,
        "valid": True,
        "source_formats": {
            "dispatch": dispatch.get("format"),
            "execution_plan": execution_plan.get("format"),
            "backlog": backlog.get("format"),
            "briefings": briefings.get("format"),
        },
        "agent_count": len(agents),
        "current_wave": current_wave,
        "ready_agents": ready_agents,
        "waiting_agents": waiting_agents,
        "agents": agents,
    }


def render_markdown(summary: dict[str, Any]) -> str:
    lines = [
        "# Agent Runbook",
        "",
        f"- Format: `{summary['format']}`",
        f"- Current wave: {summary.get('current_wave')}",
        f"- Ready agents: {', '.join(str(agent) for agent in summary.get('ready_agents', []))}",
        "",
        "| Agent | Status | Recommended Action | Target | Command |",
        "| --- | --- | --- | --- | --- |",
    ]
    for agent in summary.get("agents", []):
        if not isinstance(agent, dict):
            continue
        action = agent.get("recommended_action") if isinstance(agent.get("recommended_action"), dict) else {}
        target = action.get("id") or action.get("input_id") or (action.get("blocker") or {}).get("title") or ""
        command = action.get("command") or action.get("first_command") or ""
        lines.append(
            f"| {agent.get('id')} | {agent.get('dispatch_status')} | {action.get('kind')} | {target} | {command} |"
        )
    lines.append("")
    return "\n".join(lines)


def main() -> None:
    args = parse_args()
    summary = export_agent_runbook(args.dispatch, args.execution_plan, args.backlog, args.briefings)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    args.markdown.parent.mkdir(parents=True, exist_ok=True)
    args.markdown.write_text(render_markdown(summary), encoding="utf-8")
    print(f"wrote {args.out}")
    print(f"wrote {args.markdown}")


if __name__ == "__main__":
    main()
