# Project Progress Audit

- Format: `project_progress_audit_v1`
- Valid: `true`
- Agents: 10
- Subsystems: 12
- Next ready: check_recording_readiness

## Pipeline

- blocked: 14
- done: 11
- ready: 1

## Dependency States

- blocked_by_project_inputs: 6
- deferred: 1
- ready: 5

## Agents

| Agent | Subsystems | Deliverables | Ready Steps | Blocked Steps | Dependency Blockers |
| --- | ---: | ---: | ---: | ---: | ---: |
| A1 Capture/HUD | 1 | 5 | 0 | 0 | 0 |
| A10 HUD OCR | 1 | 15 | 0 | 0 | 1 |
| A2 Dataset/Annotation | 1 | 7 | 0 | 6 | 0 |
| A3 Detection/Tracking | 2 | 6 | 0 | 2 | 2 |
| A4 Policy | 1 | 5 | 0 | 0 | 1 |
| A5 Input/Safety | 1 | 4 | 0 | 0 | 1 |
| A6 Evaluation/QA | 1 | 7 | 0 | 5 | 1 |
| A7 Research Librarian | 1 | 18 | 0 | 0 | 0 |
| A8 Pipeline/Infra | 2 | 63 | 1 | 1 | 1 |
| A9 State Fusion | 1 | 3 | 0 | 0 | 0 |
