# License Review Backlog

- Format: `license_review_backlog_v1`
- Valid: `true`
- Reviews: 7

| Priority | Owner | Subsystem | Action | Risk | Blocked Until |
| ---: | --- | --- | --- | --- | --- |
| 100 | A7 | world_detection_ultralytics_fallback | advisory_restrictive_review | high | main detector stack comparison, labeled detection_manifest_v1 samples |
| 80 | A1 | capture | review_license | medium |  |
| 80 | A3 | tracking | review_license | medium | stable detection_predictions_v1 stream |
| 80 | A3 | world_detection | review_license | medium | labeled detection_manifest_v1 samples, offline detection evaluation baseline |
| 80 | A6 | evaluation | review_license | medium | non-trivial observations.jsonl corpus |
| 80 | A8 | event_bus | review_license | medium | measured need for async decoupling |
| 60 | A4 | policy | review_license | low | stable GameState confidence fields |
