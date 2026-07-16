# Next Project Action

- Ready steps: 1
- Blocked steps: 14
- Recommended: `live_readiness`

```powershell
python tools/run_agent_execution_queue.py --group live_readiness --execute --refresh
```

Bounded live probe:

```powershell
python tools/run_agent_execution_queue.py --group live_readiness --execute --refresh --live-timeout 30 --live-probe
```

Runs the unified live readiness queue, which waits for a Dota 2 in-game HUD, auto-repairs safe HUD ROI config, and records observations through the guarded path.

Live readiness:
- phase: `window_missing`
- operator next action: `open_dota2_or_adjust_config_window_title="Dota 2"`
- monitors: `3`
- HUD detected: `False`
- Dota process running: `False`
- Steam process running: `False`
- window diagnostic action: `open_dota2_or_adjust_config_window_title="Dota 2"`

While waiting:
- `acceptance_validation`: Safe per-agent acceptance checks that can run while waiting for live or manual inputs.

```powershell
python tools/run_agent_execution_queue.py --group acceptance_validation --execute --refresh
```

Latest acceptance validation:
- valid: `True`
- passed agents: `10/10`
- commands: `12`
