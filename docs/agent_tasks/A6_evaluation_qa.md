# A6: Evaluation/QA

Status: `in_progress`

## Scope

Offline observation, policy, detection, OCR, overlay, and quality-gate evaluation.

## Owned Paths

- `tools/evaluate_observations.py`
- `tools/evaluation_tables.py`
- `tools/replay_policy.py`
- `tools/evaluate_detection_predictions.py`
- `tools/export_detection_overlays.py`
- `tools/summarize_quality_gates.py`
- `tests/`

## Not Responsible For

- production strategy
- real input

## Open Source Stack

- pytest
- Roboflow supervision
- Polars
- DuckDB
- future Rerun
- future MLflow

## Deliverables

- observation summary
- Polars/DuckDB evaluation table helper
- policy replay summary
- detection metrics
- overlay images
- supervision overlay backend
- quality_gates_v1

## Acceptance Commands

- `python -m pytest tests/test_evaluate_observations.py tests/test_evaluation_tables.py tests/test_replay_policy.py tests/test_evaluate_detection_predictions.py tests/test_export_detection_overlays.py tests/test_summarize_quality_gates.py`

## Package Safety Boundary

- offline_reports_only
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
