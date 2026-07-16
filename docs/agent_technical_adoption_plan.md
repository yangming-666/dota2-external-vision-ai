# Agent Technical Adoption Plan

- Format: `agent_technical_adoption_plan_v1`
- Valid: `true`
- Actions: 7

| Priority | Agent | Subsystem | Tool | Status | Install | Verification |
| ---: | --- | --- | --- | --- | --- | --- |
| 86 | A5 | input_safety | dry-run backend | waiting_for_project_inputs | satisfy_project_inputs | dry-run remains default, rate limit behavior, high-risk action rejection |
| 85 | A10 | hud_ocr | RapidOCR | waiting_for_project_inputs | satisfy_project_inputs | OCR sample exact-match rate, per-frame latency on cropped HUD ROIs, confidence calibration on health/mana digits |
| 82 | A3 | world_detection | RF-DETR | waiting_for_project_inputs | satisfy_project_inputs | offline mAP on Dota labels, small-sample fine-tuning path, adapter-only inference export |
| 78 | A3 | tracking | Norfair | waiting_for_project_inputs | satisfy_project_inputs | track ID stability on recorded clips, simple detector-output adapter, CPU latency per frame |
| 74 | A6 | evaluation | Polars | waiting_for_project_inputs | satisfy_project_inputs | observation corpus scan speed, metric aggregation ergonomics, CSV/Parquet export path |
| 62 | A4 | policy | py_trees | waiting_for_project_inputs | satisfy_project_inputs | rule parity with current strategy tests, debug trace readability, no hidden game-state assumptions |
| 38 | A8 | event_bus | asyncio | deferred | defer | single-process fit, message boundary clarity, no external broker dependency |
