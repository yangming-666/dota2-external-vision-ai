from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.audit_project_progress import audit_project_progress
from tools.audit_project_progress import render_markdown as render_progress_markdown
from tools.export_agent_backlog import export_agent_backlog
from tools.export_agent_backlog import render_markdown as render_backlog_markdown
from tools.export_agent_briefings import export_agent_briefings
from tools.export_agent_dispatch import export_agent_dispatch
from tools.export_agent_execution_plan import export_agent_execution_plan
from tools.export_agent_execution_plan import render_markdown as render_agent_execution_markdown
from tools.export_agent_execution_queue import export_agent_execution_queue
from tools.export_agent_execution_queue import render_markdown as render_agent_execution_queue_markdown
from tools.export_agent_handoffs import export_agent_handoffs
from tools.export_agent_runbook import export_agent_runbook
from tools.export_agent_runbook import render_markdown as render_agent_runbook_markdown
from tools.export_agent_status_report import export_agent_status_report, render_markdown
from tools.export_agent_task_cards import export_task_cards
from tools.export_agent_technical_adoption_plan import (
    export_agent_technical_adoption_plan_from_artifacts,
)
from tools.export_agent_technical_adoption_plan import (
    render_markdown as render_technical_adoption_markdown,
)
from tools.export_architecture_execution_map import export_architecture_execution_map
from tools.export_architecture_execution_map import render_markdown as render_architecture_execution_markdown
from tools.export_dependency_install_plan import export_dependency_install_plan_from_matrix
from tools.export_dependency_matrix import export_dependency_matrix
from tools.export_goal_completion_audit import export_goal_completion_audit_from_artifacts
from tools.export_goal_completion_audit import render_markdown as render_goal_completion_markdown
from tools.export_license_review_backlog import export_license_review_backlog
from tools.export_license_review_backlog import render_markdown as render_license_review_markdown
from tools.export_live_readiness_status import export_live_readiness_status
from tools.export_project_input_plan import export_project_input_plan
from tools.export_project_input_plan import render_markdown as render_project_input_markdown
from tools.export_remaining_input_gaps import export_remaining_input_gaps
from tools.export_remaining_input_gaps import render_markdown as render_remaining_input_gaps_markdown
from tools.export_technical_selection_backlog import (
    export_technical_selection_backlog_from_matrix,
)
from tools.export_technical_selection_backlog import (
    render_markdown as render_technical_selection_markdown,
)
from tools.export_tool_selection_scorecard import export_tool_selection_scorecard_from_matrix
from tools.export_tool_selection_scorecard import render_markdown as render_tool_selection_scorecard_markdown
from tools.export_tool_selection_decisions import export_tool_selection_decisions_from_scorecard
from tools.export_tool_selection_decisions import render_markdown as render_tool_selection_decisions_markdown
from tools.next_project_action import build_next_action
from tools.next_project_action import render_markdown as render_next_action_markdown
from tools.plan_offline_pipeline import PipelinePaths
from tools.prepare_detection_annotation_inputs import prepare_detection_annotation_inputs
from tools.prepare_ocr_annotation_inputs import prepare_ocr_annotation_inputs
from tools.prepare_project_inputs import prepare_project_inputs
from tools.validate_goal_completion_audit import GOAL_AUDIT_VALIDATION_FORMAT, validate_goal_completion_audit_data
from tools.validate_project_contracts import validate_project_contracts


def comparable_path(path: Path) -> Path:
    try:
        return path.resolve().relative_to(Path.cwd().resolve())
    except ValueError:
        return path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Refresh generated agent artifacts and validate project contracts.")
    parser.add_argument("--work-packages", type=Path, default=Path("work_packages.json"))
    parser.add_argument("--open-source-stack", type=Path, default=Path("open_source_stack.json"))
    parser.add_argument("--dependency-decisions", type=Path, default=Path("dependency_decisions.json"))
    parser.add_argument("--agent-tasks", type=Path, default=Path("docs/agent_tasks"))
    parser.add_argument("--agent-briefings", type=Path, default=Path("docs/agent_briefings"))
    parser.add_argument("--agent-dispatch", type=Path, default=Path("docs/agent_dispatch.json"))
    parser.add_argument("--agent-handoffs", type=Path, default=Path("docs/agent_handoffs"))
    parser.add_argument("--agent-status-report", type=Path, default=Path("docs/agent_status_report.json"))
    parser.add_argument("--agent-status-markdown", type=Path, default=Path("docs/agent_status_report.md"))
    parser.add_argument("--project-progress-audit", type=Path, default=Path("docs/project_progress_audit.json"))
    parser.add_argument("--project-progress-markdown", type=Path, default=Path("docs/project_progress_audit.md"))
    parser.add_argument("--agent-backlog", type=Path, default=Path("docs/agent_backlog.json"))
    parser.add_argument("--agent-backlog-markdown", type=Path, default=Path("docs/agent_backlog.md"))
    parser.add_argument("--license-review-backlog", type=Path, default=Path("docs/license_review_backlog.json"))
    parser.add_argument("--license-review-markdown", type=Path, default=Path("docs/license_review_backlog.md"))
    parser.add_argument(
        "--technical-selection-backlog", type=Path, default=Path("docs/technical_selection_backlog.json")
    )
    parser.add_argument(
        "--technical-selection-markdown", type=Path, default=Path("docs/technical_selection_backlog.md")
    )
    parser.add_argument("--technical-adoption-plan", type=Path, default=Path("docs/agent_technical_adoption_plan.json"))
    parser.add_argument(
        "--technical-adoption-markdown", type=Path, default=Path("docs/agent_technical_adoption_plan.md")
    )
    parser.add_argument("--project-input-plan", type=Path, default=Path("docs/project_input_plan.json"))
    parser.add_argument("--project-input-markdown", type=Path, default=Path("docs/project_input_plan.md"))
    parser.add_argument("--remaining-input-gaps", type=Path, default=Path("docs/remaining_input_gaps.json"))
    parser.add_argument("--remaining-input-gaps-markdown", type=Path, default=Path("docs/remaining_input_gaps.md"))
    parser.add_argument("--project-input-prepare", type=Path, default=Path("project_input_prepare.json"))
    parser.add_argument("--detection-annotation-input-prep", type=Path, default=Path("detection_annotation_input_prep.json"))
    parser.add_argument("--ocr-annotation-input-prep", type=Path, default=Path("ocr_annotation_input_prep.json"))
    parser.add_argument("--architecture-execution-map", type=Path, default=Path("docs/architecture_execution_map.json"))
    parser.add_argument(
        "--architecture-execution-markdown", type=Path, default=Path("docs/architecture_execution_map.md")
    )
    parser.add_argument("--agent-execution-plan", type=Path, default=Path("docs/agent_execution_plan.json"))
    parser.add_argument("--agent-execution-markdown", type=Path, default=Path("docs/agent_execution_plan.md"))
    parser.add_argument("--agent-execution-queue", type=Path, default=Path("docs/agent_execution_queue.json"))
    parser.add_argument("--agent-execution-queue-markdown", type=Path, default=Path("docs/agent_execution_queue.md"))
    parser.add_argument("--agent-runbook", type=Path, default=Path("docs/agent_runbook.json"))
    parser.add_argument("--agent-runbook-markdown", type=Path, default=Path("docs/agent_runbook.md"))
    parser.add_argument("--tool-selection-scorecard", type=Path, default=Path("docs/tool_selection_scorecard.json"))
    parser.add_argument("--tool-selection-markdown", type=Path, default=Path("docs/tool_selection_scorecard.md"))
    parser.add_argument("--tool-selection-decisions", type=Path, default=Path("docs/tool_selection_decisions.json"))
    parser.add_argument("--tool-selection-decisions-markdown", type=Path, default=Path("docs/tool_selection_decisions.md"))
    parser.add_argument("--goal-completion-audit", type=Path, default=Path("docs/goal_completion_audit.json"))
    parser.add_argument("--goal-completion-markdown", type=Path, default=Path("docs/goal_completion_audit.md"))
    parser.add_argument("--project-next-action", type=Path, default=Path("docs/project_next_action.json"))
    parser.add_argument("--project-next-action-markdown", type=Path, default=Path("docs/project_next_action.md"))
    parser.add_argument("--live-readiness-status", type=Path, default=Path("live_readiness_status.json"))
    parser.add_argument("--live-readiness-run", type=Path, default=Path("live_readiness_run.json"))
    parser.add_argument("--window-diagnostics", type=Path, default=Path("live_window_diagnostics.json"))
    parser.add_argument("--readiness-history", type=Path, default=Path("recording_readiness_history.jsonl"))
    parser.add_argument("--screen-phase", type=Path, default=Path("dota_screen_phase.json"))
    parser.add_argument("--acceptance-run", type=Path, default=Path("agent_acceptance_validation_run.json"))
    parser.add_argument("--config", type=Path, default=Path("config.local.json"))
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


def refresh_agent_artifacts(
    work_packages_path: Path,
    open_source_stack_path: Path,
    dependency_decisions_path: Path,
    agent_tasks_dir: Path,
    agent_briefings_dir: Path,
    agent_dispatch_path: Path,
    agent_handoffs_dir: Path,
    agent_status_report_path: Path = Path("docs/agent_status_report.json"),
    agent_status_markdown_path: Path = Path("docs/agent_status_report.md"),
    project_progress_audit_path: Path = Path("docs/project_progress_audit.json"),
    project_progress_markdown_path: Path = Path("docs/project_progress_audit.md"),
    agent_backlog_path: Path = Path("docs/agent_backlog.json"),
    agent_backlog_markdown_path: Path = Path("docs/agent_backlog.md"),
    license_review_backlog_path: Path = Path("docs/license_review_backlog.json"),
    license_review_markdown_path: Path = Path("docs/license_review_backlog.md"),
    technical_selection_backlog_path: Path = Path("docs/technical_selection_backlog.json"),
    technical_selection_markdown_path: Path = Path("docs/technical_selection_backlog.md"),
    technical_adoption_plan_path: Path = Path("docs/agent_technical_adoption_plan.json"),
    technical_adoption_markdown_path: Path = Path("docs/agent_technical_adoption_plan.md"),
    project_input_plan_path: Path = Path("docs/project_input_plan.json"),
    project_input_markdown_path: Path = Path("docs/project_input_plan.md"),
    architecture_execution_map_path: Path = Path("docs/architecture_execution_map.json"),
    architecture_execution_markdown_path: Path = Path("docs/architecture_execution_map.md"),
    agent_execution_plan_path: Path = Path("docs/agent_execution_plan.json"),
    agent_execution_markdown_path: Path = Path("docs/agent_execution_plan.md"),
    agent_execution_queue_path: Path = Path("docs/agent_execution_queue.json"),
    agent_execution_queue_markdown_path: Path = Path("docs/agent_execution_queue.md"),
    agent_runbook_path: Path = Path("docs/agent_runbook.json"),
    agent_runbook_markdown_path: Path = Path("docs/agent_runbook.md"),
    tool_selection_scorecard_path: Path = Path("docs/tool_selection_scorecard.json"),
    tool_selection_markdown_path: Path = Path("docs/tool_selection_scorecard.md"),
    tool_selection_decisions_path: Path = Path("docs/tool_selection_decisions.json"),
    tool_selection_decisions_markdown_path: Path = Path("docs/tool_selection_decisions.md"),
    goal_completion_audit_path: Path = Path("docs/goal_completion_audit.json"),
    goal_completion_markdown_path: Path = Path("docs/goal_completion_audit.md"),
    pipeline_paths: PipelinePaths | None = None,
    project_next_action_path: Path = Path("docs/project_next_action.json"),
    project_next_action_markdown_path: Path = Path("docs/project_next_action.md"),
    live_readiness_status_path: Path = Path("live_readiness_status.json"),
    acceptance_run_path: Path = Path("agent_acceptance_validation_run.json"),
    live_readiness_run_path: Path = Path("live_readiness_run.json"),
    window_diagnostics_path: Path = Path("live_window_diagnostics.json"),
    dependency_matrix_path: Path = Path("dependency_matrix.json"),
    dependency_install_plan_path: Path = Path("dependency_install_plan.json"),
    readiness_history_path: Path = Path("recording_readiness_history.jsonl"),
    screen_phase_path: Path = Path("dota_screen_phase.json"),
    project_input_prepare_path: Path = Path("project_input_prepare.json"),
    detection_annotation_input_prep_path: Path = Path("detection_annotation_input_prep.json"),
    ocr_annotation_input_prep_path: Path = Path("ocr_annotation_input_prep.json"),
    remaining_input_gaps_path: Path | None = None,
    remaining_input_gaps_markdown_path: Path | None = None,
) -> dict[str, Any]:
    paths = pipeline_paths or PipelinePaths()
    remaining_input_gaps_path = remaining_input_gaps_path or project_input_plan_path.with_name("remaining_input_gaps.json")
    remaining_input_gaps_markdown_path = (
        remaining_input_gaps_markdown_path or project_input_plan_path.with_name("remaining_input_gaps.md")
    )
    dependency_matrix = export_dependency_matrix(open_source_stack_path, dependency_decisions_path)
    dependency_matrix_path.write_text(
        json.dumps(dependency_matrix, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    dependency_install_plan = export_dependency_install_plan_from_matrix(
        dependency_matrix, dependency_matrix_path.as_posix()
    )
    dependency_install_plan_path.write_text(
        json.dumps(dependency_install_plan, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    task_manifest = export_task_cards(work_packages_path, agent_tasks_dir)
    briefing_manifest = export_agent_briefings(work_packages_path, open_source_stack_path, agent_briefings_dir, paths)
    dispatch_board = export_agent_dispatch(
        work_packages_path, agent_briefings_dir / "manifest.json", agent_dispatch_path, paths
    )
    handoff_manifest = export_agent_handoffs(
        agent_tasks_dir / "manifest.json",
        agent_briefings_dir / "manifest.json",
        agent_dispatch_path,
        dependency_decisions_path,
        agent_handoffs_dir,
    )
    status_report = export_agent_status_report(
        agent_dispatch_path,
        agent_briefings_dir / "manifest.json",
        agent_handoffs_dir / "manifest.json",
    )
    agent_status_report_path.parent.mkdir(parents=True, exist_ok=True)
    agent_status_report_path.write_text(
        json.dumps(status_report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    agent_status_markdown_path.parent.mkdir(parents=True, exist_ok=True)
    agent_status_markdown_path.write_text(render_markdown(status_report), encoding="utf-8")
    progress_audit = audit_project_progress(
        comparable_path(work_packages_path),
        comparable_path(open_source_stack_path),
        comparable_path(dependency_decisions_path),
        paths,
    )
    project_progress_audit_path.parent.mkdir(parents=True, exist_ok=True)
    project_progress_audit_path.write_text(
        json.dumps(progress_audit, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    project_progress_markdown_path.parent.mkdir(parents=True, exist_ok=True)
    project_progress_markdown_path.write_text(render_progress_markdown(progress_audit), encoding="utf-8")
    backlog = export_agent_backlog(work_packages_path, open_source_stack_path, dependency_decisions_path, paths)
    agent_backlog_path.parent.mkdir(parents=True, exist_ok=True)
    agent_backlog_path.write_text(json.dumps(backlog, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    agent_backlog_markdown_path.parent.mkdir(parents=True, exist_ok=True)
    agent_backlog_markdown_path.write_text(render_backlog_markdown(backlog), encoding="utf-8")
    license_review_backlog = export_license_review_backlog(comparable_path(dependency_decisions_path))
    license_review_backlog_path.parent.mkdir(parents=True, exist_ok=True)
    license_review_backlog_path.write_text(
        json.dumps(license_review_backlog, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    license_review_markdown_path.parent.mkdir(parents=True, exist_ok=True)
    license_review_markdown_path.write_text(render_license_review_markdown(license_review_backlog), encoding="utf-8")
    technical_selection_backlog = export_technical_selection_backlog_from_matrix(
        dependency_matrix,
        dependency_matrix_path.as_posix(),
    )
    technical_selection_backlog_path.parent.mkdir(parents=True, exist_ok=True)
    technical_selection_backlog_path.write_text(
        json.dumps(technical_selection_backlog, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    technical_selection_markdown_path.parent.mkdir(parents=True, exist_ok=True)
    technical_selection_markdown_path.write_text(
        render_technical_selection_markdown(technical_selection_backlog),
        encoding="utf-8",
    )
    tool_selection_scorecard = export_tool_selection_scorecard_from_matrix(dependency_matrix, "generated")
    tool_selection_scorecard_path.parent.mkdir(parents=True, exist_ok=True)
    tool_selection_scorecard_path.write_text(
        json.dumps(tool_selection_scorecard, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    tool_selection_markdown_path.parent.mkdir(parents=True, exist_ok=True)
    tool_selection_markdown_path.write_text(
        render_tool_selection_scorecard_markdown(tool_selection_scorecard),
        encoding="utf-8",
    )
    tool_selection_decisions = export_tool_selection_decisions_from_scorecard(
        tool_selection_scorecard,
        tool_selection_scorecard_path.as_posix(),
    )
    tool_selection_decisions_path.parent.mkdir(parents=True, exist_ok=True)
    tool_selection_decisions_path.write_text(
        json.dumps(tool_selection_decisions, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    tool_selection_decisions_markdown_path.parent.mkdir(parents=True, exist_ok=True)
    tool_selection_decisions_markdown_path.write_text(
        render_tool_selection_decisions_markdown(tool_selection_decisions),
        encoding="utf-8",
    )
    technical_adoption_plan = export_agent_technical_adoption_plan_from_artifacts(
        technical_selection_backlog,
        dependency_install_plan,
        source_technical_selection="generated",
        source_dependency_install_plan=dependency_install_plan_path.as_posix(),
    )
    technical_adoption_plan_path.parent.mkdir(parents=True, exist_ok=True)
    technical_adoption_plan_path.write_text(
        json.dumps(technical_adoption_plan, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    technical_adoption_markdown_path.parent.mkdir(parents=True, exist_ok=True)
    technical_adoption_markdown_path.write_text(
        render_technical_adoption_markdown(technical_adoption_plan),
        encoding="utf-8",
    )
    project_input_plan = export_project_input_plan(paths)
    project_input_plan_path.parent.mkdir(parents=True, exist_ok=True)
    project_input_plan_path.write_text(
        json.dumps(project_input_plan, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    project_input_markdown_path.parent.mkdir(parents=True, exist_ok=True)
    project_input_markdown_path.write_text(render_project_input_markdown(project_input_plan), encoding="utf-8")
    project_input_prepare = prepare_project_inputs(paths)
    project_input_prepare_path.parent.mkdir(parents=True, exist_ok=True)
    project_input_prepare_path.write_text(
        json.dumps(project_input_prepare, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    detection_annotation_input_prep = prepare_detection_annotation_inputs(paths)
    detection_annotation_input_prep_path.parent.mkdir(parents=True, exist_ok=True)
    detection_annotation_input_prep_path.write_text(
        json.dumps(detection_annotation_input_prep, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    ocr_annotation_input_prep = prepare_ocr_annotation_inputs(paths)
    ocr_annotation_input_prep_path.parent.mkdir(parents=True, exist_ok=True)
    ocr_annotation_input_prep_path.write_text(
        json.dumps(ocr_annotation_input_prep, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    architecture_execution_map = export_architecture_execution_map(
        open_source_stack_path,
        work_packages_path,
        dependency_decisions_path,
        project_input_plan_path,
    )
    architecture_execution_map_path.parent.mkdir(parents=True, exist_ok=True)
    architecture_execution_map_path.write_text(
        json.dumps(architecture_execution_map, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    architecture_execution_markdown_path.parent.mkdir(parents=True, exist_ok=True)
    architecture_execution_markdown_path.write_text(
        render_architecture_execution_markdown(architecture_execution_map),
        encoding="utf-8",
    )
    agent_execution_plan = export_agent_execution_plan(
        project_input_plan_path,
        architecture_execution_map_path,
        agent_dispatch_path,
    )
    agent_execution_plan_path.parent.mkdir(parents=True, exist_ok=True)
    agent_execution_plan_path.write_text(
        json.dumps(agent_execution_plan, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    agent_execution_markdown_path.parent.mkdir(parents=True, exist_ok=True)
    agent_execution_markdown_path.write_text(render_agent_execution_markdown(agent_execution_plan), encoding="utf-8")
    agent_runbook = export_agent_runbook(
        agent_dispatch_path,
        agent_execution_plan_path,
        agent_backlog_path,
        agent_briefings_dir / "manifest.json",
    )
    agent_runbook_path.parent.mkdir(parents=True, exist_ok=True)
    agent_runbook_path.write_text(
        json.dumps(agent_runbook, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    agent_runbook_markdown_path.parent.mkdir(parents=True, exist_ok=True)
    agent_runbook_markdown_path.write_text(render_agent_runbook_markdown(agent_runbook), encoding="utf-8")
    agent_execution_queue = export_agent_execution_queue(agent_runbook_path)
    agent_execution_queue_path.parent.mkdir(parents=True, exist_ok=True)
    agent_execution_queue_path.write_text(
        json.dumps(agent_execution_queue, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    agent_execution_queue_markdown_path.parent.mkdir(parents=True, exist_ok=True)
    agent_execution_queue_markdown_path.write_text(
        render_agent_execution_queue_markdown(agent_execution_queue),
        encoding="utf-8",
    )
    live_readiness_status = export_live_readiness_status(
        readiness_path=paths.recording_readiness,
        auto_configure_path=paths.readiness_auto_configure,
        history_path=readiness_history_path,
        screen_phase_path=screen_phase_path,
        project_input_plan_path=project_input_plan_path,
        execution_queue_path=agent_execution_queue_path,
    )
    live_readiness_status_path.parent.mkdir(parents=True, exist_ok=True)
    live_readiness_status_path.write_text(
        json.dumps(live_readiness_status, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    remaining_input_gaps = export_remaining_input_gaps(
        project_input_plan_path=project_input_plan_path,
        quality_gates_path=Path("quality_gates.json"),
        live_readiness_status_path=live_readiness_status_path,
    )
    remaining_input_gaps_path.parent.mkdir(parents=True, exist_ok=True)
    remaining_input_gaps_path.write_text(
        json.dumps(remaining_input_gaps, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    remaining_input_gaps_markdown_path.parent.mkdir(parents=True, exist_ok=True)
    remaining_input_gaps_markdown_path.write_text(
        render_remaining_input_gaps_markdown(remaining_input_gaps),
        encoding="utf-8",
    )
    project_next_action = build_next_action(
        work_packages_path,
        paths,
        live_readiness_status_path,
        agent_execution_queue_path,
        acceptance_run_path,
    )
    project_next_action_path.parent.mkdir(parents=True, exist_ok=True)
    project_next_action_path.write_text(
        json.dumps(project_next_action, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    project_next_action_markdown_path.parent.mkdir(parents=True, exist_ok=True)
    project_next_action_markdown_path.write_text(
        render_next_action_markdown(project_next_action),
        encoding="utf-8",
    )
    validation = validate_project_contracts(
        work_packages_path,
        open_source_stack_path,
        dependency_decisions_path,
        agent_tasks_dir / "manifest.json",
        agent_briefings_dir / "manifest.json",
        agent_handoffs_dir / "manifest.json",
        agent_runbook_path=agent_runbook_path,
        agent_execution_queue_path=agent_execution_queue_path,
        agent_acceptance_run_path=acceptance_run_path,
        project_input_plan_path=project_input_plan_path,
        remaining_input_gaps_path=remaining_input_gaps_path,
        remaining_input_gaps_markdown_path=remaining_input_gaps_markdown_path,
        project_input_prepare_path=project_input_prepare_path,
        detection_annotation_input_prep_path=detection_annotation_input_prep_path,
        ocr_annotation_input_prep_path=ocr_annotation_input_prep_path,
        project_next_action_path=project_next_action_path,
        project_next_action_markdown_path=project_next_action_markdown_path,
        live_readiness_status_path=live_readiness_status_path,
        live_readiness_run_path=live_readiness_run_path,
        window_diagnostics_path=window_diagnostics_path,
        screen_phase_path=screen_phase_path,
        tool_scorecard_path=tool_selection_scorecard_path,
        tool_decisions_path=tool_selection_decisions_path,
        tool_decisions_markdown_path=tool_selection_decisions_markdown_path,
        license_review_backlog_path=license_review_backlog_path,
        license_review_markdown_path=license_review_markdown_path,
        technical_selection_path=technical_selection_backlog_path,
        technical_selection_markdown_path=technical_selection_markdown_path,
        dependency_matrix_path=dependency_matrix_path,
        dependency_install_plan_path=dependency_install_plan_path,
        technical_adoption_path=technical_adoption_plan_path,
        agent_dispatch_path=agent_dispatch_path,
        agent_backlog_path=agent_backlog_path,
        agent_backlog_markdown_path=agent_backlog_markdown_path,
        agent_status_report_path=agent_status_report_path,
        agent_status_markdown_path=agent_status_markdown_path,
        project_progress_audit_path=project_progress_audit_path,
        project_progress_markdown_path=project_progress_markdown_path,
        pipeline_paths=paths,
        readiness_history_path=readiness_history_path,
    )
    if goal_completion_audit_path.resolve() == Path("docs/goal_completion_audit.json").resolve():
        source_project_contracts = Path("project_contracts_validation.json").as_posix()
    else:
        source_project_contracts = "generated:validate_project_contracts"
    goal_completion_audit = export_goal_completion_audit_from_artifacts(
        architecture_map=architecture_execution_map,
        tool_scorecard=tool_selection_scorecard,
        work_packages=json.loads(work_packages_path.read_text(encoding="utf-8")),
        execution_queue=agent_execution_queue,
        project_input_plan=project_input_plan,
        project_contracts=validation,
        source_architecture_map=architecture_execution_map_path.as_posix(),
        source_tool_scorecard=tool_selection_scorecard_path.as_posix(),
        source_work_packages=work_packages_path.as_posix(),
        source_execution_queue=agent_execution_queue_path.as_posix(),
        source_project_input_plan=project_input_plan_path.as_posix(),
        source_project_contracts=source_project_contracts,
    )
    goal_completion_audit_path.parent.mkdir(parents=True, exist_ok=True)
    goal_completion_audit_path.write_text(
        json.dumps(goal_completion_audit, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    goal_completion_markdown = render_goal_completion_markdown(goal_completion_audit)
    goal_completion_markdown_path.parent.mkdir(parents=True, exist_ok=True)
    goal_completion_markdown_path.write_text(goal_completion_markdown, encoding="utf-8")
    goal_completion_validation_issues = validate_goal_completion_audit_data(
        generated=goal_completion_audit,
        markdown_text=goal_completion_markdown,
        expected=export_goal_completion_audit_from_artifacts(
            architecture_map=architecture_execution_map,
            tool_scorecard=tool_selection_scorecard,
            work_packages=json.loads(work_packages_path.read_text(encoding="utf-8")),
            execution_queue=agent_execution_queue,
            project_input_plan=project_input_plan,
            project_contracts=validation,
            source_architecture_map=architecture_execution_map_path.as_posix(),
            source_tool_scorecard=tool_selection_scorecard_path.as_posix(),
            source_work_packages=work_packages_path.as_posix(),
            source_execution_queue=agent_execution_queue_path.as_posix(),
            source_project_input_plan=project_input_plan_path.as_posix(),
            source_project_contracts=source_project_contracts,
        ),
    )
    goal_completion_validation = {
        "format": GOAL_AUDIT_VALIDATION_FORMAT,
        "valid": not goal_completion_validation_issues,
        "error_count": len(goal_completion_validation_issues),
        "warning_count": 0,
        "issues": goal_completion_validation_issues,
    }
    return {
        "format": "agent_artifacts_refresh_v1",
        "valid": validation["valid"] and goal_completion_validation["valid"],
        "goal_completion_proven_count": goal_completion_audit["proven_count"],
        "goal_completion_incomplete_count": goal_completion_audit["incomplete_count"],
        "goal_completion_audit_valid": goal_completion_validation["valid"],
        "goal_complete": goal_completion_audit["goal_complete"],
        "artifacts": {
            "task_card_count": task_manifest["card_count"],
            "briefing_count": briefing_manifest["briefing_count"],
            "dispatch_agent_count": dispatch_board["agent_count"],
            "handoff_count": handoff_manifest["handoff_count"],
            "next_ready_agents": dispatch_board["next_ready_agents"],
            "progress_audit_valid": progress_audit["valid"],
            "backlog_task_count": backlog["task_count"],
            "license_advisory_count": license_review_backlog["review_count"],
            "dependency_install_action_count": dependency_install_plan["entry_count"],
            "dependency_conflict_count": len(dependency_matrix.get("dependency_conflicts", [])),
            "technical_selection_count": technical_selection_backlog["entry_count"],
            "tool_selection_subsystem_count": tool_selection_scorecard["subsystem_count"],
            "tool_selection_decision_count": tool_selection_decisions["decision_count"],
            "technical_adoption_action_count": technical_adoption_plan["action_count"],
            "project_input_count": project_input_plan["input_count"],
            "architecture_execution_subsystem_count": architecture_execution_map["subsystem_count"],
            "agent_execution_wave_count": agent_execution_plan["wave_count"],
            "agent_runbook_agent_count": agent_runbook["agent_count"],
            "agent_execution_queue_ready_count": agent_execution_queue["ready_count"],
            "project_next_action_kind": project_next_action.get("recommended", {}).get("kind")
            if isinstance(project_next_action.get("recommended"), dict)
            else None,
            "latest_acceptance_valid": project_next_action.get("recommended", {})
            .get("latest_acceptance_validation", {})
            .get("valid")
            if isinstance(project_next_action.get("recommended"), dict)
            else None,
            "goal_completion_proven_count": goal_completion_audit["proven_count"],
            "goal_completion_incomplete_count": goal_completion_audit["incomplete_count"],
            "goal_completion_audit_valid": goal_completion_validation["valid"],
            "goal_complete": goal_completion_audit["goal_complete"],
        },
        "outputs": {
            "agent_tasks_manifest": (agent_tasks_dir / "manifest.json").as_posix(),
            "agent_briefings_manifest": (agent_briefings_dir / "manifest.json").as_posix(),
            "agent_dispatch": agent_dispatch_path.as_posix(),
            "agent_handoffs_manifest": (agent_handoffs_dir / "manifest.json").as_posix(),
            "agent_status_report": agent_status_report_path.as_posix(),
            "agent_status_markdown": agent_status_markdown_path.as_posix(),
            "project_progress_audit": project_progress_audit_path.as_posix(),
            "project_progress_markdown": project_progress_markdown_path.as_posix(),
            "agent_backlog": agent_backlog_path.as_posix(),
            "agent_backlog_markdown": agent_backlog_markdown_path.as_posix(),
            "license_review_backlog": license_review_backlog_path.as_posix(),
            "license_review_markdown": license_review_markdown_path.as_posix(),
            "dependency_matrix": dependency_matrix_path.as_posix(),
            "dependency_install_plan": dependency_install_plan_path.as_posix(),
            "technical_selection_backlog": technical_selection_backlog_path.as_posix(),
            "technical_selection_markdown": technical_selection_markdown_path.as_posix(),
            "tool_selection_scorecard": tool_selection_scorecard_path.as_posix(),
            "tool_selection_markdown": tool_selection_markdown_path.as_posix(),
            "tool_selection_decisions": tool_selection_decisions_path.as_posix(),
            "tool_selection_decisions_markdown": tool_selection_decisions_markdown_path.as_posix(),
            "technical_adoption_plan": technical_adoption_plan_path.as_posix(),
            "technical_adoption_markdown": technical_adoption_markdown_path.as_posix(),
            "project_input_plan": project_input_plan_path.as_posix(),
            "project_input_markdown": project_input_markdown_path.as_posix(),
            "remaining_input_gaps": remaining_input_gaps_path.as_posix(),
            "remaining_input_gaps_markdown": remaining_input_gaps_markdown_path.as_posix(),
            "project_input_prepare": project_input_prepare_path.as_posix(),
            "detection_annotation_input_prep": detection_annotation_input_prep_path.as_posix(),
            "ocr_annotation_input_prep": ocr_annotation_input_prep_path.as_posix(),
            "architecture_execution_map": architecture_execution_map_path.as_posix(),
            "architecture_execution_markdown": architecture_execution_markdown_path.as_posix(),
            "agent_execution_plan": agent_execution_plan_path.as_posix(),
            "agent_execution_markdown": agent_execution_markdown_path.as_posix(),
            "agent_execution_queue": agent_execution_queue_path.as_posix(),
            "agent_execution_queue_markdown": agent_execution_queue_markdown_path.as_posix(),
            "project_next_action": project_next_action_path.as_posix(),
            "project_next_action_markdown": project_next_action_markdown_path.as_posix(),
            "live_readiness_status": live_readiness_status_path.as_posix(),
            "live_readiness_run": live_readiness_run_path.as_posix(),
            "window_diagnostics": window_diagnostics_path.as_posix(),
            "agent_runbook": agent_runbook_path.as_posix(),
            "agent_runbook_markdown": agent_runbook_markdown_path.as_posix(),
            "goal_completion_audit": goal_completion_audit_path.as_posix(),
            "goal_completion_markdown": goal_completion_markdown_path.as_posix(),
        },
        "validation": validation,
        "goal_completion_audit_validation": goal_completion_validation,
    }


def main() -> None:
    args = parse_args()
    summary = refresh_agent_artifacts(
        args.work_packages,
        args.open_source_stack,
        args.dependency_decisions,
        args.agent_tasks,
        args.agent_briefings,
        args.agent_dispatch,
        args.agent_handoffs,
        args.agent_status_report,
        args.agent_status_markdown,
        args.project_progress_audit,
        args.project_progress_markdown,
        args.agent_backlog,
        args.agent_backlog_markdown,
        args.license_review_backlog,
        args.license_review_markdown,
        args.technical_selection_backlog,
        args.technical_selection_markdown,
        args.technical_adoption_plan,
        args.technical_adoption_markdown,
        args.project_input_plan,
        args.project_input_markdown,
        args.architecture_execution_map,
        args.architecture_execution_markdown,
        args.agent_execution_plan,
        args.agent_execution_markdown,
        args.agent_execution_queue,
        args.agent_execution_queue_markdown,
        args.agent_runbook,
        args.agent_runbook_markdown,
        args.tool_selection_scorecard,
        args.tool_selection_markdown,
        args.tool_selection_decisions,
        args.tool_selection_decisions_markdown,
        args.goal_completion_audit,
        args.goal_completion_markdown,
        PipelinePaths(
            config=args.config,
            code_quality=args.code_quality,
            recording_readiness=args.recording_readiness,
            suggested_config=args.suggested_config,
            config_suggestion=args.config_suggestion,
            config_backup=args.config_backup,
            config_apply_summary=args.config_apply_summary,
            readiness_auto_configure=args.readiness_auto_configure,
            observations_dir=args.observations,
            dataset_dir=args.dataset,
        ),
        args.project_next_action,
        args.project_next_action_markdown,
        args.live_readiness_status,
        args.acceptance_run,
        args.live_readiness_run,
        args.window_diagnostics,
        readiness_history_path=args.readiness_history,
        screen_phase_path=args.screen_phase,
        project_input_prepare_path=args.project_input_prepare,
        detection_annotation_input_prep_path=args.detection_annotation_input_prep,
        ocr_annotation_input_prep_path=args.ocr_annotation_input_prep,
        remaining_input_gaps_path=args.remaining_input_gaps,
        remaining_input_gaps_markdown_path=args.remaining_input_gaps_markdown,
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
