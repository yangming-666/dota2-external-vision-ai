from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.run_agent_acceptance import build_agent_acceptance
from tools.validate_agent_acceptance_run import validate_agent_acceptance_run
from tools.validate_agent_backlog import validate_agent_backlog
from tools.validate_agent_briefings import validate_agent_briefings
from tools.validate_agent_dispatch import validate_agent_dispatch
from tools.validate_agent_execution_queue import validate_agent_execution_queue
from tools.validate_agent_handoffs import validate_agent_handoffs
from tools.validate_agent_runbook import validate_agent_runbook
from tools.validate_agent_status_report import validate_agent_status_report
from tools.validate_agent_tool_coverage import validate_agent_tool_coverage
from tools.validate_architecture_contracts import validate_architecture_contracts
from tools.validate_detection_annotation_input_prep import validate_detection_annotation_input_prep
from tools.validate_dependency_decision_tool_coverage import validate_dependency_decision_tool_coverage
from tools.validate_dependency_decisions import validate_dependency_decisions
from tools.validate_dependency_install_plan import validate_dependency_install_plan
from tools.validate_license_review_backlog import validate_license_review_backlog
from tools.validate_live_readiness_probe_run import validate_live_readiness_probe_run
from tools.validate_live_readiness_run import validate_live_readiness_run
from tools.validate_live_readiness_status import validate_live_readiness_status
from tools.validate_ocr_annotation_input_prep import validate_ocr_annotation_input_prep
from tools.validate_open_source_stack import validate_open_source_stack
from tools.validate_project_entrypoints import paths_from_args, validate_project_entrypoints
from tools.validate_project_input_prepare import validate_project_input_prepare
from tools.validate_project_input_plan import validate_project_input_plan
from tools.validate_project_next_action import validate_project_next_action
from tools.validate_project_progress_audit import validate_project_progress_audit
from tools.validate_quality_gates import validate_quality_gates
from tools.validate_remaining_input_gaps import validate_remaining_input_gaps
from tools.validate_subsystem_tool_coverage import validate_subsystem_tool_coverage
from tools.validate_technical_adoption_alignment import validate_technical_adoption_alignment
from tools.validate_technical_selection_backlog import validate_technical_selection_backlog
from tools.validate_tool_selection_decisions import validate_tool_selection_decisions
from tools.validate_tool_selection_scorecard import validate_tool_selection_scorecard
from tools.validate_work_packages import validate_work_packages


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Validate all project architecture and agent handoff contracts.")
    parser.add_argument("--work-packages", type=Path, default=Path("work_packages.json"))
    parser.add_argument("--open-source-stack", type=Path, default=Path("open_source_stack.json"))
    parser.add_argument("--dependency-decisions", type=Path, default=Path("dependency_decisions.json"))
    parser.add_argument("--task-cards", type=Path, default=Path("docs/agent_tasks/manifest.json"))
    parser.add_argument("--agent-briefings", type=Path, default=Path("docs/agent_briefings/manifest.json"))
    parser.add_argument("--agent-dispatch", type=Path, default=Path("docs/agent_dispatch.json"))
    parser.add_argument("--agent-handoffs", type=Path, default=Path("docs/agent_handoffs/manifest.json"))
    parser.add_argument("--agent-status-report", type=Path, default=Path("docs/agent_status_report.json"))
    parser.add_argument("--agent-status-markdown", type=Path, default=Path("docs/agent_status_report.md"))
    parser.add_argument("--agent-runbook", type=Path, default=Path("docs/agent_runbook.json"))
    parser.add_argument("--agent-backlog", type=Path, default=Path("docs/agent_backlog.json"))
    parser.add_argument("--agent-backlog-markdown", type=Path, default=Path("docs/agent_backlog.md"))
    parser.add_argument("--agent-execution-queue", type=Path, default=Path("docs/agent_execution_queue.json"))
    parser.add_argument("--agent-acceptance-run", type=Path, default=Path("agent_acceptance_validation_run.json"))
    parser.add_argument("--project-input-plan", type=Path, default=Path("docs/project_input_plan.json"))
    parser.add_argument("--remaining-input-gaps", type=Path, default=Path("docs/remaining_input_gaps.json"))
    parser.add_argument("--remaining-input-gaps-markdown", type=Path, default=Path("docs/remaining_input_gaps.md"))
    parser.add_argument("--project-input-prepare", type=Path, default=Path("project_input_prepare.json"))
    parser.add_argument("--detection-annotation-input-prep", type=Path, default=Path("detection_annotation_input_prep.json"))
    parser.add_argument("--ocr-annotation-input-prep", type=Path, default=Path("ocr_annotation_input_prep.json"))
    parser.add_argument("--project-progress-audit", type=Path, default=Path("docs/project_progress_audit.json"))
    parser.add_argument("--project-progress-markdown", type=Path, default=Path("docs/project_progress_audit.md"))
    parser.add_argument("--project-next-action", type=Path, default=Path("docs/project_next_action.json"))
    parser.add_argument("--project-next-action-markdown", type=Path, default=Path("docs/project_next_action.md"))
    parser.add_argument("--quality-gates", type=Path, default=Path("quality_gates.json"))
    parser.add_argument("--live-readiness-status", type=Path, default=Path("live_readiness_status.json"))
    parser.add_argument("--live-readiness-run", type=Path, default=Path("live_readiness_run.json"))
    parser.add_argument("--window-diagnostics", type=Path, default=Path("live_window_diagnostics.json"))
    parser.add_argument("--live-readiness-probe-run", type=Path, default=Path("live_readiness_probe_run.json"))
    parser.add_argument("--screen-phase", type=Path, default=Path("dota_screen_phase.json"))
    parser.add_argument("--tool-scorecard", type=Path, default=Path("docs/tool_selection_scorecard.json"))
    parser.add_argument("--tool-decisions", type=Path, default=Path("docs/tool_selection_decisions.json"))
    parser.add_argument("--tool-decisions-markdown", type=Path, default=Path("docs/tool_selection_decisions.md"))
    parser.add_argument("--license-review-backlog", type=Path, default=Path("docs/license_review_backlog.json"))
    parser.add_argument("--license-review-markdown", type=Path, default=Path("docs/license_review_backlog.md"))
    parser.add_argument("--technical-selection", type=Path, default=Path("docs/technical_selection_backlog.json"))
    parser.add_argument("--technical-selection-markdown", type=Path, default=Path("docs/technical_selection_backlog.md"))
    parser.add_argument("--dependency-matrix", type=Path, default=Path("dependency_matrix.json"))
    parser.add_argument("--dependency-install-plan", type=Path, default=Path("dependency_install_plan.json"))
    parser.add_argument("--technical-adoption", type=Path, default=Path("docs/agent_technical_adoption_plan.json"))
    parser.add_argument("--config", type=Path, default=Path("config.local.json"))
    parser.add_argument("--environment-check", type=Path, default=Path("environment_check.json"))
    parser.add_argument("--code-quality", type=Path, default=Path("code_quality.json"))
    parser.add_argument("--recording-readiness", type=Path, default=Path("recording_readiness.json"))
    parser.add_argument("--readiness-history", type=Path, default=Path("recording_readiness_history.jsonl"))
    parser.add_argument("--suggested-config", type=Path, default=Path("config.suggested.json"))
    parser.add_argument("--config-suggestion", type=Path, default=Path("config_suggestion.json"))
    parser.add_argument("--config-backup", type=Path, default=Path("config.local.json.bak"))
    parser.add_argument("--config-apply-summary", type=Path, default=Path("config_apply_summary.json"))
    parser.add_argument("--readiness-auto-configure", type=Path, default=Path("readiness_auto_configure.json"))
    parser.add_argument("--observations", type=Path, default=Path("observations"))
    parser.add_argument("--dataset", type=Path, default=Path("dataset"))
    parser.add_argument("--out", type=Path, default=None)
    return parser.parse_args()


def check_result(name: str, summary: dict[str, Any]) -> dict[str, Any]:
    return {
        "name": name,
        "valid": bool(summary.get("valid")),
        "error_count": int(summary.get("error_count", 0)),
        "warning_count": int(summary.get("warning_count", 0)),
        "summary": summary,
    }


def comparable_path(path: Path) -> Path:
    try:
        return path.resolve().relative_to(Path.cwd().resolve())
    except ValueError:
        return path


def acceptance_plan_result(work_packages_path: Path) -> dict[str, Any]:
    summary = build_agent_acceptance(work_packages_path, execute=False)
    unsafe_count = sum(1 for item in summary.get("results", []) if item.get("safe_to_execute") is not True)
    return {
        "format": "agent_acceptance_safety_validation_v1",
        "valid": summary.get("valid") is True and unsafe_count == 0,
        "agent_count": summary.get("agent_count", 0),
        "command_count": summary.get("command_count", 0),
        "error_count": unsafe_count,
        "warning_count": 0,
        "unsafe_count": unsafe_count,
        "issues": [
            {
                "severity": "error",
                "code": "unsafe_acceptance_command",
                "agent_id": item.get("agent_id"),
                "message": f"unsafe acceptance command: {item.get('command')}",
            }
            for item in summary.get("results", [])
            if item.get("safe_to_execute") is not True
        ],
    }


def validate_project_contracts(
    work_packages_path: Path,
    open_source_stack_path: Path,
    dependency_decisions_path: Path,
    task_cards_path: Path,
    agent_briefings_path: Path,
    agent_handoffs_path: Path,
    agent_runbook_path: Path = Path("docs/agent_runbook.json"),
    agent_execution_queue_path: Path = Path("docs/agent_execution_queue.json"),
    agent_acceptance_run_path: Path = Path("agent_acceptance_validation_run.json"),
    project_input_plan_path: Path = Path("docs/project_input_plan.json"),
    project_next_action_path: Path = Path("docs/project_next_action.json"),
    project_next_action_markdown_path: Path = Path("docs/project_next_action.md"),
    live_readiness_status_path: Path = Path("live_readiness_status.json"),
    tool_scorecard_path: Path = Path("docs/tool_selection_scorecard.json"),
    tool_decisions_path: Path = Path("docs/tool_selection_decisions.json"),
    tool_decisions_markdown_path: Path = Path("docs/tool_selection_decisions.md"),
    license_review_backlog_path: Path = Path("docs/license_review_backlog.json"),
    license_review_markdown_path: Path = Path("docs/license_review_backlog.md"),
    technical_selection_path: Path = Path("docs/technical_selection_backlog.json"),
    technical_selection_markdown_path: Path = Path("docs/technical_selection_backlog.md"),
    dependency_matrix_path: Path = Path("dependency_matrix.json"),
    dependency_install_plan_path: Path = Path("dependency_install_plan.json"),
    technical_adoption_path: Path = Path("docs/agent_technical_adoption_plan.json"),
    agent_dispatch_path: Path = Path("docs/agent_dispatch.json"),
    agent_backlog_path: Path = Path("docs/agent_backlog.json"),
    agent_backlog_markdown_path: Path = Path("docs/agent_backlog.md"),
    agent_status_report_path: Path = Path("docs/agent_status_report.json"),
    agent_status_markdown_path: Path = Path("docs/agent_status_report.md"),
    project_progress_audit_path: Path = Path("docs/project_progress_audit.json"),
    project_progress_markdown_path: Path = Path("docs/project_progress_audit.md"),
    pipeline_paths: Any | None = None,
    readiness_history_path: Path = Path("recording_readiness_history.jsonl"),
    screen_phase_path: Path = Path("dota_screen_phase.json"),
    live_readiness_run_path: Path = Path("live_readiness_run.json"),
    window_diagnostics_path: Path = Path("live_window_diagnostics.json"),
    live_readiness_probe_run_path: Path = Path("live_readiness_probe_run.json"),
    project_input_prepare_path: Path = Path("project_input_prepare.json"),
    detection_annotation_input_prep_path: Path = Path("detection_annotation_input_prep.json"),
    ocr_annotation_input_prep_path: Path = Path("ocr_annotation_input_prep.json"),
    quality_gates_path: Path = Path("quality_gates.json"),
    remaining_input_gaps_path: Path = Path("docs/remaining_input_gaps.json"),
    remaining_input_gaps_markdown_path: Path = Path("docs/remaining_input_gaps.md"),
) -> dict[str, Any]:
    if pipeline_paths is None:
        from tools.plan_offline_pipeline import PipelinePaths

        pipeline_paths = PipelinePaths(
            config=Path("config.local.json"),
            environment_check=Path("environment_check.json"),
            code_quality=Path("code_quality.json"),
            recording_readiness=Path("recording_readiness.json"),
            suggested_config=Path("config.suggested.json"),
            config_suggestion=Path("config_suggestion.json"),
            config_backup=Path("config.local.json.bak"),
            config_apply_summary=Path("config_apply_summary.json"),
            readiness_auto_configure=Path("readiness_auto_configure.json"),
            observations_dir=Path("observations"),
            dataset_dir=Path("dataset"),
        )
    checks = [
        check_result("open_source_stack", validate_open_source_stack(open_source_stack_path)),
        check_result(
            "dependency_decisions", validate_dependency_decisions(dependency_decisions_path, open_source_stack_path)
        ),
        check_result("work_packages", validate_work_packages(work_packages_path)),
        check_result("agent_briefings", validate_agent_briefings(agent_briefings_path)),
        check_result("agent_dispatch", validate_agent_dispatch(agent_dispatch_path)),
        check_result("agent_handoffs", validate_agent_handoffs(agent_handoffs_path)),
        check_result(
            "agent_status_report",
            validate_agent_status_report(
                report_path=agent_status_report_path,
                markdown_path=agent_status_markdown_path,
                dispatch_path=agent_dispatch_path,
                briefings_path=agent_briefings_path,
                handoffs_path=agent_handoffs_path,
            ),
        ),
        check_result("agent_runbook", validate_agent_runbook(agent_runbook_path)),
        check_result(
            "agent_backlog",
            validate_agent_backlog(
                backlog_path=agent_backlog_path,
                markdown_path=agent_backlog_markdown_path,
                work_packages_path=work_packages_path,
                open_source_stack_path=open_source_stack_path,
                dependency_decisions_path=dependency_decisions_path,
                pipeline_paths=pipeline_paths,
            ),
        ),
        check_result("agent_execution_queue", validate_agent_execution_queue(agent_execution_queue_path)),
        check_result(
            "agent_acceptance_run", validate_agent_acceptance_run(agent_acceptance_run_path, work_packages_path)
        ),
        check_result(
            "project_progress_audit",
            validate_project_progress_audit(
                audit_path=project_progress_audit_path,
                markdown_path=project_progress_markdown_path,
                work_packages_path=work_packages_path,
                open_source_stack_path=open_source_stack_path,
                dependency_decisions_path=dependency_decisions_path,
                pipeline_paths=pipeline_paths,
            ),
        ),
        check_result("project_input_plan", validate_project_input_plan(project_input_plan_path)),
        check_result(
            "remaining_input_gaps",
            validate_remaining_input_gaps(
                input_path=remaining_input_gaps_path,
                markdown_path=remaining_input_gaps_markdown_path,
                project_input_plan_path=comparable_path(project_input_plan_path),
                quality_gates_path=comparable_path(quality_gates_path),
                live_readiness_status_path=comparable_path(live_readiness_status_path),
            ),
        ),
        check_result(
            "project_input_prepare",
            validate_project_input_prepare(project_input_prepare_path, pipeline_paths),
        ),
        check_result(
            "detection_annotation_input_prep",
            validate_detection_annotation_input_prep(detection_annotation_input_prep_path, pipeline_paths),
        ),
        check_result(
            "ocr_annotation_input_prep",
            validate_ocr_annotation_input_prep(ocr_annotation_input_prep_path, pipeline_paths),
        ),
        check_result(
            "project_next_action",
            validate_project_next_action(
                project_next_action_path=project_next_action_path,
                project_next_action_markdown_path=project_next_action_markdown_path,
                work_packages_path=work_packages_path,
                pipeline_paths=pipeline_paths,
                live_readiness_status_path=live_readiness_status_path,
                agent_execution_queue_path=agent_execution_queue_path,
                acceptance_run_path=agent_acceptance_run_path,
            ),
        ),
        check_result("quality_gates", validate_quality_gates(quality_gates_path)),
        check_result(
            "live_readiness_status",
            validate_live_readiness_status(
                status_path=live_readiness_status_path,
                readiness_path=pipeline_paths.recording_readiness,
                auto_configure_path=pipeline_paths.readiness_auto_configure,
                history_path=readiness_history_path,
                screen_phase_path=screen_phase_path,
                project_input_plan_path=project_input_plan_path,
                execution_queue_path=agent_execution_queue_path,
            ),
        ),
        check_result(
            "live_readiness_run",
            validate_live_readiness_run(
                run_path=live_readiness_run_path,
                window_diagnostics_path=window_diagnostics_path,
            ),
        ),
        check_result(
            "live_readiness_probe_run",
            validate_live_readiness_probe_run(
                run_path=live_readiness_probe_run_path,
                live_readiness_status_path=live_readiness_status_path,
            ),
        ),
        check_result("project_entrypoints", validate_project_entrypoints(work_packages_path, pipeline_paths)),
        check_result("tool_selection_scorecard", validate_tool_selection_scorecard(tool_scorecard_path)),
        check_result(
            "tool_selection_decisions",
            validate_tool_selection_decisions(
                decisions_path=tool_decisions_path,
                markdown_path=tool_decisions_markdown_path,
                scorecard_path=tool_scorecard_path,
            ),
        ),
        check_result(
            "license_review_backlog",
            validate_license_review_backlog(
                backlog_path=license_review_backlog_path,
                markdown_path=license_review_markdown_path,
                dependency_decisions_path=dependency_decisions_path,
            ),
        ),
        check_result(
            "technical_selection_backlog",
            validate_technical_selection_backlog(
                backlog_path=technical_selection_path,
                markdown_path=technical_selection_markdown_path,
                matrix_path=dependency_matrix_path,
            ),
        ),
        check_result(
            "dependency_install_plan",
            validate_dependency_install_plan(
                plan_path=dependency_install_plan_path,
                matrix_path=dependency_matrix_path,
            ),
        ),
        check_result("agent_tool_coverage", validate_agent_tool_coverage(work_packages_path, tool_scorecard_path)),
        check_result(
            "subsystem_tool_coverage",
            validate_subsystem_tool_coverage(open_source_stack_path, tool_scorecard_path),
        ),
        check_result(
            "dependency_decision_tool_coverage",
            validate_dependency_decision_tool_coverage(dependency_decisions_path, tool_scorecard_path),
        ),
        check_result(
            "technical_adoption_alignment",
            validate_technical_adoption_alignment(
                tool_scorecard_path,
                technical_selection_path,
                technical_adoption_path,
            ),
        ),
        check_result(
            "architecture_contracts",
            validate_architecture_contracts(
                work_packages_path,
                open_source_stack_path,
                task_cards_path,
                agent_briefings_path,
                agent_handoffs_path,
                dependency_decisions_path,
            ),
        ),
        check_result("agent_acceptance_safety", acceptance_plan_result(work_packages_path)),
    ]
    error_count = sum(item["error_count"] for item in checks)
    warning_count = sum(item["warning_count"] for item in checks)
    return {
        "format": "project_contracts_validation_v1",
        "valid": all(item["valid"] for item in checks),
        "check_count": len(checks),
        "error_count": error_count,
        "warning_count": warning_count,
        "checks": checks,
    }


def main() -> None:
    args = parse_args()
    summary = validate_project_contracts(
        args.work_packages,
        args.open_source_stack,
        args.dependency_decisions,
        args.task_cards,
        args.agent_briefings,
        args.agent_handoffs,
        agent_status_report_path=args.agent_status_report,
        agent_status_markdown_path=args.agent_status_markdown,
        agent_runbook_path=args.agent_runbook,
        agent_backlog_path=args.agent_backlog,
        agent_backlog_markdown_path=args.agent_backlog_markdown,
        agent_execution_queue_path=args.agent_execution_queue,
        agent_acceptance_run_path=args.agent_acceptance_run,
        project_input_plan_path=args.project_input_plan,
        remaining_input_gaps_path=args.remaining_input_gaps,
        remaining_input_gaps_markdown_path=args.remaining_input_gaps_markdown,
        project_input_prepare_path=args.project_input_prepare,
        detection_annotation_input_prep_path=args.detection_annotation_input_prep,
        ocr_annotation_input_prep_path=args.ocr_annotation_input_prep,
        project_progress_audit_path=args.project_progress_audit,
        project_progress_markdown_path=args.project_progress_markdown,
        project_next_action_path=args.project_next_action,
        project_next_action_markdown_path=args.project_next_action_markdown,
        quality_gates_path=args.quality_gates,
        live_readiness_status_path=args.live_readiness_status,
        live_readiness_run_path=args.live_readiness_run,
        window_diagnostics_path=args.window_diagnostics,
        live_readiness_probe_run_path=args.live_readiness_probe_run,
        screen_phase_path=args.screen_phase,
        agent_dispatch_path=args.agent_dispatch,
        tool_scorecard_path=args.tool_scorecard,
        tool_decisions_path=args.tool_decisions,
        tool_decisions_markdown_path=args.tool_decisions_markdown,
        license_review_backlog_path=args.license_review_backlog,
        license_review_markdown_path=args.license_review_markdown,
        technical_selection_path=args.technical_selection,
        technical_selection_markdown_path=args.technical_selection_markdown,
        dependency_matrix_path=args.dependency_matrix,
        dependency_install_plan_path=args.dependency_install_plan,
        technical_adoption_path=args.technical_adoption,
        pipeline_paths=paths_from_args(args),
        readiness_history_path=args.readiness_history,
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
