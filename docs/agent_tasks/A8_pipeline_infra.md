# A8: Pipeline/Infra

Status: `in_progress`

## Scope

Typed config, event logging, project metadata, environment checks, pipeline utilities.

## Owned Paths

- `vision_ai/config.py`
- `vision_ai/events.py`
- `pyproject.toml`
- `tools/check_environment.py`
- `tools/check_code_quality.py`
- `tools/check_recording_readiness.py`
- `tools/ensure_dota2_window.py`
- `tools/run_live_readiness.py`
- `tools/validate_live_readiness_run.py`
- `tools/refresh_live_status.py`
- `tools/export_live_readiness_status.py`
- `tools/validate_live_readiness_status.py`
- `tools/validate_live_readiness_probe_run.py`
- `tools/suggest_config_from_readiness.py`
- `tools/suggest_config_from_image.py`
- `tools/apply_config_suggestion.py`
- `tools/auto_configure_readiness.py`
- `tools/wait_for_recording_readiness.py`
- `tools/plan_offline_pipeline.py`
- `tools/run_pipeline_step.py`
- `tools/prepare_project_inputs.py`
- `tools/prepare_detection_annotation_inputs.py`
- `tools/validate_detection_annotation_input_prep.py`
- `tools/prepare_ocr_annotation_inputs.py`
- `tools/validate_ocr_annotation_input_prep.py`
- `tools/prepare_agent_dependencies.py`
- `tools/export_project_input_plan.py`
- `tools/export_remaining_input_gaps.py`
- `tools/validate_remaining_input_gaps.py`
- `tools/export_agent_execution_plan.py`
- `tools/export_agent_execution_queue.py`
- `tools/export_agent_runbook.py`
- `tools/run_agent_execution_queue.py`
- `tools/export_goal_completion_audit.py`
- `tools/run_ready_agent.py`
- `tools/next_project_action.py`
- `tools/audit_project_progress.py`
- `tools/validate_project_progress_audit.py`
- `tools/validate_project_input_prepare.py`
- `tools/advance_project.py`
- `tools/run_agent_acceptance.py`
- `tools/export_agent_briefings.py`
- `tools/export_agent_dispatch.py`
- `tools/export_agent_handoffs.py`
- `tools/export_agent_status_report.py`
- `tools/validate_agent_status_report.py`
- `tools/export_agent_backlog.py`
- `tools/validate_agent_backlog.py`
- `tools/validate_agent_briefings.py`
- `tools/validate_agent_dispatch.py`
- `tools/validate_agent_handoffs.py`
- `tools/validate_agent_execution_queue.py`
- `tools/validate_agent_acceptance_run.py`
- `tools/validate_agent_runbook.py`
- `tools/validate_technical_adoption_alignment.py`
- `tools/validate_project_entrypoints.py`
- `tools/validate_project_next_action.py`
- `tools/validate_goal_completion_audit.py`
- `tools/validate_project_contracts.py`
- `tools/validate_agent_artifacts_refresh.py`
- `tools/refresh_agent_artifacts.py`

## Not Responsible For

- vision models
- policy behavior

## Open Source Stack

- Pydantic
- pytest
- ruff

## Deliverables

- typed AppConfig
- vision_ai_event_v1
- pyproject config
- environment_check_v1
- code_quality_check_v1
- recording_readiness_v1
- dota2_window_ensure_v1
- live_readiness_run_v1
- live_readiness_run_validation_v1
- live_status_refresh_v1
- live_readiness_status_v1
- live_readiness_status_validation_v1
- live_readiness_probe_run_validation_v1
- recording_readiness_display_diagnostics_v1
- config_suggestion_from_readiness_v1
- config_suggestion_from_image_entrypoint
- config_suggestion_apply_v1
- config_suggestion_rollback_v1
- recording_readiness_auto_configure_v1
- recording_readiness_wait_v1
- offline_pipeline_plan_v1
- pipeline_step_run_v1
- project_input_prepare_v1
- project_input_prepare_validation_v1
- detection_annotation_input_prep_v1
- detection_annotation_input_prep_validation_v1
- ocr_annotation_input_prep_v1
- ocr_annotation_input_prep_validation_v1
- agent_dependency_prepare_v1
- project_input_plan_v1
- remaining_input_gaps_v1
- remaining_input_gaps_validation_v1
- agent_execution_plan_v1
- agent_execution_queue_v1
- agent_runbook_v1
- agent_execution_queue_run_v1
- goal_completion_audit_v1
- ready_agent_run_v1
- project_next_action_v1
- project_progress_audit_v1
- project_progress_audit_validation_v1
- project_advance_v1
- agent_acceptance_plan_v1
- agent_briefing_v1
- agent_dispatch_board_v1
- agent_handoff_v1
- agent_status_report_v1
- agent_status_report_validation_v1
- agent_backlog_v1
- agent_backlog_validation_v1
- agent_briefings_validation_v1
- agent_dispatch_validation_v1
- agent_handoffs_validation_v1
- agent_execution_queue_validation_v1
- agent_acceptance_run_validation_v1
- agent_runbook_validation_v1
- technical_adoption_alignment_validation_v1
- project_entrypoints_validation_v1
- project_next_action_validation_v1
- goal_completion_audit_validation_v1
- project_contracts_validation_v1
- agent_artifacts_refresh_validation_v1
- agent_artifacts_refresh_v1

## Acceptance Commands

- `python -m pytest tests/test_config.py tests/test_events.py tests/test_check_environment.py tests/test_check_code_quality.py tests/test_check_recording_readiness.py tests/test_ensure_dota2_window.py tests/test_run_live_readiness.py tests/test_validate_live_readiness_run.py tests/test_refresh_live_status.py tests/test_export_live_readiness_status.py tests/test_validate_live_readiness_status.py tests/test_validate_live_readiness_probe_run.py tests/test_suggest_config_from_readiness.py tests/test_suggest_config_from_image.py tests/test_auto_configure_readiness.py tests/test_wait_for_recording_readiness.py tests/test_plan_offline_pipeline.py tests/test_run_pipeline_step.py tests/test_prepare_project_inputs.py tests/test_validate_project_input_prepare.py tests/test_prepare_detection_annotation_inputs.py tests/test_validate_detection_annotation_input_prep.py tests/test_prepare_ocr_annotation_inputs.py tests/test_validate_ocr_annotation_input_prep.py tests/test_prepare_agent_dependencies.py tests/test_export_project_input_plan.py tests/test_export_remaining_input_gaps.py tests/test_validate_remaining_input_gaps.py tests/test_export_agent_execution_plan.py tests/test_export_agent_execution_queue.py tests/test_export_agent_runbook.py tests/test_run_agent_execution_queue.py tests/test_run_ready_agent.py tests/test_next_project_action.py tests/test_audit_project_progress.py tests/test_validate_project_progress_audit.py tests/test_advance_project.py tests/test_run_agent_acceptance.py tests/test_export_agent_briefings.py tests/test_export_agent_dispatch.py tests/test_export_agent_handoffs.py tests/test_export_agent_status_report.py tests/test_validate_agent_status_report.py tests/test_export_agent_backlog.py tests/test_validate_agent_backlog.py tests/test_validate_agent_briefings.py tests/test_validate_agent_dispatch.py tests/test_validate_agent_handoffs.py tests/test_validate_agent_execution_queue.py tests/test_validate_agent_runbook.py tests/test_validate_technical_adoption_alignment.py tests/test_validate_project_entrypoints.py`

## Package Safety Boundary

- configuration_only
- no_real_input

## Global Safety Boundary

- no_process_memory_read
- no_packet_or_realtime_game_data
- no_dll_injection
- no_hooks
- no_anti_cheat_bypass
- no_network_match_automation
- dry_run_by_default

## Handoff Rules

- Work only inside owned paths unless the main agent explicitly expands scope.
- Keep outputs verifiable with the acceptance commands above.
- Do not add memory reads, hooks, injection, anti-cheat bypass, or network match automation.
- Prefer existing open-source stack boundaries over inventing new frameworks.
