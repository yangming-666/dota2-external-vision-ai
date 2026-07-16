# A5: Input/Safety

Status: `in_progress`

## Scope

Action queue, dry-run backend, SendInput/HID boundary, rate limits, high-risk filtering.

## Owned Paths

- `vision_ai/actions.py`
- `vision_ai/input_controller.py`

## Not Responsible For

- vision models
- policy semantics

## Open Source Stack

- dry-run backend
- Windows SendInput
- pyserial optional

## Deliverables

- ActionQueue
- dry-run default
- rate limit
- high-risk uncertainty rejection

## Acceptance Commands

- `python -m pytest tests/test_actions.py`

## Package Safety Boundary

- dry_run_by_default
- rate_limited
- no_network_match_automation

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
