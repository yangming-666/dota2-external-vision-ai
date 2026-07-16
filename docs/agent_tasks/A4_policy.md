# A4: Policy

Status: `in_progress`

## Scope

Lua bot strategy degradation into confidence-aware rules with optional py_trees orchestration.

## Owned Paths

- `vision_ai/strategy.py`
- `vision_ai/policy_rules.py`
- `vision_ai/policy_tree.py`

## Not Responsible For

- vision models
- input backend implementation

## Open Source Stack

- py_trees

## Deliverables

- retreat rule
- attack candidate rule
- idle camera rule
- strategy orchestration
- py_trees selector adapter

## Acceptance Commands

- `python -m pytest tests/test_policy_rules.py tests/test_strategy.py tests/test_policy_tree.py`

## Package Safety Boundary

- no_game_api_assumptions
- confidence_gated_actions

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
