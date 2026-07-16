from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.audit_project_progress import audit_project_progress
from tools.plan_offline_pipeline import PipelinePaths

BACKLOG_FORMAT = "agent_backlog_v1"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Export a per-agent backlog from project progress audit.")
    parser.add_argument("--work-packages", type=Path, default=Path("work_packages.json"))
    parser.add_argument("--open-source-stack", type=Path, default=Path("open_source_stack.json"))
    parser.add_argument("--dependency-decisions", type=Path, default=Path("dependency_decisions.json"))
    parser.add_argument("--config", type=Path, default=Path("config.local.json"))
    parser.add_argument("--observations", type=Path, default=Path("observations"))
    parser.add_argument("--dataset", type=Path, default=Path("dataset"))
    parser.add_argument("--out", type=Path, default=Path("docs/agent_backlog.json"))
    parser.add_argument("--markdown", type=Path, default=Path("docs/agent_backlog.md"))
    return parser.parse_args()


def task(kind: str, agent: dict[str, Any], title: str, detail: dict[str, Any], priority: int) -> dict[str, Any]:
    return {
        "kind": kind,
        "agent_id": agent.get("id"),
        "agent_name": agent.get("name"),
        "title": title,
        "priority": priority,
        "detail": detail,
    }


def build_agent_tasks(agent: dict[str, Any]) -> list[dict[str, Any]]:
    tasks: list[dict[str, Any]] = []
    for step in agent.get("ready_steps", []):
        if isinstance(step, dict):
            tasks.append(
                task(
                    "ready_pipeline_step",
                    agent,
                    str(step.get("id")),
                    {"command": step.get("command")},
                    100,
                )
            )
    for step in agent.get("blocked_steps", []):
        if isinstance(step, dict):
            missing = step.get("missing_inputs")
            if not isinstance(missing, list):
                missing = []
            tasks.append(
                task(
                    "blocked_pipeline_step",
                    agent,
                    str(step.get("id")),
                    {"missing_inputs": missing},
                    50,
                )
            )
    for blocker in agent.get("dependency_blockers", []):
        if isinstance(blocker, dict):
            state = str(blocker.get("state"))
            priority = 70 if state in {"blocked_by_project_inputs", "blocked_by_missing_python_modules"} else 40
            tasks.append(
                task(
                    "dependency_blocker",
                    agent,
                    str(blocker.get("subsystem_id")),
                    {
                        "state": state,
                        "blocked_until": blocker.get("blocked_until", []),
                        "missing_python_modules": blocker.get("missing_python_modules", []),
                    },
                    priority,
                )
            )
    return sorted(tasks, key=lambda item: (-int(item["priority"]), str(item["agent_id"]), str(item["title"])))


def export_agent_backlog(
    work_packages_path: Path,
    open_source_stack_path: Path,
    dependency_decisions_path: Path,
    pipeline_paths: PipelinePaths,
) -> dict[str, Any]:
    audit = audit_project_progress(
        work_packages_path, open_source_stack_path, dependency_decisions_path, pipeline_paths
    )
    agents: list[dict[str, Any]] = []
    all_tasks: list[dict[str, Any]] = []
    for agent in audit.get("agents", []):
        if not isinstance(agent, dict):
            continue
        tasks = build_agent_tasks(agent)
        all_tasks.extend(tasks)
        agents.append(
            {
                "id": agent.get("id"),
                "name": agent.get("name"),
                "task_count": len(tasks),
                "ready_task_count": sum(1 for item in tasks if item["kind"] == "ready_pipeline_step"),
                "blocked_task_count": sum(1 for item in tasks if item["kind"] != "ready_pipeline_step"),
                "tasks": tasks,
            }
        )
    return {
        "format": BACKLOG_FORMAT,
        "source_progress_audit": audit.get("format"),
        "valid": audit.get("valid") is True,
        "agent_count": len(agents),
        "task_count": len(all_tasks),
        "ready_task_count": sum(1 for item in all_tasks if item["kind"] == "ready_pipeline_step"),
        "blocked_task_count": sum(1 for item in all_tasks if item["kind"] != "ready_pipeline_step"),
        "agents": agents,
    }


def render_markdown(backlog: dict[str, Any]) -> str:
    lines = [
        "# Agent Backlog",
        "",
        f"- Format: `{backlog['format']}`",
        f"- Valid: `{str(backlog.get('valid')).lower()}`",
        f"- Tasks: {backlog.get('task_count')}",
        f"- Ready tasks: {backlog.get('ready_task_count')}",
        f"- Blocked tasks: {backlog.get('blocked_task_count')}",
        "",
        "| Agent | Kind | Task | Priority | Detail |",
        "| --- | --- | --- | ---: | --- |",
    ]
    rows: list[dict[str, Any]] = []
    for agent in backlog.get("agents", []):
        if isinstance(agent, dict):
            rows.extend(item for item in agent.get("tasks", []) if isinstance(item, dict))
    for item in sorted(
        rows, key=lambda value: (-int(value.get("priority", 0)), str(value.get("agent_id")), str(value.get("title")))
    ):
        detail = item.get("detail", {})
        if isinstance(detail, dict) and detail.get("command"):
            detail_text = str(detail["command"])
        elif isinstance(detail, dict) and detail.get("missing_inputs"):
            detail_text = ", ".join(str(value) for value in detail["missing_inputs"])
        elif isinstance(detail, dict) and detail.get("blocked_until"):
            detail_text = ", ".join(str(value) for value in detail["blocked_until"])
        elif isinstance(detail, dict) and detail.get("missing_python_modules"):
            detail_text = ", ".join(str(value) for value in detail["missing_python_modules"])
        else:
            detail_text = ""
        lines.append(
            f"| {item.get('agent_id')} {item.get('agent_name')} | {item.get('kind')} | {item.get('title')} | {item.get('priority')} | {detail_text} |"
        )
    lines.append("")
    return "\n".join(lines)


def main() -> None:
    args = parse_args()
    backlog = export_agent_backlog(
        args.work_packages,
        args.open_source_stack,
        args.dependency_decisions,
        PipelinePaths(config=args.config, observations_dir=args.observations, dataset_dir=args.dataset),
    )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(backlog, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    args.markdown.parent.mkdir(parents=True, exist_ok=True)
    args.markdown.write_text(render_markdown(backlog), encoding="utf-8")
    print(f"wrote {args.out}")
    print(f"wrote {args.markdown}")
    raise SystemExit(0 if backlog["valid"] else 1)


if __name__ == "__main__":
    main()
