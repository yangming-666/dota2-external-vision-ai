from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.export_agent_briefings import load_json
from tools.plan_offline_pipeline import PipelinePaths, plan_offline_pipeline
from tools.run_agent_acceptance import is_safe_acceptance_command

NEXT_ACTION_FORMAT = "project_next_action_v1"
LIVE_READINESS_QUEUE_COMMAND = "python tools/run_agent_execution_queue.py --group live_readiness --execute --refresh"
LIVE_READINESS_PROBE_COMMAND = (
    "python tools/run_agent_execution_queue.py --group live_readiness --execute --refresh --live-timeout 30 --live-probe"
)
ACCEPTANCE_VALIDATION_QUEUE_COMMAND = (
    "python tools/run_agent_execution_queue.py --group acceptance_validation --execute --refresh"
)
LIVE_READINESS_STEP_IDS = {"auto_configure_readiness", "check_recording_readiness"}

STEP_PRIORITY = {
    "auto_configure_readiness": 100,
    "record_observations": 110,
    "suggest_config_from_readiness": 80,
    "apply_config_suggestion": 75,
    "check_recording_readiness": 70,
    "code_quality_check": 65,
    "environment_check": 60,
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Show the next recommended project action from current pipeline state."
    )
    parser.add_argument("--work-packages", type=Path, default=Path("work_packages.json"))
    parser.add_argument("--config", type=Path, default=Path("config.local.json"))
    parser.add_argument("--environment-check", type=Path, default=Path("environment_check.json"))
    parser.add_argument("--code-quality", type=Path, default=Path("code_quality.json"))
    parser.add_argument("--recording-readiness", type=Path, default=Path("recording_readiness.json"))
    parser.add_argument("--suggested-config", type=Path, default=Path("config.suggested.json"))
    parser.add_argument("--config-suggestion", type=Path, default=Path("config_suggestion.json"))
    parser.add_argument("--config-backup", type=Path, default=Path("config.local.json.bak"))
    parser.add_argument("--config-apply-summary", type=Path, default=Path("config_apply_summary.json"))
    parser.add_argument("--readiness-auto-configure", type=Path, default=Path("readiness_auto_configure.json"))
    parser.add_argument("--live-readiness-status", type=Path, default=Path("live_readiness_status.json"))
    parser.add_argument("--agent-execution-queue", type=Path, default=Path("docs/agent_execution_queue.json"))
    parser.add_argument("--acceptance-run", type=Path, default=Path("agent_acceptance_validation_run.json"))
    parser.add_argument("--observations", type=Path, default=Path("observations"))
    parser.add_argument("--dataset", type=Path, default=Path("dataset"))
    parser.add_argument("--out", type=Path, default=None)
    parser.add_argument("--markdown", action="store_true", help="Print a short human-readable summary.")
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


def package_names(work_packages: dict[str, Any]) -> dict[str, str]:
    packages = work_packages.get("packages", [])
    if not isinstance(packages, list):
        return {}
    return {
        str(package["id"]): str(package.get("name", ""))
        for package in packages
        if isinstance(package, dict) and isinstance(package.get("id"), str)
    }


def step_rank(step: dict[str, Any]) -> tuple[int, str]:
    return (STEP_PRIORITY.get(str(step.get("id")), 10), str(step.get("id", "")))


def blocked_summary(steps: list[dict[str, Any]], limit: int = 8) -> list[dict[str, Any]]:
    blocked = [step for step in steps if step.get("status") == "blocked"]
    items: list[dict[str, Any]] = []
    for step in blocked[:limit]:
        missing = step.get("missing_inputs")
        if not isinstance(missing, list):
            missing = []
        items.append(
            {
                "id": step.get("id"),
                "owner": step.get("owner"),
                "description": step.get("description"),
                "missing_inputs": missing,
            }
        )
    return items


def load_live_readiness_status(path: Path | None) -> dict[str, Any] | None:
    if path is None or not path.exists():
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path} must contain a JSON object.")
    if data.get("format") != "live_readiness_status_v1":
        return None
    return data


def load_agent_execution_queue(path: Path | None) -> dict[str, Any] | None:
    if path is None or not path.exists():
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path} must contain a JSON object.")
    if data.get("format") != "agent_execution_queue_v1":
        return None
    return data


def load_acceptance_run(path: Path | None) -> dict[str, Any] | None:
    if path is None or not path.exists():
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path} must contain a JSON object.")
    if data.get("format") != "agent_execution_queue_run_v1" or data.get("group") != "acceptance_validation":
        return None
    return data


def acceptance_run_summary(run: dict[str, Any] | None) -> dict[str, Any] | None:
    if not isinstance(run, dict):
        return None
    results = run.get("results")
    if not isinstance(results, list):
        results = []
    passed_agents = [
        str(item.get("agent_id"))
        for item in results
        if isinstance(item, dict) and item.get("valid") is True and isinstance(item.get("agent_id"), str)
    ]
    failed_agents = [
        str(item.get("agent_id"))
        for item in results
        if isinstance(item, dict) and item.get("valid") is False and isinstance(item.get("agent_id"), str)
    ]
    command_count = 0
    for item in results:
        if not isinstance(item, dict):
            continue
        result = item.get("result")
        if isinstance(result, dict):
            command_count += int(result.get("command_count", 0))
    return {
        "valid": run.get("valid") is True,
        "execute": run.get("execute") is True,
        "selected_count": run.get("selected_count"),
        "passed_agent_count": len(passed_agents),
        "failed_agent_count": len(failed_agents),
        "command_count": command_count,
        "passed_agents": sorted(passed_agents),
        "failed_agents": sorted(failed_agents),
    }


def queue_group(queue: dict[str, Any] | None, group_id: str) -> dict[str, Any] | None:
    if not isinstance(queue, dict):
        return None
    groups = queue.get("parallel_groups")
    if not isinstance(groups, list):
        return None
    for group in groups:
        if isinstance(group, dict) and group.get("id") == group_id:
            return group
    return None


def while_waiting_actions(queue: dict[str, Any] | None) -> list[dict[str, Any]]:
    actions: list[dict[str, Any]] = []
    acceptance_group = queue_group(queue, "acceptance_validation")
    if isinstance(acceptance_group, dict) and int(acceptance_group.get("agent_count", 0)) > 0:
        actions.append(
            {
                "id": "acceptance_validation",
                "description": acceptance_group.get("description"),
                "command": ACCEPTANCE_VALIDATION_QUEUE_COMMAND,
                "safe_to_execute": is_safe_acceptance_command(ACCEPTANCE_VALIDATION_QUEUE_COMMAND),
                "agent_count": acceptance_group.get("agent_count"),
                "live_required": False,
                "manual_required": False,
                "reason": "Run local per-agent acceptance checks while waiting for Dota 2 live readiness.",
            }
        )
    return actions


def summarize_live_readiness_status(status: dict[str, Any] | None) -> dict[str, Any] | None:
    if not isinstance(status, dict):
        return None
    display = status.get("display")
    hud = status.get("hud")
    auto_configure = status.get("auto_configure")
    screen_phase = status.get("screen_phase")
    window_diagnostics = status.get("window_diagnostics")
    window_found = status.get("window_found") is True
    return {
        "ready": status.get("ready") is True,
        "status": status.get("status"),
        "phase": status.get("phase"),
        "screen_phase": screen_phase if window_found and isinstance(screen_phase, dict) else None,
        "reason": status.get("reason"),
        "operator_next_action": status.get("operator_next_action"),
        "window_found": window_found,
        "window_diagnostics": window_diagnostics if isinstance(window_diagnostics, dict) else None,
        "monitor_count": display.get("monitor_count") if isinstance(display, dict) else None,
        "hud_detected": hud.get("detected") if isinstance(hud, dict) else None,
        "hud_stable_frames": hud.get("stable_frames") if isinstance(hud, dict) else None,
        "project_input_command_waits_forever": status.get("project_input_command_waits_forever") is True,
        "auto_configure_status": auto_configure.get("status") if isinstance(auto_configure, dict) else None,
        "auto_configure_final_phase": auto_configure.get("final_phase") if isinstance(auto_configure, dict) else None,
    }


def build_next_action(
    work_packages_path: Path,
    paths: PipelinePaths,
    live_readiness_status_path: Path | None = None,
    agent_execution_queue_path: Path | None = None,
    acceptance_run_path: Path | None = None,
) -> dict[str, Any]:
    work_packages = load_json(work_packages_path)
    if work_packages.get("format") != "agent_work_packages_v1":
        raise ValueError(f"{work_packages_path} must be an agent_work_packages_v1 manifest.")
    names = package_names(work_packages)
    plan = plan_offline_pipeline(paths)
    live_readiness = summarize_live_readiness_status(load_live_readiness_status(live_readiness_status_path))
    queue = load_agent_execution_queue(agent_execution_queue_path)
    acceptance_run = acceptance_run_summary(load_acceptance_run(acceptance_run_path))
    waiting_actions = while_waiting_actions(queue)
    steps = [step for step in plan.get("steps", []) if isinstance(step, dict)]
    ready_steps = [step for step in steps if step.get("status") == "ready"]
    recommended = max(ready_steps, key=step_rank) if ready_steps else None

    alternatives = sorted(
        [
            {
                "id": step.get("id"),
                "owner": step.get("owner"),
                "owner_name": names.get(str(step.get("owner")), ""),
                "description": step.get("description"),
                "command": step.get("command"),
                "safe_to_execute": is_safe_acceptance_command(str(step.get("command", ""))),
                "priority": STEP_PRIORITY.get(str(step.get("id")), 10),
            }
            for step in ready_steps
        ],
        key=lambda item: (-int(item["priority"]), str(item["id"])),
    )

    recommendation: dict[str, Any]
    if recommended is None:
        recommendation = {
            "kind": "none",
            "reason": "No ready pipeline step is available.",
        }
    else:
        step_id = str(recommended.get("id"))
        reason = "Highest-priority ready pipeline step."
        if step_id in LIVE_READINESS_STEP_IDS:
            reason = (
                "Runs the unified live readiness queue, which waits for a Dota 2 in-game HUD, "
                "auto-repairs safe HUD ROI config, and records observations through the guarded path."
            )
            recommendation = {
                "kind": "agent_execution_queue",
                "id": "live_readiness",
                "owner": recommended.get("owner"),
                "owner_name": names.get(str(recommended.get("owner")), ""),
                "description": "Run the live readiness queue for Dota 2 HUD auto-configuration and observation prep.",
                "command": LIVE_READINESS_QUEUE_COMMAND,
                "bounded_probe_command": LIVE_READINESS_PROBE_COMMAND,
                "safe_to_execute": is_safe_acceptance_command(LIVE_READINESS_QUEUE_COMMAND),
                "reason": reason,
            }
            if live_readiness is not None:
                recommendation["live_readiness"] = live_readiness
            if waiting_actions:
                recommendation["while_waiting_actions"] = waiting_actions
            if acceptance_run is not None:
                recommendation["latest_acceptance_validation"] = acceptance_run
            return {
                "format": NEXT_ACTION_FORMAT,
                "source_work_packages": work_packages_path.as_posix(),
                "source_live_readiness_status": live_readiness_status_path.as_posix()
                if live_readiness is not None and live_readiness_status_path is not None
                else None,
                "source_agent_execution_queue": agent_execution_queue_path.as_posix()
                if queue is not None and agent_execution_queue_path is not None
                else None,
                "source_acceptance_run": acceptance_run_path.as_posix()
                if acceptance_run is not None and acceptance_run_path is not None
                else None,
                "source_pipeline_plan": "offline_pipeline_plan_v1",
                "pipeline_counts": plan.get("counts", {}),
                "ready_step_count": len(ready_steps),
                "blocked_step_count": sum(1 for step in steps if step.get("status") == "blocked"),
                "recommended": recommendation,
                "ready_alternatives": alternatives,
                "blocked": blocked_summary(steps),
            }
        elif step_id == "record_observations":
            reason = "Readiness gate is satisfied; record read-only observations next."
        recommendation = {
            "kind": "pipeline_step",
            "id": step_id,
            "owner": recommended.get("owner"),
            "owner_name": names.get(str(recommended.get("owner")), ""),
            "description": recommended.get("description"),
            "command": recommended.get("command"),
            "safe_to_execute": is_safe_acceptance_command(str(recommended.get("command", ""))),
            "reason": reason,
        }

    return {
        "format": NEXT_ACTION_FORMAT,
        "source_work_packages": work_packages_path.as_posix(),
        "source_live_readiness_status": live_readiness_status_path.as_posix()
        if live_readiness is not None and live_readiness_status_path is not None
        else None,
        "source_agent_execution_queue": agent_execution_queue_path.as_posix()
        if queue is not None and agent_execution_queue_path is not None
        else None,
        "source_acceptance_run": acceptance_run_path.as_posix()
        if acceptance_run is not None and acceptance_run_path is not None
        else None,
        "source_pipeline_plan": "offline_pipeline_plan_v1",
        "pipeline_counts": plan.get("counts", {}),
        "ready_step_count": len(ready_steps),
        "blocked_step_count": sum(1 for step in steps if step.get("status") == "blocked"),
        "recommended": recommendation,
        "ready_alternatives": alternatives,
        "blocked": blocked_summary(steps),
    }


def render_markdown(summary: dict[str, Any]) -> str:
    recommended = summary.get("recommended", {})
    lines = [
        "# Next Project Action",
        "",
        f"- Ready steps: {summary.get('ready_step_count')}",
        f"- Blocked steps: {summary.get('blocked_step_count')}",
        f"- Recommended: `{recommended.get('id') or recommended.get('kind')}`",
    ]
    command = recommended.get("command")
    if isinstance(command, str):
        lines.extend(["", "```powershell", command, "```"])
    bounded_probe_command = recommended.get("bounded_probe_command")
    if isinstance(bounded_probe_command, str):
        lines.extend(["", "Bounded live probe:", "", "```powershell", bounded_probe_command, "```"])
    reason = recommended.get("reason")
    if isinstance(reason, str):
        lines.extend(["", reason])
    live_readiness = recommended.get("live_readiness")
    if isinstance(live_readiness, dict):
        screen_phase = live_readiness.get("screen_phase")
        lines.extend(
            [
                "",
                "Live readiness:",
                f"- phase: `{live_readiness.get('phase')}`",
                f"- operator next action: `{live_readiness.get('operator_next_action')}`",
                f"- monitors: `{live_readiness.get('monitor_count')}`",
                f"- HUD detected: `{live_readiness.get('hud_detected')}`",
            ]
        )
        if isinstance(screen_phase, dict):
            lines.extend(
                [
                    f"- screen phase: `{screen_phase.get('phase')}`",
                    f"- screen confidence: `{screen_phase.get('confidence')}`",
                ]
            )
        window_diagnostics = live_readiness.get("window_diagnostics")
        if isinstance(window_diagnostics, dict):
            lines.extend(
                [
                    f"- Dota process running: `{window_diagnostics.get('dota_process_running')}`",
                    f"- Steam process running: `{window_diagnostics.get('steam_process_running')}`",
                    f"- window diagnostic action: `{window_diagnostics.get('operator_next_action')}`",
                ]
            )
    waiting_actions = recommended.get("while_waiting_actions")
    if isinstance(waiting_actions, list) and waiting_actions:
        lines.extend(["", "While waiting:"])
        for action in waiting_actions:
            if not isinstance(action, dict):
                continue
            lines.append(f"- `{action.get('id')}`: {action.get('description')}")
            command = action.get("command")
            if isinstance(command, str):
                lines.extend(["", "```powershell", command, "```"])
    acceptance = recommended.get("latest_acceptance_validation")
    if isinstance(acceptance, dict):
        lines.extend(
            [
                "",
                "Latest acceptance validation:",
                f"- valid: `{acceptance.get('valid')}`",
                f"- passed agents: `{acceptance.get('passed_agent_count')}/{acceptance.get('selected_count')}`",
                f"- commands: `{acceptance.get('command_count')}`",
            ]
        )
    return "\n".join(lines) + "\n"


def main() -> None:
    args = parse_args()
    summary = build_next_action(
        args.work_packages,
        paths_from_args(args),
        args.live_readiness_status,
        args.agent_execution_queue,
        args.acceptance_run,
    )
    text = render_markdown(summary) if args.markdown else json.dumps(summary, ensure_ascii=False, indent=2) + "\n"
    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text, encoding="utf-8")
        print(f"wrote {args.out}")
    else:
        print(text, end="")


if __name__ == "__main__":
    main()
