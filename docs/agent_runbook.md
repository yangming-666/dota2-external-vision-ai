# Agent Runbook

- Format: `agent_runbook_v1`
- Current wave: 1
- Ready agents: A8

| Agent | Status | Recommended Action | Target | Command |
| --- | --- | --- | --- | --- |
| A1 | waiting | acceptance_or_idle |  | python -m pytest tests/test_hud_layout.py tests/test_config.py tests/test_screen_capture.py tests/test_window_utils.py |
| A10 | pipeline_done | blocked | hud_ocr |  |
| A2 | waiting | wait_for_or_prepare_input | observations | python record_observations.py --config config.local.json --out observations --seconds 300 --fps 1 |
| A3 | waiting | wait_for_or_prepare_input | detection_predictions | python tools/export_detection_predictions.py --manifest dataset/detection_manifest.json --engine rfdetr --out dataset/detection_predictions.json --allow-missing-engine |
| A4 | waiting | blocked | policy |  |
| A5 | waiting | blocked | input_safety |  |
| A6 | waiting | wait_for_or_prepare_input | quality_gates | python tools/summarize_quality_gates.py --dataset-validation dataset/validation_summary.json --observation-summary observations/summary.json --policy-replay observations/policy_replay.json --detection-eval dataset/detection_eval.json --ocr-eval dataset/ocr_eval.json --out quality_gates.json |
| A7 | waiting | acceptance_or_idle |  | python tools/validate_open_source_stack.py --input open_source_stack.json |
| A8 | ready | run_pipeline_step | check_recording_readiness | python tools/check_recording_readiness.py --config config.local.json --out recording_readiness.json --debug-dir readiness_debug |
| A9 | waiting | acceptance_or_idle |  | python -m pytest tests/test_state_fusion.py tests/test_replay_policy.py |
