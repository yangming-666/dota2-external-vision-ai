from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.export_agent_briefings import load_json
from tools.export_project_input_plan import wait_for_recording_readiness_command


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Export per-agent handoff bundles.")
    parser.add_argument("--agent", action="append", default=None, help="Agent id to export, e.g. A10. Can be repeated.")
    parser.add_argument("--task-cards", type=Path, default=Path("docs/agent_tasks/manifest.json"))
    parser.add_argument("--briefings", type=Path, default=Path("docs/agent_briefings/manifest.json"))
    parser.add_argument("--dispatch", type=Path, default=Path("docs/agent_dispatch.json"))
    parser.add_argument("--dependency-decisions", type=Path, default=Path("dependency_decisions.json"))
    parser.add_argument("--out", type=Path, default=Path("docs/agent_handoffs"))
    return parser.parse_args()


def items_by_id(items: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    return {str(item["id"]): item for item in items if isinstance(item, dict) and isinstance(item.get("id"), str)}


def agent_filename(agent_id: str) -> str:
    return f"{agent_id}_handoff.json"


def read_text_if_exists(path: Path) -> str:
    if not path.exists():
        return ""
    return path.read_text(encoding="utf-8")


def related_dependency_decisions(
    agent_id: str, briefing: dict[str, Any], decisions: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    subsystem_ids = {
        subsystem["id"]
        for subsystem in briefing.get("open_source_subsystems", [])
        if isinstance(subsystem, dict) and isinstance(subsystem.get("id"), str)
    }
    result: list[dict[str, Any]] = []
    for decision in decisions:
        if not isinstance(decision, dict):
            continue
        owner = decision.get("owner")
        subsystem_id = decision.get("subsystem_id")
        if owner == agent_id or subsystem_id in subsystem_ids:
            result.append(decision)
    return result


def next_action(dispatch_entry: dict[str, Any]) -> dict[str, Any]:
    ready_steps = dispatch_entry.get("ready_pipeline_steps")
    if isinstance(ready_steps, list) and ready_steps:
        step = ready_steps[0]
        step_id = step.get("id")
        command = step.get("command")
        reason = "First ready pipeline step for this agent."
        if step_id == "check_recording_readiness":
            command = wait_for_recording_readiness_command()
            reason = "Wait for Dota 2 HUD readiness, auto-apply safe config suggestions, then record observations."
        return {
            "kind": "pipeline_step",
            "id": step_id,
            "command": command,
            "reason": reason,
        }
    acceptance = dispatch_entry.get("acceptance")
    commands = acceptance.get("commands") if isinstance(acceptance, dict) else []
    if isinstance(commands, list) and commands:
        command = commands[0]
        return {
            "kind": "acceptance",
            "command": command.get("command"),
            "reason": "No ready pipeline step; run acceptance before handoff or code changes.",
        }
    return {
        "kind": "none",
        "reason": "No ready pipeline step or acceptance command is available.",
    }


def export_agent_handoffs(
    task_cards_path: Path,
    briefings_path: Path,
    dispatch_path: Path,
    dependency_decisions_path: Path,
    out_dir: Path,
    agent_ids: list[str] | None = None,
) -> dict[str, Any]:
    task_manifest = load_json(task_cards_path)
    briefing_manifest = load_json(briefings_path)
    dispatch = load_json(dispatch_path)
    dependency_decisions = load_json(dependency_decisions_path)

    cards = items_by_id(task_manifest.get("cards", []))
    briefings = items_by_id(briefing_manifest.get("briefings", []))
    dispatch_entries = items_by_id(dispatch.get("agents", []))
    all_agent_ids = sorted(set(cards) | set(briefings) | set(dispatch_entries))
    selected = agent_ids or all_agent_ids
    unknown = sorted(set(selected) - set(all_agent_ids))
    if unknown:
        raise ValueError(f"unknown agent id(s): {', '.join(unknown)}")

    out_dir.mkdir(parents=True, exist_ok=True)
    entries: list[dict[str, Any]] = []
    decisions = dependency_decisions.get("decisions", [])
    if not isinstance(decisions, list):
        decisions = []

    for agent_id in selected:
        card_entry = cards.get(agent_id, {})
        briefing_entry = briefings.get(agent_id, {})
        dispatch_entry = dispatch_entries.get(agent_id, {})
        card_path = Path(str(card_entry.get("path", ""))) if card_entry else Path()
        briefing_path = Path(str(briefing_entry.get("path", ""))) if briefing_entry else Path()
        briefing = load_json(briefing_path) if briefing_path.exists() else {}
        handoff = {
            "format": "agent_handoff_v1",
            "agent": {
                "id": agent_id,
                "name": briefing.get("agent", {}).get("name")
                or card_entry.get("name")
                or dispatch_entry.get("name", ""),
            },
            "task_card": {
                "path": card_path.as_posix() if card_path != Path() else None,
                "markdown": read_text_if_exists(card_path),
            },
            "briefing": briefing,
            "dispatch": dispatch_entry,
            "dependency_decisions": related_dependency_decisions(agent_id, briefing, decisions),
            "recommended_next_action": next_action(dispatch_entry),
            "handoff_checklist": [
                "Read task_card.markdown and briefing before editing.",
                "Stay within owned_paths unless scope is explicitly expanded.",
                "Use recommended open-source tools through thin adapters.",
                "Do not add memory reads, hooks, injection, anti-cheat bypass, or network match automation.",
                "Run acceptance commands before returning work.",
            ],
        }
        path = out_dir / agent_filename(agent_id)
        path.write_text(json.dumps(handoff, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        entries.append(
            {
                "id": agent_id,
                "name": handoff["agent"]["name"],
                "path": path.as_posix(),
                "dispatch_status": dispatch_entry.get("dispatch_status"),
                "recommended_next_action": handoff["recommended_next_action"],
            }
        )

    manifest = {
        "format": "agent_handoffs_manifest_v1",
        "source_task_cards": task_cards_path.as_posix(),
        "source_briefings": briefings_path.as_posix(),
        "source_dispatch": dispatch_path.as_posix(),
        "source_dependency_decisions": dependency_decisions_path.as_posix(),
        "output_dir": out_dir.as_posix(),
        "handoff_count": len(entries),
        "handoffs": entries,
    }
    (out_dir / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return manifest


def main() -> None:
    args = parse_args()
    manifest = export_agent_handoffs(
        args.task_cards,
        args.briefings,
        args.dispatch,
        args.dependency_decisions,
        args.out,
        args.agent,
    )
    print(f"wrote {args.out / 'manifest.json'}")
    print(f"handoffs={manifest['handoff_count']}")


if __name__ == "__main__":
    main()
