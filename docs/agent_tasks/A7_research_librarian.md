# A7: Research Librarian

Status: `in_progress`

## Scope

Open-source stack tracking, technical-fit evidence, dependency recommendations.

## Owned Paths

- `OPEN_SOURCE_STACK_zh_CN.md`
- `dependency_decisions.json`
- `tools/validate_dependency_decisions.py`
- `tools/export_dependency_matrix.py`
- `tools/export_dependency_install_plan.py`
- `tools/validate_dependency_install_plan.py`
- `tools/export_license_review_backlog.py`
- `tools/validate_license_review_backlog.py`
- `tools/export_technical_selection_backlog.py`
- `tools/validate_technical_selection_backlog.py`
- `tools/export_agent_technical_adoption_plan.py`
- `tools/next_technical_adoption_action.py`
- `tools/export_architecture_execution_map.py`
- `tools/export_tool_selection_scorecard.py`
- `tools/validate_tool_selection_scorecard.py`
- `tools/export_tool_selection_decisions.py`
- `tools/validate_tool_selection_decisions.py`
- `docs/adr/`

## Not Responsible For

- code implementation
- runtime behavior

## Open Source Stack

- official documentation
- official repositories

## Deliverables

- open-source stack matrix
- dependency_decisions_v1
- dependency_capability_matrix_v1
- dependency_install_plan_v1
- dependency_install_plan_validation_v1
- license_review_backlog_v1
- license_review_backlog_validation_v1
- technical_selection_backlog_v1
- technical_selection_backlog_validation_v1
- agent_technical_adoption_plan_v1
- technical_adoption_next_action_v1
- architecture_execution_map_v1
- tool_selection_scorecard_v1
- tool_selection_scorecard_validation_v1
- tool_selection_decisions_v1
- tool_selection_decisions_validation_v1
- technical-fit decision notes
- architecture decision records

## Acceptance Commands

- `python tools/validate_open_source_stack.py --input open_source_stack.json`
- `python tools/validate_dependency_decisions.py --input dependency_decisions.json --open-source-stack open_source_stack.json`
- `python -m pytest tests/test_export_dependency_matrix.py tests/test_export_dependency_install_plan.py tests/test_validate_dependency_install_plan.py tests/test_export_license_review_backlog.py tests/test_validate_license_review_backlog.py tests/test_export_technical_selection_backlog.py tests/test_validate_technical_selection_backlog.py tests/test_export_agent_technical_adoption_plan.py tests/test_next_technical_adoption_action.py tests/test_export_architecture_execution_map.py tests/test_export_tool_selection_scorecard.py tests/test_validate_tool_selection_scorecard.py tests/test_export_tool_selection_decisions.py tests/test_validate_tool_selection_decisions.py`

## Package Safety Boundary

- no_unverified_runtime_claims
- license_metadata_advisory_only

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
