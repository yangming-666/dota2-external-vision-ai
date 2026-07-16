# Agent Backlog

- Format: `agent_backlog_v1`
- Valid: `true`
- Tasks: 22
- Ready tasks: 1
- Blocked tasks: 21

| Agent | Kind | Task | Priority | Detail |
| --- | --- | --- | ---: | --- |
| A8 Pipeline/Infra | ready_pipeline_step | check_recording_readiness | 100 | python tools/check_recording_readiness.py --config config.local.json --out recording_readiness.json --debug-dir readiness_debug |
| A10 HUD OCR | dependency_blocker | hud_ocr | 70 | ocr_annotations_v1 labels for current HUD scale |
| A3 Detection/Tracking | dependency_blocker | tracking | 70 | stable detection_predictions_v1 stream |
| A3 Detection/Tracking | dependency_blocker | world_detection | 70 | labeled detection_manifest_v1 samples, offline detection evaluation baseline |
| A4 Policy | dependency_blocker | policy | 70 | stable GameState confidence fields |
| A5 Input/Safety | dependency_blocker | input_safety | 70 | offline quality gates pass, manual local-practice-only approval |
| A6 Evaluation/QA | dependency_blocker | evaluation | 70 | non-trivial observations.jsonl corpus |
| A2 Dataset/Annotation | blocked_pipeline_step | build_detection_dataset | 50 | dataset/cvat_frames/manifest.json |
| A2 Dataset/Annotation | blocked_pipeline_step | export_coco_detection | 50 | dataset/detection_manifest.json |
| A2 Dataset/Annotation | blocked_pipeline_step | export_cvat_frames | 50 | observations/observations.jsonl |
| A2 Dataset/Annotation | blocked_pipeline_step | record_observations | 50 | recording_readiness.json:ready |
| A2 Dataset/Annotation | blocked_pipeline_step | summarize_detection_annotation_plan | 50 | dataset/detection_manifest.json |
| A2 Dataset/Annotation | blocked_pipeline_step | validate_detection_dataset | 50 | dataset/detection_manifest.json |
| A3 Detection/Tracking | blocked_pipeline_step | export_detection_predictions | 50 | dataset/detection_manifest.json |
| A3 Detection/Tracking | blocked_pipeline_step | summarize_detection_technical_eval | 50 | dataset/detection_manifest.json, dataset/detection_predictions.json, dataset/detection_eval.json |
| A6 Evaluation/QA | blocked_pipeline_step | evaluate_detection_predictions | 50 | dataset/detection_manifest.json, dataset/detection_predictions.json |
| A6 Evaluation/QA | blocked_pipeline_step | evaluate_observations | 50 | observations/observations.jsonl |
| A6 Evaluation/QA | blocked_pipeline_step | export_detection_overlays | 50 | dataset/detection_manifest.json, dataset/detection_predictions.json |
| A6 Evaluation/QA | blocked_pipeline_step | replay_policy | 50 | observations/observations.jsonl |
| A6 Evaluation/QA | blocked_pipeline_step | summarize_quality_gates | 50 | dataset/validation_summary.json, observations/summary.json, observations/policy_replay.json, dataset/detection_eval.json |
| A8 Pipeline/Infra | blocked_pipeline_step | suggest_config_from_readiness | 50 | recording_readiness.json:phase=roi_mismatch_recalibration_available |
| A8 Pipeline/Infra | dependency_blocker | event_bus | 40 | measured need for async decoupling |
