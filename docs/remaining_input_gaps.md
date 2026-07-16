# Remaining Input Gaps

- Format: `remaining_input_gaps_v1`
- Gaps: 6
- Unblocked: 1
- Live-required: 2
- Manual-required: 1

## Live Wait

- Stage: `waiting_for_dota_window`
- Phase: `window_missing`
- Stability: `0/3`
- Action: `open_dota2_or_adjust_config_window_title="Dota 2"`

| Priority | Owner | Gap | Unblocked | Live | Manual | Depends On | First Command |
| ---: | --- | --- | --- | --- | --- | --- | --- |
| 1 | A8 | recording_readiness | true | true | false |  | python tools/refresh_live_status.py --config config.local.json --out live_status_refresh.json |
| 2 | A2 | observations | false | true | false | recording_readiness | python record_observations.py --config config.local.json --out observations --seconds 300 --fps 1 |
| 3 | A2 | detection_manifest | false | false | true | cvat_frames | python tools/build_detection_dataset.py --frames-manifest dataset/cvat_frames/manifest.json --out dataset/detection_manifest.json |
| 4 | A2 | cvat_frames | false | false | false | observations | python tools/export_cvat_frames.py --input observations --out dataset/cvat_frames --every 5 |
| 5 | A3 | detection_predictions | false | false | false | detection_manifest | python tools/export_detection_predictions.py --manifest dataset/detection_manifest.json --engine rfdetr --out dataset/detection_predictions.json --allow-missing-engine |
| 6 | A6 | quality_gates | false | false | false | observations, detection_manifest, detection_predictions, ocr_samples | python tools/summarize_quality_gates.py --dataset-validation dataset/validation_summary.json --observation-summary observations/summary.json --policy-replay observations/policy_replay.json --detection-eval dataset/detection_eval.json --ocr-eval dataset/ocr_eval.json --out quality_gates.json |
