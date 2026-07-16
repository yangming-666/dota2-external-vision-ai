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
from tools.plan_offline_pipeline import PipelinePaths
from tools.prepare_agent_dependencies import prepare_agent_dependencies
from tools.refresh_agent_artifacts import refresh_agent_artifacts
from tools.run_agent_acceptance import build_agent_acceptance, is_safe_acceptance_command
from tools.run_pipeline_step import run_pipeline_steps

READY_AGENT_RUN_FORMAT = "ready_agent_run_v1"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Plan or execute the next safe action for a ready agent.")
    parser.add_argument("--runbook", type=Path, default=Path("docs/agent_runbook.json"))
    parser.add_argument("--work-packages", type=Path, default=Path("work_packages.json"))
    parser.add_argument("--open-source-stack", type=Path, default=Path("open_source_stack.json"))
    parser.add_argument("--dependency-decisions", type=Path, default=Path("dependency_decisions.json"))
    parser.add_argument("--dependency-plan", type=Path, default=Path("dependency_install_plan.json"))
    parser.add_argument("--dependency-matrix", type=Path, default=Path("dependency_matrix.json"))
    parser.add_argument("--agent", type=str, default=None, help="Agent id to run. Defaults to first ready agent.")
    parser.add_argument("--execute", action="store_true", help="Actually execute safe ready actions.")
    parser.add_argument("--refresh", action="store_true", help="Refresh generated agent artifacts after the action.")
    parser.add_argument(
        "--allow-waiting", action="store_true", help="Return a waiting agent action instead of failing."
    )
    parser.add_argument("--config", type=Path, default=Path("config.local.json"))
    parser.add_argument("--environment-check", type=Path, default=Path("environment_check.json"))
    parser.add_argument("--code-quality", type=Path, default=Path("code_quality.json"))
    parser.add_argument("--recording-readiness", type=Path, default=Path("recording_readiness.json"))
    parser.add_argument("--suggested-config", type=Path, default=Path("config.suggested.json"))
    parser.add_argument("--config-suggestion", type=Path, default=Path("config_suggestion.json"))
    parser.add_argument("--config-backup", type=Path, default=Path("config.local.json.bak"))
    parser.add_argument("--config-apply-summary", type=Path, default=Path("config_apply_summary.json"))
    parser.add_argument("--readiness-auto-configure", type=Path, default=Path("readiness_auto_configure.json"))
    parser.add_argument("--observations", type=Path, default=Path("observations"))
    parser.add_argument("--dataset", type=Path, default=Path("dataset"))
    parser.add_argument("--out", type=Path, default=None)
    return parser.parse_args()


def paths_from_args(args: argparse.Namespace) -> PipelinePaths:
    return PipelinePaths(
        config=args.config,
        environment_check=args.environment_check,
        code_quality=args.code_quality,
        recording_readiness=args.recording_readiness,
        suggested_config=args.suggested_config,
        config_suggestion=args.config_suggestion,
        config_backup=args.config_backup,
        config_apply_summary=args.config_apply_summary,
        readiness_auto_configure=args.readiness_auto_configure,
        observations_dir=args.observations,
        dataset_dir=args.dataset,
    )


def agents_by_id(runbook: dict[str, Any]) -> dict[str, dict[str, Any]]:
    agents = runbook.get("agents")
    if not isinstance(agents, list):
        return {}
    return {str(agent["id"]): agent for agent in agents if isinstance(agent, dict) and isinstance(agent.get("id"), str)}


def select_agent(runbook: dict[str, Any], agent_id: str | None, allow_waiting: bool = False) -> dict[str, Any]:
    agents = agents_by_id(runbook)
    if agent_id is not None:
        if agent_id not in agents:
            raise ValueError(f"unknown agent id: {agent_id}")
        agent = agents[agent_id]
        action = agent.get("recommended_action") if isinstance(agent.get("recommended_action"), dict) else {}
        if action.get("status") == "ready" or allow_waiting:
            return agent
        raise ValueError(f"agent {agent_id} is not ready; pass --allow-waiting to inspect its action.")

    ready_agents = runbook.get("ready_agents")
    if isinstance(ready_agents, list) and ready_agents:
        ready_candidates = [agents[str(agent)] for agent in ready_agents if str(agent) in agents]
        for preferred_kind in ("run_pipeline_step", "prepare_dependencies", "acceptance_or_idle"):
            for candidate in ready_candidates:
                action = (
                    candidate.get("recommended_action") if isinstance(candidate.get("recommended_action"), dict) else {}
                )
                if action.get("kind") == preferred_kind:
                    return candidate
        if ready_candidates:
            return ready_candidates[0]
    if allow_waiting and agents:
        return agents[sorted(agents)[0]]
    raise ValueError("no ready agent is available.")


def blocked_or_waiting_result(agent: dict[str, Any], execute: bool) -> dict[str, Any]:
    action = agent.get("recommended_action") if isinstance(agent.get("recommended_action"), dict) else {}
    return {
        "format": READY_AGENT_RUN_FORMAT,
        "execute": execute,
        "valid": True,
        "agent": {
            "id": agent.get("id"),
            "name": agent.get("name"),
            "dispatch_status": agent.get("dispatch_status"),
        },
        "action": action,
        "action_safe_to_execute": False,
        "execution": None,
        "status": str(action.get("status", "waiting")),
        "reason": action.get("reason", "Agent has no ready executable action."),
    }


def run_agent_action(
    *,
    runbook_path: Path,
    work_packages_path: Path,
    pipeline_paths: PipelinePaths,
    agent_id: str | None = None,
    execute: bool = False,
    allow_waiting: bool = False,
    pipeline_runner=run_pipeline_steps,
    acceptance_builder=build_agent_acceptance,
    dependency_preparer=prepare_agent_dependencies,
    artifact_refresher=refresh_agent_artifacts,
    dependency_plan_path: Path = Path("dependency_install_plan.json"),
    dependency_matrix_path: Path = Path("dependency_matrix.json"),
    open_source_stack_path: Path = Path("open_source_stack.json"),
    dependency_decisions_path: Path = Path("dependency_decisions.json"),
    refresh: bool = False,
) -> dict[str, Any]:
    runbook = load_json(runbook_path)
    if runbook.get("format") != "agent_runbook_v1":
        raise ValueError(f"{runbook_path} must be an agent_runbook_v1 manifest.")
    agent = select_agent(runbook, agent_id, allow_waiting=allow_waiting)
    action = agent.get("recommended_action") if isinstance(agent.get("recommended_action"), dict) else {}
    kind = action.get("kind")

    if action.get("status") != "ready":
        return blocked_or_waiting_result(agent, execute)

    safe = False
    execution: dict[str, Any] | None = None
    if kind == "run_pipeline_step":
        step_id = action.get("id")
        if not isinstance(step_id, str):
            raise ValueError(f"agent {agent.get('id')} has a ready pipeline action without a step id.")
        command = str(action.get("command", ""))
        safe = is_safe_acceptance_command(command)
        execution = pipeline_runner(pipeline_paths, step_ids=[step_id], execute=execute) if safe else None
    elif kind == "acceptance_or_idle":
        command = str(action.get("command", ""))
        safe = is_safe_acceptance_command(command)
        execution = acceptance_builder(work_packages_path, [str(agent["id"])], execute=execute) if safe else None
    elif kind == "prepare_dependencies":
        command = str(action.get("command", ""))
        safe = is_safe_acceptance_command(command)
        execution = (
            dependency_preparer(
                plan_path=dependency_plan_path,
                matrix_path=dependency_matrix_path,
                agent_ids=[str(agent["id"])],
                execute=execute,
            )
            if safe
            else None
        )
    else:
        return blocked_or_waiting_result(agent, execute)

    artifact_refresh: dict[str, Any] | None = None
    if refresh:
        artifact_refresh = artifact_refresher(
            work_packages_path=work_packages_path,
            open_source_stack_path=open_source_stack_path,
            dependency_decisions_path=dependency_decisions_path,
            agent_tasks_dir=Path("docs/agent_tasks"),
            agent_briefings_dir=Path("docs/agent_briefings"),
            agent_dispatch_path=Path("docs/agent_dispatch.json"),
            agent_handoffs_dir=Path("docs/agent_handoffs"),
            pipeline_paths=pipeline_paths,
        )

    valid = safe and (execution is None or execution.get("valid") is True)
    if artifact_refresh is not None and artifact_refresh.get("valid") is not True:
        valid = False
    return {
        "format": READY_AGENT_RUN_FORMAT,
        "execute": execute,
        "refresh": refresh,
        "valid": valid,
        "agent": {
            "id": agent.get("id"),
            "name": agent.get("name"),
            "dispatch_status": agent.get("dispatch_status"),
        },
        "action": action,
        "action_safe_to_execute": safe,
        "execution": execution,
        "artifact_refresh": artifact_refresh,
        "status": "executed" if execute and execution is not None else "planned",
        "reason": action.get("reason"),
    }


def main() -> None:
    args = parse_args()
    summary = run_agent_action(
        runbook_path=args.runbook,
        work_packages_path=args.work_packages,
        open_source_stack_path=args.open_source_stack,
        dependency_decisions_path=args.dependency_decisions,
        pipeline_paths=paths_from_args(args),
        agent_id=args.agent,
        execute=args.execute,
        allow_waiting=args.allow_waiting,
        dependency_plan_path=args.dependency_plan,
        dependency_matrix_path=args.dependency_matrix,
        refresh=args.refresh,
    )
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
