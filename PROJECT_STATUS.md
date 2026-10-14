# Project status

This is an early research prototype, not a complete autonomous player.

## Implemented foundations

- Capture/window discovery, configuration and HUD calibration.
- Perception adapters, tracking/state fusion, policy and replaceable input backends.
- Observation recording, annotation tooling and offline tests.

## Acceptance still required

- Collect representative, licensed HUD samples and measure OCR accuracy across supported resolutions.
- Supply and validate real detector models; adapter interfaces alone do not establish detection quality.
- Validate the integrated perception-to-action loop in local/offline scenarios.
- Record real runtime evidence for window loss, uncertainty and input-backend safety boundaries.

The detailed work packages in `work_packages.json` and `docs/agent_tasks/` are plans. A generated task card or a passing unit test is not evidence that an entire gameplay capability is complete.

Use `dry_run` by default. There is no newly approved live-game automation or release in this repository-maintenance pass.

## Repository-maintenance verification (2026-10-14)

The full offline test invocation (`python -m pytest -q`) currently reports **20 failures**. Observed blockers include the absent `project_contracts_validation.json`, missing local acceptance/runtime inputs, and stale generated progress/readiness records. Python source syntax validation passes.

These are open issues, not a successful full-suite result. Do not commit fabricated runtime evidence or relax assertions to make the status green. Reproduce with controlled fixtures and distinguish offline tests from machine-specific acceptance before claiming a clean checkout is fully verified.
