# A2: Dataset/Annotation

Status: `in_progress`

## Scope

Observation recording, CVAT frame export, detection manifest validation, COCO export.

## Owned Paths

- `record_observations.py`
- `tools/export_cvat_frames.py`
- `tools/build_detection_dataset.py`
- `tools/validate_detection_dataset.py`
- `tools/summarize_detection_annotation_plan.py`
- `tools/export_coco_detection.py`

## Not Responsible For

- model training
- policy
- real input

## Open Source Stack

- CVAT
- COCO
- future supervision

## Deliverables

- observations.jsonl
- observation_session_v1
- CVAT frame manifest
- detection_manifest_v1
- detection_annotation_plan_v1
- validation summary
- COCO annotations

## Acceptance Commands

- `python -m pytest tests/test_record_observations.py tests/test_export_cvat_frames.py tests/test_build_detection_dataset.py tests/test_validate_detection_dataset.py tests/test_summarize_detection_annotation_plan.py tests/test_export_coco_detection.py`

## Package Safety Boundary

- offline_files_only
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
