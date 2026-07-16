from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.export_agent_runbook import load_json
from tools.plan_offline_pipeline import PipelinePaths
from tools.refresh_agent_artifacts import refresh_agent_artifacts
from tools.run_agent_acceptance import build_agent_acceptance, is_safe_acceptance_command, run_command
from tools.run_ready_agent import run_agent_action

QUEUE_RUN_FORMAT = "agent_execution_queue_run_v1"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Plan or execute a selected group from agent_execution_queue.json.")
    parser.add_argument("--queue", type=Path, default=Path("docs/agent_execution_queue.json"))
    parser.add_argument("--runbook", type=Path, default=Path("docs/agent_runbook.json"))
    parser.add_argument("--work-packages", type=Path, default=Path("work_packages.json"))
    parser.add_argument("--open-source-stack", type=Path, default=Path("open_source_stack.json"))
    parser.add_argument("--dependency-decisions", type=Path, default=Path("dependency_decisions.json"))
    parser.add_argument("--dependency-plan", type=Path, default=Path("dependency_install_plan.json"))
    parser.add_argument("--dependency-matrix", type=Path, default=Path("dependency_matrix.json"))
    parser.add_argument(
        "--group",
        choices=["immediate", "dependency_prepare", "local_non_live", "acceptance_validation", "live_readiness"],
        default="immediate",
    )
    parser.add_argument("--agent", action="append", default=None, help="Optional agent id filter. Can be repeated.")
    parser.add_argument("--execute", action="store_true", help="Execute selected ready actions.")
    parser.add_argument("--refresh", action="store_true", help="Refresh agent artifacts once after selected actions.")
    parser.add_argument(
        "--live-timeout",
        type=float,
        default=None,
        help="Override live readiness auto-configure --timeout for bounded probes. Omit to preserve queue default.",
    )
    parser.add_argument(
        "--live-probe",
        action="store_true",
        help="For live readiness only, do not execute the follow-up observation recording command.",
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


def queue_group_entries(queue: dict[str, Any], group_id: str) -> list[dict[str, Any]]:
    if group_id == "immediate":
        entries = queue.get("immediate")
        return [entry for entry in entries if isinstance(entry, dict)] if isinstance(entries, list) else []
    groups = queue.get("parallel_groups")
    if not isinstance(groups, list):
        return []
    for group in groups:
        if isinstance(group, dict) and group.get("id") == group_id:
            agents = group.get("agents")
            return [entry for entry in agents if isinstance(entry, dict)] if isinstance(agents, list) else []
    raise ValueError(f"unknown queue group: {group_id}")


def select_queue_entries(
    queue: dict[str, Any],
    *,
    group_id: str,
    agent_ids: list[str] | None = None,
) -> list[dict[str, Any]]:
    entries = queue_group_entries(queue, group_id)
    requested = set(agent_ids or [])
    known = {str(entry.get("agent_id")) for entry in entries if isinstance(entry.get("agent_id"), str)}
    missing = sorted(requested - known)
    if missing:
        raise ValueError(f"agent(s) not in selected queue group: {', '.join(missing)}")
    if requested:
        entries = [entry for entry in entries if str(entry.get("agent_id")) in requested]
    return sorted(entries, key=lambda item: (int(item.get("priority", 50)), str(item.get("agent_id"))))


def planned_result(entry: dict[str, Any]) -> dict[str, Any]:
    return {
        "agent_id": entry.get("agent_id"),
        "action_kind": entry.get("action_kind"),
        "target": entry.get("target"),
        "command": entry.get("command"),
        "status": "planned",
        "safe_to_run_with_runner": entry.get("safe_to_run_with_runner") is True,
        "live_required": entry.get("live_required") is True,
        "manual_required": entry.get("manual_required") is True,
    }


def should_run_queue_command_directly(entry: dict[str, Any]) -> bool:
    command = entry.get("command")
    return (
        entry.get("action_kind") == "run_pipeline_step"
        and entry.get("live_required") is True
        and isinstance(command, str)
        and (
            "tools/auto_configure_readiness.py" in command.replace("\\", "/")
            or "tools/run_live_readiness.py" in command.replace("\\", "/")
        )
    )


def command_with_live_timeout(command: str, live_timeout: float | None) -> str:
    if live_timeout is None:
        return command
    value = max(0.0, live_timeout)
    replacement = f"--timeout {value:g}"
    if re.search(r"--timeout\s+\S+", command):
        return re.sub(r"--timeout\s+\S+", replacement, command, count=1)
    return f"{command} {replacement}"


def command_with_window_timeout(command: str, live_timeout: float | None) -> str:
    if live_timeout is None:
        return command
    value = max(0.0, live_timeout)
    replacement = f"--window-timeout {value:g}"
    if re.search(r"--window-timeout\s+\S+", command):
        return re.sub(r"--window-timeout\s+\S+", replacement, command, count=1)
    return command


def command_without_recording(command: str) -> str:
    return re.sub(r"\s+--execute-recording\b", "", command).strip()


def command_without_window_launch(command: str) -> str:
    return re.sub(r"\s+--launch-window\b", "", command).strip()


def queue_entry_with_live_overrides(
    entry: dict[str, Any],
    *,
    live_timeout: float | None,
    live_probe: bool,
) -> dict[str, Any]:
    if live_timeout is None and not live_probe:
        return entry
    command = entry.get("command")
    if not isinstance(command, str):
        return entry
    updated = dict(entry)
    if live_probe:
        command = command_without_recording(command)
        command = command_without_window_launch(command)
        updated["live_probe"] = True
    command = command_with_live_timeout(command, live_timeout)
    if live_probe:
        command = command_with_window_timeout(command, live_timeout)
    updated["command"] = command
    if live_timeout is not None:
        updated["live_timeout_override_seconds"] = max(0.0, live_timeout)
    return updated


def run_direct_queue_command(entry: dict[str, Any], cwd: Path) -> dict[str, Any]:
    command = str(entry.get("command", ""))
    safe = is_safe_acceptance_command(command)
    result: dict[str, Any] = {
        "format": "direct_queue_command_run_v1",
        "valid": safe,
        "command": command,
        "safe_to_execute": safe,
        "status": "unsafe" if not safe else "planned",
    }
    if safe:
        run = run_command(command, cwd)
        result.update(run)
        result["status"] = "passed" if run["exit_code"] == 0 else "failed"
        result["valid"] = run["exit_code"] == 0
    return result


def load_json_object(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return data if isinstance(data, dict) else None


def live_wait_state(pipeline_paths: PipelinePaths, cwd: Path = ROOT) -> dict[str, Any]:
    readiness = load_json_object(cwd / pipeline_paths.recording_readiness)
    auto_configure = load_json_object(cwd / pipeline_paths.readiness_auto_configure)
    live_status = load_json_object(cwd / "live_readiness_status.json")
    window_diagnostics = load_json_object(cwd / "live_window_diagnostics.json")

    phase = None
    if isinstance(readiness, dict) and isinstance(readiness.get("phase_hint"), dict):
        phase = readiness["phase_hint"].get("phase")
    if phase is None and isinstance(auto_configure, dict):
        phase = auto_configure.get("final_phase")
    if phase is None and isinstance(live_status, dict):
        phase = live_status.get("phase")

    hud = readiness.get("hud") if isinstance(readiness, dict) and isinstance(readiness.get("hud"), dict) else {}
    window = readiness.get("window") if isinstance(readiness, dict) else None
    diagnostics = (
        window_diagnostics
        if isinstance(window_diagnostics, dict) and window_diagnostics.get("format") == "live_window_diagnostics_v1"
        else {}
    )
    processes = diagnostics.get("processes") if isinstance(diagnostics.get("processes"), dict) else {}

    operator_next_action = None
    if isinstance(live_status, dict) and isinstance(live_status.get("operator_next_action"), str):
        operator_next_action = live_status["operator_next_action"]
    elif isinstance(diagnostics.get("operator_next_action"), str):
        operator_next_action = diagnostics["operator_next_action"]
    elif isinstance(readiness, dict) and isinstance(readiness.get("phase_hint"), dict):
        operator_next_action = readiness["phase_hint"].get("next_action")

    return {
        "phase": phase,
        "readiness_status": readiness.get("status") if isinstance(readiness, dict) else None,
        "auto_configure_status": auto_configure.get("status") if isinstance(auto_configure, dict) else None,
        "reason": readiness.get("reason") if isinstance(readiness, dict) else None,
        "operator_next_action": operator_next_action,
        "window_found": isinstance(window, dict)
        or (diagnostics.get("window_found") is True if isinstance(diagnostics, dict) else False),
        "dota_process_running": processes.get("dota_process_running") if isinstance(processes, dict) else None,
        "steam_process_running": processes.get("steam_process_running") if isinstance(processes, dict) else None,
        "monitor_count": (
            readiness.get("display", {}).get("monitor_count")
            if isinstance(readiness, dict) and isinstance(readiness.get("display"), dict)
            else diagnostics.get("monitor_count")
        ),
        "hud_detected": hud.get("detected") if isinstance(hud, dict) else None,
        "hud_stable_frames": hud.get("stable_frames") if isinstance(hud, dict) else None,
        "hud_required_frames": hud.get("stable_frames_required") if isinstance(hud, dict) else None,
        "sources": {
            "readiness": pipeline_paths.recording_readiness.as_posix(),
            "auto_configure": pipeline_paths.readiness_auto_configure.as_posix(),
            "live_readiness_status": "live_readiness_status.json",
            "window_diagnostics": "live_window_diagnostics.json",
        },
    }


def normalize_live_probe_result(
    result: dict[str, Any], entry: dict[str, Any], pipeline_paths: PipelinePaths
) -> dict[str, Any]:
    if entry.get("live_probe") is not True:
        return result
    if result.get("exit_code") not in {2, 3}:
        return result
    normalized = dict(result)
    normalized["valid"] = True
    normalized["status"] = "waiting"
    normalized["diagnostic_result"] = True
    normalized["reason"] = (
        "Live readiness probe completed and produced diagnostics, but Dota 2 HUD is not ready yet."
    )
    normalized["live_wait_state"] = live_wait_state(pipeline_paths)
    return normalized


def run_agent_execution_queue(
    *,
    queue_path: Path,
    runbook_path: Path,
    work_packages_path: Path,
    open_source_stack_path: Path,
    dependency_decisions_path: Path,
    dependency_plan_path: Path,
    dependency_matrix_path: Path,
    pipeline_paths: PipelinePaths,
    group_id: str = "immediate",
    agent_ids: list[str] | None = None,
    execute: bool = False,
    refresh: bool = False,
    agent_runner=run_agent_action,
    acceptance_runner=build_agent_acceptance,
    artifact_refresher=refresh_agent_artifacts,
    direct_command_runner=run_direct_queue_command,
    live_timeout: float | None = None,
    live_probe: bool = False,
) -> dict[str, Any]:
    queue = load_json(queue_path)
    if queue.get("format") != "agent_execution_queue_v1":
        raise ValueError(f"{queue_path} must be an agent_execution_queue_v1 manifest.")
    selected = select_queue_entries(queue, group_id=group_id, agent_ids=agent_ids)
    results: list[dict[str, Any]] = []

    if execute and group_id == "immediate" and not agent_ids:
        return {
            "format": QUEUE_RUN_FORMAT,
            "valid": False,
            "execute": execute,
            "refresh": refresh,
            "group": group_id,
            "selected_count": len(selected),
            "results": [],
            "artifact_refresh": None,
            "reason": "explicit --group or --agent is required when executing the mixed immediate queue",
        }

    for entry in selected:
        runnable_entry = (
            queue_entry_with_live_overrides(entry, live_timeout=live_timeout, live_probe=live_probe)
            if should_run_queue_command_directly(entry)
            else entry
        )
        if execute:
            if runnable_entry.get("action_kind") == "acceptance_validation":
                result = acceptance_runner(work_packages_path, agent_ids=[str(runnable_entry["agent_id"])], execute=True)
            elif should_run_queue_command_directly(runnable_entry):
                result = direct_command_runner(runnable_entry, ROOT)
                result = normalize_live_probe_result(result, runnable_entry, pipeline_paths)
            else:
                result = agent_runner(
                    runbook_path=runbook_path,
                    work_packages_path=work_packages_path,
                    open_source_stack_path=open_source_stack_path,
                    dependency_decisions_path=dependency_decisions_path,
                    pipeline_paths=pipeline_paths,
                    agent_id=str(runnable_entry["agent_id"]),
                    execute=True,
                    refresh=False,
                    dependency_plan_path=dependency_plan_path,
                    dependency_matrix_path=dependency_matrix_path,
                )
            results.append(
                {
                    "agent_id": runnable_entry.get("agent_id"),
                    "action_kind": runnable_entry.get("action_kind"),
                    "target": runnable_entry.get("target"),
                    "status": result.get("status"),
                    "valid": result.get("valid"),
                    "result": result,
                }
            )
        else:
            results.append(planned_result(runnable_entry))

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

    failed = [item for item in results if item.get("valid") is False]
    valid = not failed and (artifact_refresh is None or artifact_refresh.get("valid") is True)
    return {
        "format": QUEUE_RUN_FORMAT,
        "valid": valid,
        "execute": execute,
        "refresh": refresh,
        "group": group_id,
        "agent_filter": sorted(agent_ids or []),
        "live_timeout_override_seconds": None if live_timeout is None else max(0.0, live_timeout),
        "live_probe": live_probe,
        "selected_count": len(selected),
        "results": results,
        "artifact_refresh": artifact_refresh,
    }


def main() -> None:
    args = parse_args()
    summary = run_agent_execution_queue(
        queue_path=args.queue,
        runbook_path=args.runbook,
        work_packages_path=args.work_packages,
        open_source_stack_path=args.open_source_stack,
        dependency_decisions_path=args.dependency_decisions,
        dependency_plan_path=args.dependency_plan,
        dependency_matrix_path=args.dependency_matrix,
        pipeline_paths=paths_from_args(args),
        group_id=args.group,
        agent_ids=args.agent,
        execute=args.execute,
        refresh=args.refresh,
        live_timeout=args.live_timeout,
        live_probe=args.live_probe,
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
