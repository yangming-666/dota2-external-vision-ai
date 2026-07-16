# A3: Detection/Tracking

Status: `in_progress`

## Scope

Detector protocol, adapter boundaries, Norfair tracking adapter, detection prediction export.

## Owned Paths

- `vision_ai/detection.py`
- `vision_ai/detectors/`
- `vision_ai/tracking.py`
- `tools/export_detection_predictions.py`
- `tools/summarize_detection_technical_eval.py`

## Not Responsible For

- HUD OCR
- policy
- input safety

## Open Source Stack

- MMDetection
- RF-DETR
- YOLOX
- ByteTrack
- Norfair

## Deliverables

- Detector protocol
- adapter stubs
- simple tracker protocol fixture
- NorfairTracker adapter
- detection_predictions_v1
- detection_technical_eval_v1

## Acceptance Commands

- `python -m pytest tests/test_detection_tracking.py tests/test_detector_adapters.py tests/test_export_detection_predictions.py tests/test_summarize_detection_technical_eval.py`

## Package Safety Boundary

- adapter_boundary_only
- offline_prediction_export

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
