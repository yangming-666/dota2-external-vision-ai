# Agent Status Report

- Format: `agent_status_report_v1`
- Agents: 10
- Next ready agents: A8

## Agents

| Agent | Status | Ready Step | Dependency Action | Next Action |
| --- | --- | --- | --- | --- |
| A1 Capture/HUD | waiting |  | none:1 | acceptance |
| A10 HUD OCR | pipeline_done |  | satisfy_project_inputs:1 | acceptance |
| A2 Dataset/Annotation | waiting |  | none:1 | acceptance |
| A3 Detection/Tracking | waiting |  | satisfy_project_inputs:2 | acceptance |
| A4 Policy | waiting |  | satisfy_project_inputs:1 | acceptance |
| A5 Input/Safety | waiting |  | satisfy_project_inputs:1 | acceptance |
| A6 Evaluation/QA | waiting |  | satisfy_project_inputs:1 | acceptance |
| A7 Research Librarian | waiting |  | none:1 | acceptance |
| A8 Pipeline/Infra | ready | check_recording_readiness | defer:1, none:1 | check_recording_readiness |
| A9 State Fusion | waiting |  | none:1 | acceptance |
