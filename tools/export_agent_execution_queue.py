from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.export_agent_runbook import load_json
from tools.export_project_input_plan import wait_for_recording_readiness_command
from tools.next_project_action import LIVE_READINESS_QUEUE_COMMAND

QUEUE_FORMAT = "agent_execution_queue_v1"

ACTION_PRIORITY = {
    "run_pipeline_step": 10,
    "prepare_dependencies": 20,
    "acceptance_or_idle": 30,
    "acceptance_validation": 35,
    "wait_for_or_prepare_input": 80,
    "blocked": 90,
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Export a runnable multi-agent queue from agent_runbook.json.")
    parser.add_argument("--runbook", type=Path, default=Path("docs/agent_runbook.json"))
    parser.add_argument("--out", type=Path, default=Path("docs/agent_execution_queue.json"))
    parser.add_argument("--markdown", type=Path, default=Path("docs/agent_execution_queue.md"))
    return parser.parse_args()


def action_command(agent_id: str, action: dict[str, Any]) -> str | None:
    kind = action.get("kind")
    if kind == "run_pipeline_step" and action.get("id") == "check_recording_readiness":
        return wait_for_recording_readiness_command()
    if kind in {"run_pipeline_step", "prepare_dependencies"}:
        return f"python tools/run_ready_agent.py --agent {agent_id} --execute --refresh"
    if kind == "acceptance_or_idle" and isinstance(action.get("command"), str):
        return f"python tools/run_agent_acceptance.py --agent {agent_id} --execute"
    first_command = action.get("first_command")
    return first_command if isinstance(first_command, str) else None


def queue_entry(agent: dict[str, Any]) -> dict[str, Any]:
    action = agent.get("recommended_action") if isinstance(agent.get("recommended_action"), dict) else {}
    kind = str(action.get("kind", "unknown"))
    status = str(action.get("status", "waiting"))
    agent_id = str(agent.get("id"))
    live_required = False
    manual_required = False
    target = action.get("id") or action.get("agent_id") or action.get("input_id")
    if action.get("input_id"):
        units = agent.get("next_execution_units") if isinstance(agent.get("next_execution_units"), list) else []
        for unit in units:
            if isinstance(unit, dict) and unit.get("input_id") == action.get("input_id"):
                live_required = unit.get("live_required") is True
                manual_required = unit.get("manual_required") is True
                break
    return {
        "agent_id": agent_id,
        "agent_name": agent.get("name"),
        "dispatch_status": agent.get("dispatch_status"),
        "action_kind": kind,
        "action_status": status,
        "priority": ACTION_PRIORITY.get(kind, 50),
        "target": target,
        "command": action_command(agent_id, action),
        "safe_to_run_with_runner": kind in {"run_pipeline_step", "prepare_dependencies"},
        "live_required": live_required
        or (kind == "run_pipeline_step" and action.get("id") == "check_recording_readiness"),
        "manual_required": manual_required,
        "reason": action.get("reason"),
    }


def acceptance_entry(agent: dict[str, Any]) -> dict[str, Any] | None:
    commands = agent.get("acceptance_commands")
    if not isinstance(commands, list):
        return None
    safe_commands = [
        item
        for item in commands
        if isinstance(item, dict) and isinstance(item.get("command"), str) and item.get("safe_to_execute") is True
    ]
    if not safe_commands:
        return None
    agent_id = str(agent.get("id"))
    return {
        "agent_id": agent_id,
        "agent_name": agent.get("name"),
        "dispatch_status": agent.get("dispatch_status"),
        "action_kind": "acceptance_validation",
        "action_status": "ready",
        "priority": ACTION_PRIORITY["acceptance_validation"],
        "target": agent_id,
        "command": f"python tools/run_agent_acceptance.py --agent {agent_id} --execute",
        "safe_to_run_with_runner": True,
        "live_required": False,
        "manual_required": False,
        "reason": "Run this agent's local acceptance tests while waiting for live or manual inputs.",
    }


def export_agent_execution_queue(runbook_path: Path) -> dict[str, Any]:
    runbook = load_json(runbook_path)
    if runbook.get("format") != "agent_runbook_v1":
        raise ValueError(f"{runbook_path} must be an agent_runbook_v1 manifest.")
    entries = [
        queue_entry(agent)
        for agent in runbook.get("agents", [])
        if isinstance(agent, dict) and isinstance(agent.get("id"), str)
    ]
    acceptance_entries = [
        entry
        for agent in runbook.get("agents", [])
        if isinstance(agent, dict) and isinstance(agent.get("id"), str)
        for entry in [acceptance_entry(agent)]
        if entry is not None
    ]
    ready_entries = [entry for entry in entries if entry["action_status"] == "ready"]
    waiting_entries = [entry for entry in entries if entry["action_status"] != "ready"]
    immediate = sorted(ready_entries, key=lambda item: (int(item["priority"]), str(item["agent_id"])))
    dependency_prepare = [entry for entry in immediate if entry["action_kind"] == "prepare_dependencies"]
    live_steps = [entry for entry in immediate if entry["live_required"] is True]
    local_steps = [entry for entry in immediate if entry["live_required"] is not True]
    default_command = LIVE_READINESS_QUEUE_COMMAND if live_steps and immediate and immediate[0] in live_steps else None
    if default_command is None and immediate:
        default_command = immediate[0]["command"]
    return {
        "format": QUEUE_FORMAT,
        "valid": runbook.get("valid") is True,
        "source_runbook": runbook_path.as_posix(),
        "agent_count": len(entries),
        "ready_count": len(ready_entries),
        "waiting_count": len(waiting_entries),
        "immediate": immediate,
        "parallel_groups": [
            {
                "id": "dependency_prepare",
                "description": "Safe dependency preparation actions; can be run per agent after explicit approval.",
                "agent_count": len(dependency_prepare),
                "agents": dependency_prepare,
            },
            {
                "id": "local_non_live",
                "description": "Ready non-live actions that do not require Dota 2 to be in-game.",
                "agent_count": len(local_steps),
                "agents": local_steps,
            },
            {
                "id": "acceptance_validation",
                "description": "Safe per-agent acceptance checks that can run while waiting for live or manual inputs.",
                "agent_count": len(acceptance_entries),
                "agents": sorted(acceptance_entries, key=lambda item: str(item["agent_id"])),
            },
            {
                "id": "live_readiness",
                "description": "Actions that inspect a live Dota 2 window/HUD and may wait for readiness.",
                "agent_count": len(live_steps),
                "agents": live_steps,
            },
        ],
        "waiting": sorted(waiting_entries, key=lambda item: (int(item["priority"]), str(item["agent_id"]))),
        "recommended_default_command": default_command,
    }


def render_markdown(queue: dict[str, Any]) -> str:
    lines = [
        "# Agent Execution Queue",
        "",
        f"- Format: `{queue['format']}`",
        f"- Ready: {queue.get('ready_count')}",
        f"- Waiting: {queue.get('waiting_count')}",
        f"- Default command: `{queue.get('recommended_default_command') or ''}`",
        "",
        "| Agent | Action | Target | Live | Manual | Command |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for entry in queue.get("immediate", []):
        if not isinstance(entry, dict):
            continue
        lines.append(
            f"| {entry.get('agent_id')} {entry.get('agent_name')} | {entry.get('action_kind')} | "
            f"{entry.get('target') or ''} | {str(entry.get('live_required')).lower()} | "
            f"{str(entry.get('manual_required')).lower()} | {entry.get('command') or ''} |"
        )
    lines.append("")
    return "\n".join(lines)


def main() -> None:
    args = parse_args()
    queue = export_agent_execution_queue(args.runbook)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(queue, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    args.markdown.parent.mkdir(parents=True, exist_ok=True)
    args.markdown.write_text(render_markdown(queue), encoding="utf-8")
    print(f"wrote {args.out}")
    print(f"wrote {args.markdown}")
    raise SystemExit(0 if queue["valid"] else 1)


if __name__ == "__main__":
    main()
