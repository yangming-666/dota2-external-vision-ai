from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.plan_offline_pipeline import PipelinePaths
from tools.refresh_agent_artifacts import refresh_agent_artifacts


def test_refresh_repo_agent_artifacts_to_temp_outputs(tmp_path: Path) -> None:
    summary = refresh_agent_artifacts(
        ROOT / "work_packages.json",
        ROOT / "open_source_stack.json",
        ROOT / "dependency_decisions.json",
        tmp_path / "agent_tasks",
        tmp_path / "agent_briefings",
        tmp_path / "agent_dispatch.json",
        tmp_path / "agent_handoffs",
        tmp_path / "agent_status_report.json",
        tmp_path / "agent_status_report.md",
        tmp_path / "project_progress_audit.json",
        tmp_path / "project_progress_audit.md",
        tmp_path / "agent_backlog.json",
        tmp_path / "agent_backlog.md",
        tmp_path / "license_review_backlog.json",
        tmp_path / "license_review_backlog.md",
        tmp_path / "technical_selection_backlog.json",
        tmp_path / "technical_selection_backlog.md",
        tmp_path / "agent_technical_adoption_plan.json",
        tmp_path / "agent_technical_adoption_plan.md",
        tmp_path / "project_input_plan.json",
        tmp_path / "project_input_plan.md",
        tmp_path / "architecture_execution_map.json",
        tmp_path / "architecture_execution_map.md",
        tmp_path / "agent_execution_plan.json",
        tmp_path / "agent_execution_plan.md",
        tmp_path / "agent_execution_queue.json",
        tmp_path / "agent_execution_queue.md",
        tmp_path / "agent_runbook.json",
        tmp_path / "agent_runbook.md",
        tmp_path / "tool_selection_scorecard.json",
        tmp_path / "tool_selection_scorecard.md",
        tmp_path / "tool_selection_decisions.json",
        tmp_path / "tool_selection_decisions.md",
        tmp_path / "goal_completion_audit.json",
        tmp_path / "goal_completion_audit.md",
        PipelinePaths(
            config=ROOT / "config.local.json",
            environment_check=tmp_path / "environment_check.json",
            recording_readiness=tmp_path / "recording_readiness.json",
            suggested_config=tmp_path / "config.suggested.json",
            config_suggestion=tmp_path / "config_suggestion.json",
            config_backup=tmp_path / "config.local.json.bak",
            config_apply_summary=tmp_path / "config_apply_summary.json",
            readiness_auto_configure=tmp_path / "readiness_auto_configure.json",
            observations_dir=tmp_path / "observations",
            dataset_dir=tmp_path / "dataset",
            ocr_annotations=tmp_path / "ocr_annotations.json",
            ocr_image=tmp_path / "calibration_screenshot.png",
        ),
        tmp_path / "project_next_action.json",
        tmp_path / "project_next_action.md",
        tmp_path / "live_readiness_status.json",
        ROOT / "agent_acceptance_validation_run.json",
        project_input_prepare_path=tmp_path / "project_input_prepare.json",
        detection_annotation_input_prep_path=tmp_path / "detection_annotation_input_prep.json",
        ocr_annotation_input_prep_path=tmp_path / "ocr_annotation_input_prep.json",
    )

    assert summary["format"] == "agent_artifacts_refresh_v1"
    assert summary["valid"] is True
    assert summary["goal_completion_proven_count"] >= 6
    assert summary["goal_completion_incomplete_count"] >= 1
    assert summary["goal_completion_audit_valid"] is True
    assert summary["goal_complete"] is False
    assert summary["artifacts"]["task_card_count"] == 10
    assert summary["artifacts"]["briefing_count"] == 10
    assert summary["artifacts"]["dispatch_agent_count"] == 10
    assert summary["artifacts"]["handoff_count"] == 10
    assert "A8" in summary["artifacts"]["next_ready_agents"]
    assert (tmp_path / "agent_tasks" / "manifest.json").is_file()
    assert (tmp_path / "agent_briefings" / "A10_briefing.json").is_file()
    assert (tmp_path / "agent_dispatch.json").is_file()
    assert (tmp_path / "agent_handoffs" / "A10_handoff.json").is_file()
    assert (tmp_path / "agent_status_report.json").is_file()
    assert (tmp_path / "agent_status_report.md").is_file()
    assert (tmp_path / "project_progress_audit.json").is_file()
    assert (tmp_path / "project_progress_audit.md").is_file()
    assert (tmp_path / "agent_backlog.json").is_file()
    assert (tmp_path / "agent_backlog.md").is_file()
    assert (tmp_path / "license_review_backlog.json").is_file()
    assert (tmp_path / "license_review_backlog.md").is_file()
    assert (tmp_path / "technical_selection_backlog.json").is_file()
    assert (tmp_path / "technical_selection_backlog.md").is_file()
    assert (tmp_path / "agent_technical_adoption_plan.json").is_file()
    assert (tmp_path / "agent_technical_adoption_plan.md").is_file()
    assert (tmp_path / "project_input_plan.json").is_file()
    assert (tmp_path / "project_input_plan.md").is_file()
    assert (tmp_path / "project_input_prepare.json").is_file()
    assert (tmp_path / "detection_annotation_input_prep.json").is_file()
    assert (tmp_path / "ocr_annotation_input_prep.json").is_file()
    assert (tmp_path / "architecture_execution_map.json").is_file()
    assert (tmp_path / "architecture_execution_map.md").is_file()
    assert (tmp_path / "agent_execution_plan.json").is_file()
    assert (tmp_path / "agent_execution_plan.md").is_file()
    assert (tmp_path / "agent_execution_queue.json").is_file()
    assert (tmp_path / "agent_execution_queue.md").is_file()
    assert (tmp_path / "project_next_action.json").is_file()
    assert (tmp_path / "project_next_action.md").is_file()
    assert (tmp_path / "agent_runbook.json").is_file()
    assert (tmp_path / "agent_runbook.md").is_file()
    assert (tmp_path / "tool_selection_scorecard.json").is_file()
    assert (tmp_path / "tool_selection_scorecard.md").is_file()
    assert (tmp_path / "tool_selection_decisions.json").is_file()
    assert (tmp_path / "tool_selection_decisions.md").is_file()
    assert (tmp_path / "goal_completion_audit.json").is_file()
    assert (tmp_path / "goal_completion_audit.md").is_file()
    assert summary["outputs"]["agent_status_report"].endswith("agent_status_report.json")
    assert summary["outputs"]["project_progress_audit"].endswith("project_progress_audit.json")
    assert summary["outputs"]["agent_backlog"].endswith("agent_backlog.json")
    assert summary["outputs"]["license_review_backlog"].endswith("license_review_backlog.json")
    assert summary["outputs"]["technical_selection_backlog"].endswith("technical_selection_backlog.json")
    assert summary["outputs"]["technical_adoption_plan"].endswith("agent_technical_adoption_plan.json")
    assert summary["outputs"]["project_input_plan"].endswith("project_input_plan.json")
    assert summary["outputs"]["project_input_prepare"].endswith("project_input_prepare.json")
    assert summary["outputs"]["detection_annotation_input_prep"].endswith("detection_annotation_input_prep.json")
    assert summary["outputs"]["ocr_annotation_input_prep"].endswith("ocr_annotation_input_prep.json")
    assert summary["outputs"]["architecture_execution_map"].endswith("architecture_execution_map.json")
    assert summary["outputs"]["agent_execution_plan"].endswith("agent_execution_plan.json")
    assert summary["outputs"]["agent_execution_queue"].endswith("agent_execution_queue.json")
    assert summary["outputs"]["project_next_action"].endswith("project_next_action.json")
    assert summary["outputs"]["agent_runbook"].endswith("agent_runbook.json")
    assert summary["outputs"]["tool_selection_scorecard"].endswith("tool_selection_scorecard.json")
    assert summary["outputs"]["tool_selection_decisions"].endswith("tool_selection_decisions.json")
    assert summary["outputs"]["goal_completion_audit"].endswith("goal_completion_audit.json")
    assert summary["artifacts"]["progress_audit_valid"] is True
    assert summary["artifacts"]["backlog_task_count"] > 0
    assert summary["artifacts"]["license_advisory_count"] > 0
    assert summary["artifacts"]["technical_selection_count"] > 0
    assert summary["artifacts"]["technical_adoption_action_count"] > 0
    assert summary["artifacts"]["project_input_count"] > 0
    assert summary["artifacts"]["architecture_execution_subsystem_count"] == 12
    assert summary["artifacts"]["agent_execution_wave_count"] > 0
    assert summary["artifacts"]["agent_runbook_agent_count"] == 10
    assert summary["artifacts"]["agent_execution_queue_ready_count"] > 0
    assert summary["artifacts"]["project_next_action_kind"] in {"agent_execution_queue", "pipeline_step", "none"}
    assert summary["artifacts"]["latest_acceptance_valid"] in {True, False, None}
    assert summary["artifacts"]["tool_selection_subsystem_count"] == 12
    assert summary["artifacts"]["tool_selection_decision_count"] > 0
    assert summary["artifacts"]["goal_completion_proven_count"] >= 6
    assert summary["artifacts"]["goal_completion_incomplete_count"] >= 1
    assert summary["artifacts"]["goal_completion_audit_valid"] is True
    assert summary["artifacts"]["goal_complete"] is False
    assert summary["goal_completion_audit_validation"]["valid"] is True


def test_refresh_agent_artifacts_validation_summary_includes_project_contracts(tmp_path: Path) -> None:
    summary = refresh_agent_artifacts(
        ROOT / "work_packages.json",
        ROOT / "open_source_stack.json",
        ROOT / "dependency_decisions.json",
        tmp_path / "agent_tasks",
        tmp_path / "agent_briefings",
        tmp_path / "agent_dispatch.json",
        tmp_path / "agent_handoffs",
        tmp_path / "agent_status_report.json",
        tmp_path / "agent_status_report.md",
        tmp_path / "project_progress_audit.json",
        tmp_path / "project_progress_audit.md",
        tmp_path / "agent_backlog.json",
        tmp_path / "agent_backlog.md",
        tmp_path / "license_review_backlog.json",
        tmp_path / "license_review_backlog.md",
        tmp_path / "technical_selection_backlog.json",
        tmp_path / "technical_selection_backlog.md",
        tmp_path / "agent_technical_adoption_plan.json",
        tmp_path / "agent_technical_adoption_plan.md",
        tmp_path / "project_input_plan.json",
        tmp_path / "project_input_plan.md",
        tmp_path / "architecture_execution_map.json",
        tmp_path / "architecture_execution_map.md",
        tmp_path / "agent_execution_plan.json",
        tmp_path / "agent_execution_plan.md",
        tmp_path / "agent_execution_queue.json",
        tmp_path / "agent_execution_queue.md",
        tmp_path / "agent_runbook.json",
        tmp_path / "agent_runbook.md",
        tmp_path / "tool_selection_scorecard.json",
        tmp_path / "tool_selection_scorecard.md",
        tmp_path / "tool_selection_decisions.json",
        tmp_path / "tool_selection_decisions.md",
        tmp_path / "goal_completion_audit.json",
        tmp_path / "goal_completion_audit.md",
        project_next_action_path=tmp_path / "project_next_action.json",
        project_next_action_markdown_path=tmp_path / "project_next_action.md",
        live_readiness_status_path=tmp_path / "live_readiness_status.json",
        acceptance_run_path=ROOT / "agent_acceptance_validation_run.json",
        project_input_prepare_path=tmp_path / "project_input_prepare.json",
        detection_annotation_input_prep_path=tmp_path / "detection_annotation_input_prep.json",
        ocr_annotation_input_prep_path=tmp_path / "ocr_annotation_input_prep.json",
    )

    assert summary["validation"]["format"] == "project_contracts_validation_v1"
    assert summary["validation"]["check_count"] == 34
    assert summary["validation"]["error_count"] == 0
    assert summary["goal_completion_audit_validation"]["format"] == "goal_completion_audit_validation_v1"
    assert summary["goal_completion_audit_validation"]["error_count"] == 0
    assert any(check["name"] == "technical_adoption_alignment" for check in summary["validation"]["checks"])
    assert any(check["name"] == "project_entrypoints" for check in summary["validation"]["checks"])
    assert any(check["name"] == "project_input_prepare" for check in summary["validation"]["checks"])
    assert any(check["name"] == "remaining_input_gaps" for check in summary["validation"]["checks"])
    assert any(check["name"] == "detection_annotation_input_prep" for check in summary["validation"]["checks"])
    assert any(check["name"] == "ocr_annotation_input_prep" for check in summary["validation"]["checks"])
    assert any(check["name"] == "project_progress_audit" for check in summary["validation"]["checks"])
    assert any(check["name"] == "project_next_action" for check in summary["validation"]["checks"])
    assert any(check["name"] == "live_readiness_status" for check in summary["validation"]["checks"])
    assert any(check["name"] == "live_readiness_run" for check in summary["validation"]["checks"])
    assert any(check["name"] == "live_readiness_probe_run" for check in summary["validation"]["checks"])
    assert any(check["name"] == "tool_selection_scorecard" for check in summary["validation"]["checks"])
    assert any(check["name"] == "tool_selection_decisions" for check in summary["validation"]["checks"])
    assert any(check["name"] == "license_review_backlog" for check in summary["validation"]["checks"])
    assert any(check["name"] == "technical_selection_backlog" for check in summary["validation"]["checks"])
    assert any(check["name"] == "dependency_install_plan" for check in summary["validation"]["checks"])
    assert any(check["name"] == "agent_dispatch" for check in summary["validation"]["checks"])
    assert any(check["name"] == "agent_backlog" for check in summary["validation"]["checks"])
    assert any(check["name"] == "agent_status_report" for check in summary["validation"]["checks"])
    assert any(check["name"] == "agent_acceptance_run" for check in summary["validation"]["checks"])
    assert any(check["name"] == "quality_gates" for check in summary["validation"]["checks"])
