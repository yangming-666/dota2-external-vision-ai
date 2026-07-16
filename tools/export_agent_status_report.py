from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Export a consolidated multi-agent status report.")
    parser.add_argument("--dispatch", type=Path, default=Path("docs/agent_dispatch.json"))
    parser.add_argument("--briefings", type=Path, default=Path("docs/agent_briefings/manifest.json"))
    parser.add_argument("--handoffs", type=Path, default=Path("docs/agent_handoffs/manifest.json"))
    parser.add_argument("--out", type=Path, default=Path("docs/agent_status_report.json"))
    parser.add_argument("--markdown", type=Path, default=Path("docs/agent_status_report.md"))
    return parser.parse_args()


def load_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict):
        raise ValueError(f"{path} must contain a JSON object.")
    return data


def items_by_id(items: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    return {str(item["id"]): item for item in items if isinstance(item, dict) and isinstance(item.get("id"), str)}


def read_briefing(path_value: str) -> dict[str, Any]:
    path = Path(path_value)
    if not path.exists():
        return {}
    return load_json(path)


def agent_install_summary(briefing: dict[str, Any]) -> dict[str, Any]:
    actions = briefing.get("dependency_install_actions")
    if not isinstance(actions, list):
        actions = []
    counts: dict[str, int] = {}
    commands: list[str] = []
    blockers: list[dict[str, Any]] = []
    for action in actions:
        if not isinstance(action, dict):
            continue
        action_kind = str(action.get("action", "unknown"))
        counts[action_kind] = counts.get(action_kind, 0) + 1
        command = action.get("command")
        if isinstance(command, str) and command:
            commands.append(command)
        if action_kind not in {"none", "install_python_modules"}:
            blockers.append(
                {
                    "subsystem_id": action.get("subsystem_id"),
                    "action": action_kind,
                    "reason": action.get("reason"),
                    "blocked_until": action.get("blocked_until", []),
                }
            )
    return {
        "action_counts": counts,
        "install_commands": commands,
        "non_install_blockers": blockers,
    }


def recommended_action(handoff_entry: dict[str, Any]) -> dict[str, Any]:
    action = handoff_entry.get("recommended_next_action")
    return action if isinstance(action, dict) else {"kind": "none"}


def first_ready_step(dispatch_entry: dict[str, Any]) -> dict[str, Any] | None:
    steps = dispatch_entry.get("ready_pipeline_steps")
    if not isinstance(steps, list):
        return None
    for step in steps:
        if isinstance(step, dict):
            return step
    return None


def export_agent_status_report(dispatch_path: Path, briefings_path: Path, handoffs_path: Path) -> dict[str, Any]:
    dispatch = load_json(dispatch_path)
    briefings_manifest = load_json(briefings_path)
    handoffs_manifest = load_json(handoffs_path)
    if dispatch.get("format") != "agent_dispatch_board_v1":
        raise ValueError(f"{dispatch_path} must be an agent_dispatch_board_v1 manifest.")
    if briefings_manifest.get("format") != "agent_briefings_manifest_v1":
        raise ValueError(f"{briefings_path} must be an agent_briefings_manifest_v1 manifest.")
    if handoffs_manifest.get("format") != "agent_handoffs_manifest_v1":
        raise ValueError(f"{handoffs_path} must be an agent_handoffs_manifest_v1 manifest.")

    briefing_entries = items_by_id(briefings_manifest.get("briefings", []))
    handoff_entries = items_by_id(handoffs_manifest.get("handoffs", []))
    agents: list[dict[str, Any]] = []

    for dispatch_entry in dispatch.get("agents", []):
        if not isinstance(dispatch_entry, dict) or not isinstance(dispatch_entry.get("id"), str):
            continue
        agent_id = dispatch_entry["id"]
        briefing_entry = briefing_entries.get(agent_id, {})
        handoff_entry = handoff_entries.get(agent_id, {})
        briefing_path = str(briefing_entry.get("path", "")) if briefing_entry else ""
        briefing = read_briefing(briefing_path) if briefing_path else {}
        install_summary = agent_install_summary(briefing)
        ready_step = first_ready_step(dispatch_entry)
        deliverables = briefing.get("deliverables", [])
        if not isinstance(deliverables, list):
            deliverables = []
        acceptance_commands = briefing.get("acceptance_commands", [])
        if not isinstance(acceptance_commands, list):
            acceptance_commands = []
        agents.append(
            {
                "id": agent_id,
                "name": dispatch_entry.get("name"),
                "status": dispatch_entry.get("dispatch_status"),
                "dispatch_status": dispatch_entry.get("dispatch_status"),
                "package_status": dispatch_entry.get("package_status"),
                "pipeline_counts": dispatch_entry.get("pipeline_counts", {}),
                "ready_step": ready_step,
                "ready_pipeline_steps": dispatch_entry.get("ready_pipeline_steps", []),
                "acceptance": dispatch_entry.get("acceptance", {}),
                "acceptance_commands": acceptance_commands,
                "deliverables": deliverables,
                "deliverable_count": len(deliverables),
                "dependency_state_counts": briefing.get("dependency_state_counts", {}),
                "dependency_install": install_summary,
                "recommended_next_action": recommended_action(handoff_entry),
                "briefing_path": briefing_path or None,
                "handoff_path": handoff_entry.get("path"),
            }
        )

    status_counts: dict[str, int] = {}
    action_counts: dict[str, int] = {}
    for agent in agents:
        status = str(agent.get("dispatch_status"))
        status_counts[status] = status_counts.get(status, 0) + 1
        for action, count in agent["dependency_install"]["action_counts"].items():
            action_counts[action] = action_counts.get(action, 0) + count

    return {
        "format": "agent_status_report_v1",
        "source_dispatch": dispatch_path.as_posix(),
        "source_briefings": briefings_path.as_posix(),
        "source_handoffs": handoffs_path.as_posix(),
        "agent_count": len(agents),
        "status_counts": status_counts,
        "next_ready_agents": dispatch.get("next_ready_agents", []),
        "dependency_install_action_counts": action_counts,
        "agents": agents,
    }


def render_markdown(report: dict[str, Any]) -> str:
    lines = [
        "# Agent Status Report",
        "",
        f"- Format: `{report['format']}`",
        f"- Agents: {report['agent_count']}",
        f"- Next ready agents: {', '.join(report.get('next_ready_agents', [])) or 'none'}",
        "",
        "## Agents",
        "",
        "| Agent | Status | Ready Step | Dependency Action | Next Action |",
        "| --- | --- | --- | --- | --- |",
    ]
    for agent in report.get("agents", []):
        ready_steps = agent.get("ready_pipeline_steps") or []
        ready_step = ready_steps[0]["id"] if ready_steps and isinstance(ready_steps[0], dict) else ""
        install_counts = agent.get("dependency_install", {}).get("action_counts", {})
        install_summary = ", ".join(f"{key}:{value}" for key, value in sorted(install_counts.items())) or "none"
        next_action = agent.get("recommended_next_action", {})
        next_text = str(next_action.get("id") or next_action.get("kind") or "none")
        lines.append(
            f"| {agent.get('id')} {agent.get('name')} | {agent.get('dispatch_status')} | {ready_step} | {install_summary} | {next_text} |"
        )
    lines.append("")
    return "\n".join(lines)


def main() -> None:
    args = parse_args()
    report = export_agent_status_report(args.dispatch, args.briefings, args.handoffs)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    args.markdown.parent.mkdir(parents=True, exist_ok=True)
    args.markdown.write_text(render_markdown(report), encoding="utf-8")
    print(f"wrote {args.out}")
    print(f"wrote {args.markdown}")


if __name__ == "__main__":
    main()
