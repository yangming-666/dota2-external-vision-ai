from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.export_agent_briefings import load_json
from tools.plan_offline_pipeline import PipelinePaths, plan_offline_pipeline
from tools.run_agent_acceptance import build_agent_acceptance


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Export an agent dispatch board from work packages and pipeline state."
    )
    parser.add_argument("--work-packages", type=Path, default=Path("work_packages.json"))
    parser.add_argument("--briefings", type=Path, default=Path("docs/agent_briefings/manifest.json"))
    parser.add_argument("--config", type=Path, default=Path("config.local.json"))
    parser.add_argument("--recording-readiness", type=Path, default=Path("recording_readiness.json"))
    parser.add_argument("--suggested-config", type=Path, default=Path("config.suggested.json"))
    parser.add_argument("--config-suggestion", type=Path, default=Path("config_suggestion.json"))
    parser.add_argument("--config-backup", type=Path, default=Path("config.local.json.bak"))
    parser.add_argument("--config-apply-summary", type=Path, default=Path("config_apply_summary.json"))
    parser.add_argument("--readiness-auto-configure", type=Path, default=Path("readiness_auto_configure.json"))
    parser.add_argument("--observations", type=Path, default=Path("observations"))
    parser.add_argument("--dataset", type=Path, default=Path("dataset"))
    parser.add_argument("--out", type=Path, default=Path("docs/agent_dispatch.json"))
    return parser.parse_args()


def count_by_status(steps: list[dict[str, Any]]) -> dict[str, int]:
    return {status: sum(1 for step in steps if step.get("status") == status) for status in ("done", "ready", "blocked")}


def package_by_id(work_packages: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {
        str(package["id"]): package
        for package in work_packages.get("packages", [])
        if isinstance(package, dict) and isinstance(package.get("id"), str)
    }


def steps_by_owner(pipeline_plan: dict[str, Any]) -> dict[str, list[dict[str, Any]]]:
    result: dict[str, list[dict[str, Any]]] = {}
    for step in pipeline_plan.get("steps", []):
        if isinstance(step, dict) and isinstance(step.get("owner"), str):
            result.setdefault(step["owner"], []).append(step)
    return result


def acceptance_by_agent(acceptance: dict[str, Any]) -> dict[str, list[dict[str, Any]]]:
    result: dict[str, list[dict[str, Any]]] = {}
    for item in acceptance.get("results", []):
        if isinstance(item, dict) and isinstance(item.get("agent_id"), str):
            result.setdefault(item["agent_id"], []).append(item)
    return result


def briefing_paths_by_agent(briefings_manifest: dict[str, Any] | None) -> dict[str, str]:
    if briefings_manifest is None:
        return {}
    return {
        str(item["id"]): str(item["path"])
        for item in briefings_manifest.get("briefings", [])
        if isinstance(item, dict) and isinstance(item.get("id"), str) and isinstance(item.get("path"), str)
    }


def dispatch_status(
    package: dict[str, Any], steps: list[dict[str, Any]], acceptance_items: list[dict[str, Any]]
) -> str:
    if package.get("status") == "blocked":
        return "blocked"
    if any(item.get("safe_to_execute") is False for item in acceptance_items):
        return "needs_acceptance_review"
    if any(step.get("status") == "ready" for step in steps):
        return "ready"
    if steps and all(step.get("status") == "done" for step in steps):
        return "pipeline_done"
    return "waiting"


def export_agent_dispatch(
    work_packages_path: Path,
    briefings_path: Path | None,
    out_path: Path,
    pipeline_paths: PipelinePaths | None = None,
) -> dict[str, Any]:
    work_packages = load_json(work_packages_path)
    if work_packages.get("format") != "agent_work_packages_v1":
        raise ValueError(f"{work_packages_path} must be an agent_work_packages_v1 manifest.")
    briefings_manifest = load_json(briefings_path) if briefings_path is not None and briefings_path.exists() else None
    pipeline_plan = plan_offline_pipeline(pipeline_paths or PipelinePaths())
    acceptance_plan = build_agent_acceptance(work_packages_path)

    packages = package_by_id(work_packages)
    grouped_steps = steps_by_owner(pipeline_plan)
    grouped_acceptance = acceptance_by_agent(acceptance_plan)
    briefing_paths = briefing_paths_by_agent(briefings_manifest)

    agents: list[dict[str, Any]] = []
    for agent_id in sorted(packages):
        package = packages[agent_id]
        steps = grouped_steps.get(agent_id, [])
        acceptance_items = grouped_acceptance.get(agent_id, [])
        ready_steps = [step for step in steps if step.get("status") == "ready"]
        agents.append(
            {
                "id": agent_id,
                "name": str(package.get("name", "")),
                "package_status": str(package.get("status", "")),
                "dispatch_status": dispatch_status(package, steps, acceptance_items),
                "briefing_path": briefing_paths.get(agent_id),
                "pipeline_counts": count_by_status(steps),
                "ready_pipeline_steps": [
                    {
                        "id": step["id"],
                        "description": step["description"],
                        "command": step["command"],
                    }
                    for step in ready_steps
                ],
                "acceptance": {
                    "command_count": len(acceptance_items),
                    "safe_command_count": sum(1 for item in acceptance_items if item.get("safe_to_execute") is True),
                    "commands": [
                        {
                            "command": item["command"],
                            "safe_to_execute": item["safe_to_execute"],
                            "status": item["status"],
                        }
                        for item in acceptance_items
                    ],
                },
            }
        )

    status_counts = {
        status: sum(1 for agent in agents if agent["dispatch_status"] == status)
        for status in sorted({agent["dispatch_status"] for agent in agents})
    }
    board = {
        "format": "agent_dispatch_board_v1",
        "source_work_packages": work_packages_path.as_posix(),
        "source_briefings": briefings_path.as_posix() if briefings_path is not None else None,
        "source_pipeline_plan": "offline_pipeline_plan_v1",
        "agent_count": len(agents),
        "status_counts": status_counts,
        "next_ready_agents": [agent["id"] for agent in agents if agent["dispatch_status"] == "ready"],
        "agents": agents,
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(board, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return board


def main() -> None:
    args = parse_args()
    board = export_agent_dispatch(
        args.work_packages,
        args.briefings,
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
    )
    print(f"wrote {args.out}")
    print(f"agents={board['agent_count']}")
    print(f"next_ready={','.join(board['next_ready_agents'])}")


if __name__ == "__main__":
    main()
