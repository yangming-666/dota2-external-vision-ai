from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

PLAN_FORMAT = "agent_execution_plan_v1"


def load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Export dependency-ordered multi-agent execution waves from project planning artifacts."
    )
    parser.add_argument("--project-input-plan", type=Path, default=Path("docs/project_input_plan.json"))
    parser.add_argument("--architecture-execution-map", type=Path, default=Path("docs/architecture_execution_map.json"))
    parser.add_argument("--agent-dispatch", type=Path, default=Path("docs/agent_dispatch.json"))
    parser.add_argument("--out", type=Path, default=Path("docs/agent_execution_plan.json"))
    parser.add_argument("--markdown", type=Path, default=Path("docs/agent_execution_plan.md"))
    return parser.parse_args()


def input_subsystems(architecture_map: dict[str, Any]) -> dict[str, list[str]]:
    result: dict[str, list[str]] = {}
    for subsystem in architecture_map.get("subsystems", []):
        if not isinstance(subsystem, dict) or not isinstance(subsystem.get("id"), str):
            continue
        for item in subsystem.get("current_project_inputs", []):
            if isinstance(item, dict) and isinstance(item.get("id"), str):
                result.setdefault(item["id"], []).append(subsystem["id"])
    return result


def input_depth(input_id: str, inputs: dict[str, dict[str, Any]], stack: tuple[str, ...] = ()) -> int:
    if input_id in stack:
        return 0
    item = inputs.get(input_id)
    if item is None:
        return 0
    depths = [
        input_depth(dep, inputs, (*stack, input_id)) + 1
        for dep in item.get("depends_on", [])
        if isinstance(dep, str) and dep in inputs
    ]
    return max(depths, default=0)


def affected_agents(item: dict[str, Any]) -> list[str]:
    agents = {str(item.get("owner"))}
    for needed_by in item.get("needed_by", []):
        if isinstance(needed_by, dict) and isinstance(needed_by.get("owner"), str):
            agents.add(needed_by["owner"])
    return sorted(agent for agent in agents if agent and agent != "None")


def first_command(item: dict[str, Any]) -> str | None:
    commands = item.get("commands", [])
    if not isinstance(commands, list) or not commands:
        return None
    command = commands[0]
    if isinstance(command, dict) and isinstance(command.get("command"), str):
        return command["command"]
    return None


def export_agent_execution_plan(
    project_input_plan_path: Path,
    architecture_execution_map_path: Path,
    agent_dispatch_path: Path,
) -> dict[str, Any]:
    project_input_plan = load_json(project_input_plan_path)
    architecture_map = load_json(architecture_execution_map_path)
    dispatch = load_json(agent_dispatch_path)

    inputs = {
        item["id"]: item
        for item in project_input_plan.get("inputs", [])
        if isinstance(item, dict) and isinstance(item.get("id"), str)
    }
    subsystem_by_input = input_subsystems(architecture_map)

    units: list[dict[str, Any]] = []
    for index, item in enumerate(project_input_plan.get("inputs", [])):
        if not isinstance(item, dict) or not isinstance(item.get("id"), str):
            continue
        wave = input_depth(item["id"], inputs) + 1
        units.append(
            {
                "wave": wave,
                "priority": index + 1,
                "input_id": item["id"],
                "title": item.get("title"),
                "owner": item.get("owner"),
                "affected_agents": affected_agents(item),
                "affected_subsystems": sorted(subsystem_by_input.get(item["id"], [])),
                "live_required": item.get("live_required"),
                "manual_required": item.get("manual_required"),
                "depends_on": item.get("depends_on", []),
                "first_command": first_command(item),
                "missing_inputs": item.get("missing_inputs", []),
            }
        )

    waves: list[dict[str, Any]] = []
    for wave in sorted({unit["wave"] for unit in units}):
        wave_units = sorted((unit for unit in units if unit["wave"] == wave), key=lambda unit: unit["priority"])
        lanes: dict[str, list[str]] = {}
        for unit in wave_units:
            owner = str(unit.get("owner"))
            lanes.setdefault(owner, []).append(unit["input_id"])
        waves.append(
            {
                "wave": wave,
                "input_count": len(wave_units),
                "live_required_count": sum(1 for unit in wave_units if unit.get("live_required") is True),
                "manual_required_count": sum(1 for unit in wave_units if unit.get("manual_required") is True),
                "agent_lanes": [{"agent_id": agent, "inputs": inputs} for agent, inputs in sorted(lanes.items())],
                "units": wave_units,
            }
        )

    return {
        "format": PLAN_FORMAT,
        "valid": project_input_plan.get("valid") is True and architecture_map.get("valid") is True,
        "source_formats": {
            "project_input_plan": project_input_plan.get("format"),
            "architecture_execution_map": architecture_map.get("format"),
            "agent_dispatch": dispatch.get("format"),
        },
        "input_count": len(units),
        "wave_count": len(waves),
        "current_ready_agents": dispatch.get("next_ready_agents", []),
        "next_wave": waves[0] if waves else {"kind": "none", "reason": "No pending project inputs."},
        "waves": waves,
    }


def render_markdown(summary: dict[str, Any]) -> str:
    lines = [
        "# Agent Execution Plan",
        "",
        f"- Format: `{summary['format']}`",
        f"- Inputs: {summary.get('input_count')}",
        f"- Waves: {summary.get('wave_count')}",
        f"- Current ready agents: {', '.join(str(agent) for agent in summary.get('current_ready_agents', []))}",
        "",
    ]
    for wave in summary.get("waves", []):
        if not isinstance(wave, dict):
            continue
        lines.extend(
            [
                f"## Wave {wave.get('wave')}",
                "",
                "| Priority | Owner | Input | Live | Manual | Affected Agents | Subsystems | First Command |",
                "| ---: | --- | --- | --- | --- | --- | --- | --- |",
            ]
        )
        for unit in wave.get("units", []):
            if not isinstance(unit, dict):
                continue
            lines.append(
                f"| {unit.get('priority')} | {unit.get('owner')} | {unit.get('input_id')} | "
                f"{str(unit.get('live_required')).lower()} | {str(unit.get('manual_required')).lower()} | "
                f"{', '.join(str(agent) for agent in unit.get('affected_agents', []))} | "
                f"{', '.join(str(subsystem) for subsystem in unit.get('affected_subsystems', []))} | "
                f"{unit.get('first_command') or ''} |"
            )
        lines.append("")
    return "\n".join(lines)


def main() -> None:
    args = parse_args()
    summary = export_agent_execution_plan(
        args.project_input_plan,
        args.architecture_execution_map,
        args.agent_dispatch,
    )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    args.markdown.parent.mkdir(parents=True, exist_ok=True)
    args.markdown.write_text(render_markdown(summary), encoding="utf-8")
    print(f"wrote {args.out}")
    print(f"wrote {args.markdown}")
    raise SystemExit(0 if summary["valid"] else 1)


if __name__ == "__main__":
    main()
