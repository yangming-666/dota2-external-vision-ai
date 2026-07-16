from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.export_dependency_install_plan import (
    export_dependency_install_plan,
    export_dependency_install_plan_from_matrix,
)
from tools.export_dependency_matrix import export_dependency_matrix
from tools.export_project_input_plan import export_project_input_plan
from tools.export_tool_selection_decisions import export_tool_selection_decisions_from_scorecard
from tools.export_tool_selection_scorecard import export_tool_selection_scorecard_from_matrix
from tools.plan_offline_pipeline import PipelinePaths, plan_offline_pipeline


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Export machine-readable per-agent briefings.")
    parser.add_argument("--work-packages", type=Path, default=Path("work_packages.json"))
    parser.add_argument("--open-source-stack", type=Path, default=Path("open_source_stack.json"))
    parser.add_argument("--dependency-decisions", type=Path, default=Path("dependency_decisions.json"))
    parser.add_argument("--dependency-matrix", type=Path, default=Path("dependency_matrix.json"))
    parser.add_argument("--dependency-install-plan", type=Path, default=Path("dependency_install_plan.json"))
    parser.add_argument("--out", type=Path, default=Path("docs/agent_briefings"))
    parser.add_argument("--config", type=Path, default=Path("config.local.json"))
    parser.add_argument("--recording-readiness", type=Path, default=Path("recording_readiness.json"))
    parser.add_argument("--suggested-config", type=Path, default=Path("config.suggested.json"))
    parser.add_argument("--config-suggestion", type=Path, default=Path("config_suggestion.json"))
    parser.add_argument("--config-backup", type=Path, default=Path("config.local.json.bak"))
    parser.add_argument("--config-apply-summary", type=Path, default=Path("config_apply_summary.json"))
    parser.add_argument("--readiness-auto-configure", type=Path, default=Path("readiness_auto_configure.json"))
    parser.add_argument("--observations", type=Path, default=Path("observations"))
    parser.add_argument("--dataset", type=Path, default=Path("dataset"))
    return parser.parse_args()


def load_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict):
        raise ValueError(f"{path} must contain a JSON object.")
    return data


def agent_filename(agent_id: str) -> str:
    return f"{agent_id}_briefing.json"


def subsystems_by_owner(stack: dict[str, Any]) -> dict[str, list[dict[str, Any]]]:
    result: dict[str, list[dict[str, Any]]] = {}
    for subsystem in stack.get("subsystems", []):
        if not isinstance(subsystem, dict) or not isinstance(subsystem.get("owner"), str):
            continue
        result.setdefault(subsystem["owner"], []).append(subsystem)
    return result


def pipeline_steps_by_owner(plan: dict[str, Any]) -> dict[str, list[dict[str, Any]]]:
    result: dict[str, list[dict[str, Any]]] = {}
    for step in plan.get("steps", []):
        if not isinstance(step, dict) or not isinstance(step.get("owner"), str):
            continue
        result.setdefault(step["owner"], []).append(step)
    return result


def dependency_entries_by_owner(matrix: dict[str, Any]) -> dict[str, list[dict[str, Any]]]:
    result: dict[str, list[dict[str, Any]]] = {}
    for entry in matrix.get("entries", []):
        if not isinstance(entry, dict) or not isinstance(entry.get("owner"), str):
            continue
        result.setdefault(entry["owner"], []).append(entry)
    return result


def count_dependency_states(entries: list[dict[str, Any]]) -> dict[str, int]:
    states = sorted({str(entry.get("state")) for entry in entries})
    return {state: sum(1 for entry in entries if str(entry.get("state")) == state) for state in states}


def install_actions_by_owner(plan: dict[str, Any]) -> dict[str, list[dict[str, Any]]]:
    result: dict[str, list[dict[str, Any]]] = {}
    for entry in plan.get("entries", []):
        if not isinstance(entry, dict) or not isinstance(entry.get("owner"), str):
            continue
        result.setdefault(entry["owner"], []).append(entry)
    return result


def scorecards_by_owner(scorecard: dict[str, Any]) -> dict[str, list[dict[str, Any]]]:
    result: dict[str, list[dict[str, Any]]] = {}
    for entry in scorecard.get("entries", []):
        if not isinstance(entry, dict) or not isinstance(entry.get("owner"), str):
            continue
        result.setdefault(entry["owner"], []).append(entry)
    return result


def decisions_by_owner(decisions: dict[str, Any]) -> dict[str, list[dict[str, Any]]]:
    result: dict[str, list[dict[str, Any]]] = {}
    for entry in decisions.get("entries", []):
        if not isinstance(entry, dict) or not isinstance(entry.get("owner"), str):
            continue
        result.setdefault(entry["owner"], []).append(entry)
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


def execution_units_by_agent(project_input_plan: dict[str, Any]) -> dict[str, list[dict[str, Any]]]:
    inputs = {
        item["id"]: item
        for item in project_input_plan.get("inputs", [])
        if isinstance(item, dict) and isinstance(item.get("id"), str)
    }
    result: dict[str, list[dict[str, Any]]] = {}
    for index, item in enumerate(project_input_plan.get("inputs", [])):
        if not isinstance(item, dict) or not isinstance(item.get("id"), str):
            continue
        unit = {
            "wave": input_depth(item["id"], inputs) + 1,
            "priority": index + 1,
            "input_id": item["id"],
            "title": item.get("title"),
            "owner": item.get("owner"),
            "affected_agents": affected_agents(item),
            "live_required": item.get("live_required"),
            "manual_required": item.get("manual_required"),
            "depends_on": item.get("depends_on", []),
            "first_command": first_command(item),
            "missing_inputs": item.get("missing_inputs", []),
        }
        for agent_id in unit["affected_agents"]:
            result.setdefault(agent_id, []).append(unit)
    for values in result.values():
        values.sort(key=lambda unit: (int(unit["wave"]), int(unit["priority"]), str(unit["input_id"])))
    return result


def count_actions(entries: list[dict[str, Any]]) -> dict[str, int]:
    actions = sorted({str(entry.get("action")) for entry in entries})
    return {action: sum(1 for entry in entries if str(entry.get("action")) == action) for action in actions}


def load_or_build_dependency_matrix(
    matrix_path: Path | None,
    open_source_stack_path: Path,
    dependency_decisions_path: Path,
) -> dict[str, Any]:
    if matrix_path is not None and matrix_path.exists():
        matrix = load_json(matrix_path)
        if matrix.get("format") != "dependency_capability_matrix_v1":
            raise ValueError(f"{matrix_path} must be a dependency_capability_matrix_v1 manifest.")
        return matrix
    return export_dependency_matrix(open_source_stack_path, dependency_decisions_path)


def load_or_build_dependency_install_plan(
    plan_path: Path | None,
    dependency_matrix_path: Path | None,
    dependency_matrix: dict[str, Any],
) -> dict[str, Any]:
    if plan_path is not None and plan_path.exists():
        plan = load_json(plan_path)
        if plan.get("format") != "dependency_install_plan_v1":
            raise ValueError(f"{plan_path} must be a dependency_install_plan_v1 manifest.")
        if plan.get("agent_filter"):
            matrix_source = dependency_matrix_path.as_posix() if dependency_matrix_path is not None else "generated"
            return export_dependency_install_plan_from_matrix(dependency_matrix, matrix_source)
        return plan
    matrix_path = dependency_matrix_path or Path("dependency_matrix.json")
    if matrix_path.exists():
        return export_dependency_install_plan(matrix_path)
    return export_dependency_install_plan_from_matrix(dependency_matrix, "generated")


def render_briefing(
    package: dict[str, Any],
    global_safety: list[str],
    subsystems: list[dict[str, Any]],
    pipeline_steps: list[dict[str, Any]],
    dependency_capabilities: list[dict[str, Any]],
    dependency_install_actions: list[dict[str, Any]],
    tool_selection_scorecards: list[dict[str, Any]],
    tool_selection_decisions: list[dict[str, Any]],
    agent_execution_units: list[dict[str, Any]],
) -> dict[str, Any]:
    return {
        "format": "agent_briefing_v1",
        "agent": {
            "id": package["id"],
            "name": package["name"],
            "status": package["status"],
            "scope": package["scope"],
        },
        "owned_paths": package["owned_paths"],
        "not_responsible_for": package["not_responsible_for"],
        "deliverables": package["deliverables"],
        "acceptance_commands": package["acceptance_commands"],
        "package_safety_boundary": package["safety_boundary"],
        "global_safety_boundary": global_safety,
        "open_source_subsystems": subsystems,
        "dependency_capabilities": dependency_capabilities,
        "dependency_state_counts": count_dependency_states(dependency_capabilities),
        "dependency_install_actions": dependency_install_actions,
        "dependency_install_action_counts": count_actions(dependency_install_actions),
        "tool_selection_scorecards": tool_selection_scorecards,
        "tool_selection_decisions": tool_selection_decisions,
        "agent_execution_units": agent_execution_units,
        "pipeline_steps": pipeline_steps,
        "handoff_rules": [
            "Work only inside owned paths unless the main agent expands scope.",
            "Prefer listed open-source tools and thin adapters over new frameworks.",
            "Preserve dry-run defaults and confidence gates.",
            "Do not add memory reads, hooks, injection, anti-cheat bypass, or network match automation.",
            "Run this agent's acceptance command before handoff.",
        ],
    }


def export_agent_briefings(
    work_packages_path: Path,
    open_source_stack_path: Path,
    out_dir: Path,
    pipeline_paths: PipelinePaths | None = None,
    dependency_decisions_path: Path = Path("dependency_decisions.json"),
    dependency_matrix_path: Path | None = Path("dependency_matrix.json"),
    dependency_install_plan_path: Path | None = Path("dependency_install_plan.json"),
) -> dict[str, Any]:
    work_packages = load_json(work_packages_path)
    open_source_stack = load_json(open_source_stack_path)
    if work_packages.get("format") != "agent_work_packages_v1":
        raise ValueError(f"{work_packages_path} must be an agent_work_packages_v1 manifest.")
    if open_source_stack.get("format") != "open_source_stack_v1":
        raise ValueError(f"{open_source_stack_path} must be an open_source_stack_v1 manifest.")

    packages = [item for item in work_packages.get("packages", []) if isinstance(item, dict)]
    global_safety = [item for item in work_packages.get("safety_boundary", []) if isinstance(item, str)]
    subsystems = subsystems_by_owner(open_source_stack)
    dependency_matrix = load_or_build_dependency_matrix(
        dependency_matrix_path, open_source_stack_path, dependency_decisions_path
    )
    dependency_entries = dependency_entries_by_owner(dependency_matrix)
    tool_selection_scorecard = export_tool_selection_scorecard_from_matrix(dependency_matrix, "generated")
    tool_selection_entries = scorecards_by_owner(tool_selection_scorecard)
    tool_selection_decision_entries = decisions_by_owner(
        export_tool_selection_decisions_from_scorecard(tool_selection_scorecard, "generated")
    )
    dependency_install_plan = load_or_build_dependency_install_plan(
        dependency_install_plan_path,
        dependency_matrix_path,
        dependency_matrix,
    )
    install_actions = install_actions_by_owner(dependency_install_plan)
    pipeline_plan = plan_offline_pipeline(pipeline_paths or PipelinePaths())
    pipeline_steps = pipeline_steps_by_owner(pipeline_plan)
    project_input_plan = export_project_input_plan(pipeline_paths or PipelinePaths())
    execution_units = execution_units_by_agent(project_input_plan)

    out_dir.mkdir(parents=True, exist_ok=True)
    entries: list[dict[str, Any]] = []
    for package in packages:
        agent_id = str(package["id"])
        briefing = render_briefing(
            package,
            global_safety,
            subsystems.get(agent_id, []),
            pipeline_steps.get(agent_id, []),
            dependency_entries.get(agent_id, []),
            install_actions.get(agent_id, []),
            tool_selection_entries.get(agent_id, []),
            tool_selection_decision_entries.get(agent_id, []),
            execution_units.get(agent_id, []),
        )
        path = out_dir / agent_filename(agent_id)
        path.write_text(json.dumps(briefing, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        entries.append(
            {
                "id": agent_id,
                "name": str(package["name"]),
                "path": path.as_posix(),
                "open_source_subsystem_count": len(briefing["open_source_subsystems"]),
                "dependency_capability_count": len(briefing["dependency_capabilities"]),
                "dependency_install_action_count": len(briefing["dependency_install_actions"]),
                "tool_selection_scorecard_count": len(briefing["tool_selection_scorecards"]),
                "tool_selection_decision_count": len(briefing["tool_selection_decisions"]),
                "agent_execution_unit_count": len(briefing["agent_execution_units"]),
                "pipeline_step_count": len(briefing["pipeline_steps"]),
                "acceptance_command_count": len(briefing["acceptance_commands"]),
            }
        )

    manifest = {
        "format": "agent_briefings_manifest_v1",
        "source_work_packages": work_packages_path.as_posix(),
        "source_open_source_stack": open_source_stack_path.as_posix(),
        "source_dependency_decisions": dependency_decisions_path.as_posix(),
        "source_dependency_matrix": dependency_matrix_path.as_posix()
        if dependency_matrix_path is not None
        else "generated",
        "source_dependency_install_plan": (
            dependency_install_plan_path.as_posix() if dependency_install_plan_path is not None else "generated"
        ),
        "source_tool_selection_scorecard": "generated",
        "source_tool_selection_decisions": "generated",
        "source_project_input_plan": "project_input_plan_v1",
        "source_pipeline_plan": "offline_pipeline_plan_v1",
        "output_dir": out_dir.as_posix(),
        "briefing_count": len(entries),
        "briefings": entries,
    }
    (out_dir / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return manifest


def main() -> None:
    args = parse_args()
    manifest = export_agent_briefings(
        args.work_packages,
        args.open_source_stack,
        args.out,
        PipelinePaths(
            config=args.config,
            recording_readiness=args.recording_readiness,
            suggested_config=args.suggested_config,
            config_suggestion=args.config_suggestion,
            config_backup=args.config_backup,
            config_apply_summary=args.config_apply_summary,
            readiness_auto_configure=args.readiness_auto_configure,
            observations_dir=args.observations,
            dataset_dir=args.dataset,
        ),
        args.dependency_decisions,
        args.dependency_matrix,
        args.dependency_install_plan,
    )
    print(f"wrote {args.out / 'manifest.json'}")
    print(f"briefings={manifest['briefing_count']}")


if __name__ == "__main__":
    main()
