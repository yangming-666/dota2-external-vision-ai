# A1: Capture/HUD

Status: `in_progress`

## Scope

Dota 2 window capture, HUD layout, health/mana bars, HUD ROI calibration.

## Owned Paths

- `vision_ai/screen_capture.py`
- `vision_ai/window_utils.py`
- `vision_ai/hud_layout.py`
- `calibrate.py`

## Not Responsible For

- policy
- input backends
- model training

## Open Source Stack

- mss
- Pillow ImageGrab
- future DXcam

## Deliverables

- HUD layout schema
- automatic Dota 2 window wait
- multi-monitor window capture
- multi-monitor window diagnostics
- calibration preview

## Acceptance Commands

- `python -m pytest tests/test_hud_layout.py tests/test_config.py tests/test_screen_capture.py tests/test_window_utils.py`

## Package Safety Boundary

- no_hooks
- no_process_memory_read
- screen_capture_only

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
