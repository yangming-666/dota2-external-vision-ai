# Tool Selection Decisions

- Format: `tool_selection_decisions_v1`
- Decisions: 12
- License influence: `none_advisory_only`

| Owner | Subsystem | Selected Tool | Score | Margin | Gate | Top Alternatives |
| --- | --- | --- | ---: | ---: | --- | --- |
| A1 | capture | mss | 88 | 4 | adopt_or_keep | Pillow ImageGrab, DXcam, windows-capture |
| A10 | hud_ocr | RapidOCR | 90 | 28 | wait_for_project_inputs | PaddleOCR, Tesseract for fixed high-contrast numeric ROIs |
| A2 | annotation_dataset | CVAT | 92 | 2 | adopt_or_keep | COCO, Roboflow supervision, Label Studio |
| A3 | tracking | Norfair | 84 | 11 | wait_for_project_inputs | ByteTrack, Roboflow supervision trackers |
| A3 | world_detection | RF-DETR | 76 | 13 | wait_for_project_inputs | YOLOX, MMDetection, Ultralytics YOLO |
| A4 | policy | py_trees | 82 | 3 | wait_for_project_inputs | pure Python rule functions, rule-engine for configurable predicates |
| A5 | input_safety | dry-run backend | 83 | 7 | wait_for_project_inputs | Windows SendInput, pyserial HID bridge only for isolated hardware tests |
| A6 | evaluation | Polars | 83 | 2 | wait_for_project_inputs | DuckDB, pytest, plain JSON summaries for early prototype |
| A7 | research_governance | official documentation | 94 | 1 | adopt_or_keep | official repositories, ADR, release notes |
| A8 | event_bus | asyncio | 68 | 25 | defer | NATS JetStream, Redis Streams, Prefect |
| A8 | pipeline_infra | ruff | 95 | 7 | adopt_or_keep | pytest, Pydantic, structlog later for richer logging |
| A9 | state_fusion | Python dataclasses | 92 | 3 | adopt_or_keep | typed JSON schemas, Pydantic models if schema enforcement grows |
