from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.export_dependency_matrix import export_dependency_matrix
from tools.plan_offline_pipeline import PipelinePaths, plan_offline_pipeline
from tools.run_agent_acceptance import build_agent_acceptance

AUDIT_FORMAT = "project_progress_audit_v1"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Audit project progress across agents, subsystems, dependencies, and pipeline gates."
    )
    parser.add_argument("--work-packages", type=Path, default=Path("work_packages.json"))
    parser.add_argument("--open-source-stack", type=Path, default=Path("open_source_stack.json"))
    parser.add_argument("--dependency-decisions", type=Path, default=Path("dependency_decisions.json"))
    parser.add_argument("--config", type=Path, default=Path("config.local.json"))
    parser.add_argument("--observations", type=Path, default=Path("observations"))
    parser.add_argument("--dataset", type=Path, default=Path("dataset"))
    parser.add_argument("--out", type=Path, default=None)
    parser.add_argument("--markdown", type=Path, default=None)
    return parser.parse_args()


def load_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict):
        raise ValueError(f"{path} must contain a JSON object.")
    return data


def packages_by_id(work_packages: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {
        str(item["id"]): item
        for item in work_packages.get("packages", [])
        if isinstance(item, dict) and isinstance(item.get("id"), str)
    }


def subsystems_by_owner(stack: dict[str, Any]) -> dict[str, list[dict[str, Any]]]:
    result: dict[str, list[dict[str, Any]]] = {}
    for subsystem in stack.get("subsystems", []):
        if isinstance(subsystem, dict) and isinstance(subsystem.get("owner"), str):
            result.setdefault(subsystem["owner"], []).append(subsystem)
    return result


def pipeline_by_owner(plan: dict[str, Any]) -> dict[str, list[dict[str, Any]]]:
    result: dict[str, list[dict[str, Any]]] = {}
    for step in plan.get("steps", []):
        if isinstance(step, dict) and isinstance(step.get("owner"), str):
            result.setdefault(step["owner"], []).append(step)
    return result


def dependencies_by_owner(matrix: dict[str, Any]) -> dict[str, list[dict[str, Any]]]:
    result: dict[str, list[dict[str, Any]]] = {}
    for entry in matrix.get("entries", []):
        if isinstance(entry, dict) and isinstance(entry.get("owner"), str):
            result.setdefault(entry["owner"], []).append(entry)
    return result


def count_states(items: list[dict[str, Any]], field: str) -> dict[str, int]:
    states = sorted({str(item.get(field)) for item in items})
    return {state: sum(1 for item in items if str(item.get(field)) == state) for state in states}


def issue(severity: str, code: str, message: str, owner: str | None = None) -> dict[str, Any]:
    item: dict[str, Any] = {"severity": severity, "code": code, "message": message}
    if owner is not None:
        item["owner"] = owner
    return item


def agent_summary(
    agent_id: str,
    package: dict[str, Any],
    subsystems: list[dict[str, Any]],
    pipeline_steps: list[dict[str, Any]],
    dependencies: list[dict[str, Any]],
    acceptance_items: list[dict[str, Any]],
) -> dict[str, Any]:
    ready_steps = [step for step in pipeline_steps if step.get("status") == "ready"]
    blocked_steps = [step for step in pipeline_steps if step.get("status") == "blocked"]
    dependency_blockers = [
        {
            "subsystem_id": entry.get("subsystem_id"),
            "state": entry.get("state"),
            "blocked_until": entry.get("blocked_until", []),
            "missing_python_modules": entry.get("missing_python_modules", []),
        }
        for entry in dependencies
        if str(entry.get("state")) not in {"ready"}
    ]
    return {
        "id": agent_id,
        "name": package.get("name"),
        "package_status": package.get("status"),
        "subsystem_count": len(subsystems),
        "deliverable_count": len(package.get("deliverables", []))
        if isinstance(package.get("deliverables"), list)
        else 0,
        "acceptance_command_count": len(acceptance_items),
        "safe_acceptance_command_count": sum(1 for item in acceptance_items if item.get("safe_to_execute") is True),
        "pipeline_counts": count_states(pipeline_steps, "status") if pipeline_steps else {},
        "ready_steps": [{"id": step.get("id"), "command": step.get("command")} for step in ready_steps],
        "blocked_steps": [
            {"id": step.get("id"), "missing_inputs": step.get("missing_inputs", [])} for step in blocked_steps
        ],
        "dependency_counts": count_states(dependencies, "state") if dependencies else {},
        "dependency_blockers": dependency_blockers,
    }


def audit_project_progress(
    work_packages_path: Path,
    open_source_stack_path: Path,
    dependency_decisions_path: Path,
    pipeline_paths: PipelinePaths,
) -> dict[str, Any]:
    work_packages = load_json(work_packages_path)
    stack = load_json(open_source_stack_path)
    if work_packages.get("format") != "agent_work_packages_v1":
        raise ValueError(f"{work_packages_path} must be an agent_work_packages_v1 manifest.")
    if stack.get("format") != "open_source_stack_v1":
        raise ValueError(f"{open_source_stack_path} must be an open_source_stack_v1 manifest.")

    packages = packages_by_id(work_packages)
    subsystem_groups = subsystems_by_owner(stack)
    matrix = export_dependency_matrix(open_source_stack_path, dependency_decisions_path)
    dependency_groups = dependencies_by_owner(matrix)
    plan = plan_offline_pipeline(pipeline_paths)
    pipeline_groups = pipeline_by_owner(plan)
    acceptance = build_agent_acceptance(work_packages_path)
    acceptance_groups: dict[str, list[dict[str, Any]]] = {}
    for item in acceptance.get("results", []):
        if isinstance(item, dict) and isinstance(item.get("agent_id"), str):
            acceptance_groups.setdefault(item["agent_id"], []).append(item)

    issues: list[dict[str, Any]] = []
    for agent_id in packages:
        if not subsystem_groups.get(agent_id):
            issues.append(
                issue("warning", "agent_without_subsystems", "agent owns no open-source stack subsystem", agent_id)
            )
        if not acceptance_groups.get(agent_id):
            issues.append(issue("error", "agent_without_acceptance", "agent has no acceptance command", agent_id))
        if any(item.get("safe_to_execute") is not True for item in acceptance_groups.get(agent_id, [])):
            issues.append(issue("error", "unsafe_acceptance", "agent has an unsafe acceptance command", agent_id))

    for subsystem in stack.get("subsystems", []):
        if not isinstance(subsystem, dict):
            continue
        subsystem_id = subsystem.get("id")
        owner = str(subsystem.get("owner"))
        if owner not in packages:
            issues.append(
                issue("error", "subsystem_unknown_owner", f"subsystem {subsystem_id} references unknown owner", owner)
            )
        if not subsystem.get("primary_tools"):
            issues.append(
                issue("error", "subsystem_without_tools", f"subsystem {subsystem_id} has no primary tools", owner)
            )
        if not subsystem.get("do_not_build"):
            issues.append(
                issue(
                    "warning",
                    "subsystem_without_do_not_build",
                    f"subsystem {subsystem_id} has no do_not_build boundary",
                    owner,
                )
            )

    agents = [
        agent_summary(
            agent_id,
            packages[agent_id],
            subsystem_groups.get(agent_id, []),
            pipeline_groups.get(agent_id, []),
            dependency_groups.get(agent_id, []),
            acceptance_groups.get(agent_id, []),
        )
        for agent_id in sorted(packages)
    ]
    error_count = sum(1 for item in issues if item["severity"] == "error")
    warning_count = sum(1 for item in issues if item["severity"] == "warning")
    return {
        "format": AUDIT_FORMAT,
        "valid": error_count == 0,
        "source_work_packages": work_packages_path.as_posix(),
        "source_open_source_stack": open_source_stack_path.as_posix(),
        "source_dependency_decisions": dependency_decisions_path.as_posix(),
        "agent_count": len(agents),
        "subsystem_count": len(stack.get("subsystems", [])) if isinstance(stack.get("subsystems"), list) else 0,
        "pipeline_counts": plan.get("counts", {}),
        "dependency_state_counts": matrix.get("state_counts", {}),
        "next_ready": plan.get("next_ready", []),
        "error_count": error_count,
        "warning_count": warning_count,
        "issues": issues,
        "agents": agents,
    }


def render_markdown(summary: dict[str, Any]) -> str:
    lines = [
        "# Project Progress Audit",
        "",
        f"- Format: `{summary['format']}`",
        f"- Valid: `{str(summary.get('valid')).lower()}`",
        f"- Agents: {summary.get('agent_count')}",
        f"- Subsystems: {summary.get('subsystem_count')}",
        f"- Next ready: {', '.join(summary.get('next_ready', [])) or 'none'}",
        "",
        "## Pipeline",
        "",
    ]
    pipeline_counts = summary.get("pipeline_counts", {})
    if isinstance(pipeline_counts, dict):
        lines.extend([f"- {key}: {value}" for key, value in sorted(pipeline_counts.items())])
    lines.extend(["", "## Dependency States", ""])
    dependency_counts = summary.get("dependency_state_counts", {})
    if isinstance(dependency_counts, dict):
        lines.extend([f"- {key}: {value}" for key, value in sorted(dependency_counts.items())])
    lines.extend(
        [
            "",
            "## Agents",
            "",
            "| Agent | Subsystems | Deliverables | Ready Steps | Blocked Steps | Dependency Blockers |",
            "| --- | ---: | ---: | ---: | ---: | ---: |",
        ]
    )
    for agent in summary.get("agents", []):
        ready_steps = agent.get("ready_steps", []) if isinstance(agent, dict) else []
        blocked_steps = agent.get("blocked_steps", []) if isinstance(agent, dict) else []
        dependency_blockers = agent.get("dependency_blockers", []) if isinstance(agent, dict) else []
        lines.append(
            "| "
            f"{agent.get('id')} {agent.get('name')} | "
            f"{agent.get('subsystem_count')} | "
            f"{agent.get('deliverable_count')} | "
            f"{len(ready_steps)} | "
            f"{len(blocked_steps)} | "
            f"{len(dependency_blockers)} |"
        )
    issues = summary.get("issues", [])
    if isinstance(issues, list) and issues:
        lines.extend(["", "## Issues", ""])
        for item in issues:
            if isinstance(item, dict):
                owner = f" `{item.get('owner')}`" if item.get("owner") else ""
                lines.append(f"- `{item.get('severity')}`{owner} `{item.get('code')}`: {item.get('message')}")
    lines.append("")
    return "\n".join(lines)


def main() -> None:
    args = parse_args()
    summary = audit_project_progress(
        args.work_packages,
        args.open_source_stack,
        args.dependency_decisions,
        PipelinePaths(config=args.config, observations_dir=args.observations, dataset_dir=args.dataset),
    )
    text = json.dumps(summary, ensure_ascii=False, indent=2)
    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text + "\n", encoding="utf-8")
        print(f"wrote {args.out}")
    else:
        print(text)
    if args.markdown is not None:
        args.markdown.parent.mkdir(parents=True, exist_ok=True)
        args.markdown.write_text(render_markdown(summary), encoding="utf-8")
        print(f"wrote {args.markdown}")
    raise SystemExit(0 if summary["valid"] else 1)


if __name__ == "__main__":
    main()
