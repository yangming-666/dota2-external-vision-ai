# Technical Selection Backlog

- Format: `technical_selection_backlog_v1`
- Valid: `true`
- Entries: 7

| Priority | Owner | Subsystem | First Tool | State | Verification |
| ---: | --- | --- | --- | --- | --- |
| 86 | A5 | input_safety | dry-run backend | blocked_by_project_inputs | dry-run remains default, rate limit behavior, high-risk action rejection |
| 85 | A10 | hud_ocr | RapidOCR | blocked_by_project_inputs | OCR sample exact-match rate, per-frame latency on cropped HUD ROIs, confidence calibration on health/mana digits |
| 82 | A3 | world_detection | RF-DETR | blocked_by_project_inputs | offline mAP on Dota labels, small-sample fine-tuning path, adapter-only inference export |
| 78 | A3 | tracking | Norfair | blocked_by_project_inputs | track ID stability on recorded clips, simple detector-output adapter, CPU latency per frame |
| 74 | A6 | evaluation | Polars | blocked_by_project_inputs | observation corpus scan speed, metric aggregation ergonomics, CSV/Parquet export path |
| 62 | A4 | policy | py_trees | blocked_by_project_inputs | rule parity with current strategy tests, debug trace readability, no hidden game-state assumptions |
| 38 | A8 | event_bus | asyncio | deferred | single-process fit, message boundary clarity, no external broker dependency |
