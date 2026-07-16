# Agent Execution Plan

- Format: `agent_execution_plan_v1`
- Inputs: 6
- Waves: 6
- Current ready agents: A8

## Wave 1

| Priority | Owner | Input | Live | Manual | Affected Agents | Subsystems | First Command |
| ---: | --- | --- | --- | --- | --- | --- | --- |
| 1 | A8 | recording_readiness | true | false | A2, A8 | pipeline_infra | python tools/refresh_live_status.py --config config.local.json --out live_status_refresh.json |

## Wave 2

| Priority | Owner | Input | Live | Manual | Affected Agents | Subsystems | First Command |
| ---: | --- | --- | --- | --- | --- | --- | --- |
| 2 | A2 | observations | true | false | A2, A6 | annotation_dataset | python record_observations.py --config config.local.json --out observations --seconds 300 --fps 1 |

## Wave 3

| Priority | Owner | Input | Live | Manual | Affected Agents | Subsystems | First Command |
| ---: | --- | --- | --- | --- | --- | --- | --- |
| 4 | A2 | cvat_frames | false | false | A2 | annotation_dataset | python tools/export_cvat_frames.py --input observations --out dataset/cvat_frames --every 5 |

## Wave 4

| Priority | Owner | Input | Live | Manual | Affected Agents | Subsystems | First Command |
| ---: | --- | --- | --- | --- | --- | --- | --- |
| 3 | A2 | detection_manifest | false | true | A2, A3, A6 | annotation_dataset | python tools/build_detection_dataset.py --frames-manifest dataset/cvat_frames/manifest.json --out dataset/detection_manifest.json |

## Wave 5

| Priority | Owner | Input | Live | Manual | Affected Agents | Subsystems | First Command |
| ---: | --- | --- | --- | --- | --- | --- | --- |
| 5 | A3 | detection_predictions | false | false | A3, A6 | tracking, world_detection | python tools/export_detection_predictions.py --manifest dataset/detection_manifest.json --engine rfdetr --out dataset/detection_predictions.json --allow-missing-engine |

## Wave 6

| Priority | Owner | Input | Live | Manual | Affected Agents | Subsystems | First Command |
| ---: | --- | --- | --- | --- | --- | --- | --- |
| 6 | A6 | quality_gates | false | false | A3, A6 | evaluation | python tools/summarize_quality_gates.py --dataset-validation dataset/validation_summary.json --observation-summary observations/summary.json --policy-replay observations/policy_replay.json --detection-eval dataset/detection_eval.json --ocr-eval dataset/ocr_eval.json --out quality_gates.json |
