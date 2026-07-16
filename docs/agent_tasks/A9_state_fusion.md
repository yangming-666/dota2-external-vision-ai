# A9: State Fusion

Status: `in_progress`

## Scope

Fuse HUD, detection, and tracking into strategy-facing GameState.

## Owned Paths

- `vision_ai/state_fusion.py`
- `vision_ai/types.py`

## Not Responsible For

- detector training
- input backends

## Open Source Stack

- Python dataclasses
- typed JSON schemas
- Pydantic models if schema enforcement grows

## Deliverables

- state_fusion_v1
- FusionMetadata
- tracks/detections to visible enemies

## Acceptance Commands

- `python -m pytest tests/test_state_fusion.py tests/test_replay_policy.py`

## Package Safety Boundary

- confidence_preserving
- no_game_api_assumptions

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
