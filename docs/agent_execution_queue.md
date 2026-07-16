# Agent Execution Queue

- Format: `agent_execution_queue_v1`
- Ready: 1
- Waiting: 9
- Default command: `python tools/run_agent_execution_queue.py --group live_readiness --execute --refresh`

| Agent | Action | Target | Live | Manual | Command |
| --- | --- | --- | --- | --- | --- |
| A8 Pipeline/Infra | run_pipeline_step | check_recording_readiness | true | false | python tools/run_live_readiness.py --config config.local.json --window-out dota2_window_ensure.json --window-diagnostics live_window_diagnostics.json --window-timeout 120 --window-poll-interval 2 --stable-window-checks 2 --launch-window --readiness recording_readiness.json --history recording_readiness_history.jsonl --debug-dir readiness_debug --suggested config.suggested.json --suggestion-summary config_suggestion.json --backup config.local.json.bak --apply-summary config_apply_summary.json --auto-configure-out readiness_auto_configure.json --timeout 0 --poll-interval 2 --record-seconds 300 --record-fps 1 --max-reconfigurations 1 --execute-recording --out live_readiness_run.json |
