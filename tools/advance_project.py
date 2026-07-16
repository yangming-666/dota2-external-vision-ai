from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.next_project_action import build_next_action
from tools.plan_offline_pipeline import PipelinePaths
from tools.refresh_agent_artifacts import refresh_agent_artifacts
from tools.run_agent_acceptance import is_safe_acceptance_command, run_command
from tools.run_pipeline_step import run_pipeline_steps

ADVANCE_FORMAT = "project_advance_v1"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Plan or execute the next safe project action.")
    parser.add_argument("--execute", action="store_true", help="Execute the recommended ready pipeline step.")
    parser.add_argument("--refresh", action="store_true", help="Refresh agent artifacts after planning/execution.")
    parser.add_argument("--work-packages", type=Path, default=Path("work_packages.json"))
    parser.add_argument("--open-source-stack", type=Path, default=Path("open_source_stack.json"))
    parser.add_argument("--dependency-decisions", type=Path, default=Path("dependency_decisions.json"))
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


def advance_project(
    *,
    work_packages_path: Path,
    open_source_stack_path: Path,
    dependency_decisions_path: Path,
    pipeline_paths: PipelinePaths,
    execute: bool = False,
    refresh: bool = False,
    next_action_builder: Callable[[Path, PipelinePaths], dict[str, Any]] = build_next_action,
    pipeline_runner: Callable[..., dict[str, Any]] = run_pipeline_steps,
    command_runner: Callable[[str, Path], dict[str, Any]] = run_command,
    artifact_refresher: Callable[..., dict[str, Any]] = refresh_agent_artifacts,
) -> dict[str, Any]:
    next_action = next_action_builder(work_packages_path, pipeline_paths)
    recommended = next_action.get("recommended", {})
    kind = recommended.get("kind") if isinstance(recommended, dict) else None
    target_id = recommended.get("id") if isinstance(recommended, dict) else None
    command = recommended.get("command") if isinstance(recommended, dict) else None
    safe = recommended.get("safe_to_execute") is True if isinstance(recommended, dict) else False

    execution: dict[str, Any] | None = None
    if execute:
        if not isinstance(target_id, str):
            execution = {
                "format": "pipeline_step_run_v1",
                "valid": False,
                "results": [],
                "reason": "no recommended executable action",
            }
        elif not safe:
            execution = {
                "format": "pipeline_step_run_v1",
                "valid": False,
                "results": [],
                "reason": "recommended action is not safe to execute",
            }
        elif kind == "agent_execution_queue" and isinstance(command, str):
            still_safe = is_safe_acceptance_command(command)
            if still_safe:
                run = command_runner(command, ROOT)
                execution = {
                    "format": "project_command_run_v1",
                    "valid": run.get("exit_code") == 0,
                    "command": command,
                    "safe_to_execute": True,
                    "status": "passed" if run.get("exit_code") == 0 else "failed",
                    **run,
                }
            else:
                execution = {
                    "format": "project_command_run_v1",
                    "valid": False,
                    "command": command,
                    "safe_to_execute": False,
                    "status": "unsafe",
                    "reason": "recommended command failed final safety check",
                }
        elif kind == "pipeline_step":
            execution = pipeline_runner(pipeline_paths, step_ids=[target_id], execute=True)
        else:
            execution = {
                "format": "project_action_run_v1",
                "valid": False,
                "results": [],
                "reason": f"unsupported recommended action kind: {kind}",
            }

    refresh_summary: dict[str, Any] | None = None
    if refresh:
        refresh_summary = artifact_refresher(
            work_packages_path=work_packages_path,
            open_source_stack_path=open_source_stack_path,
            dependency_decisions_path=dependency_decisions_path,
            agent_tasks_dir=Path("docs/agent_tasks"),
            agent_briefings_dir=Path("docs/agent_briefings"),
            agent_dispatch_path=Path("docs/agent_dispatch.json"),
            agent_handoffs_dir=Path("docs/agent_handoffs"),
            agent_status_report_path=Path("docs/agent_status_report.json"),
            agent_status_markdown_path=Path("docs/agent_status_report.md"),
            project_progress_audit_path=Path("docs/project_progress_audit.json"),
            project_progress_markdown_path=Path("docs/project_progress_audit.md"),
            agent_backlog_path=Path("docs/agent_backlog.json"),
            agent_backlog_markdown_path=Path("docs/agent_backlog.md"),
            license_review_backlog_path=Path("docs/license_review_backlog.json"),
            license_review_markdown_path=Path("docs/license_review_backlog.md"),
            pipeline_paths=pipeline_paths,
        )

    valid = True
    if execution is not None and execution.get("valid") is not True:
        valid = False
    if refresh_summary is not None and refresh_summary.get("valid") is not True:
        valid = False

    return {
        "format": ADVANCE_FORMAT,
        "execute": execute,
        "refresh": refresh,
        "valid": valid,
        "recommended": recommended,
        "next_action": next_action,
        "execution": execution,
        "artifact_refresh": refresh_summary,
    }


def main() -> None:
    args = parse_args()
    summary = advance_project(
        work_packages_path=args.work_packages,
        open_source_stack_path=args.open_source_stack,
        dependency_decisions_path=args.dependency_decisions,
        pipeline_paths=paths_from_args(args),
        execute=args.execute,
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
