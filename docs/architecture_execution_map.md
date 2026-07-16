# Architecture Execution Map

- Format: `architecture_execution_map_v1`
- Subsystems: 12
- Agents: 10
- Valid: true

| Subsystem | Owner | Tools | Phase | Risk | Current Inputs | Do Not Build |
| --- | --- | --- | --- | --- | --- | --- |
| capture | A1 | mss, Pillow ImageGrab | integrated | medium |  | custom desktop duplication implementation, render hooks |
| annotation_dataset | A2 | CVAT, COCO | integrated | low | observations, detection_manifest, cvat_frames | custom annotation platform, custom training dataset UI |
| world_detection | A3 | RF-DETR | adapter_boundary | medium | detection_predictions | custom detector framework, custom training loop |
| tracking | A3 | ByteTrack, Norfair | candidate | medium | detection_predictions | full custom MOT framework |
| hud_ocr | A10 | RapidOCR, PaddleOCR | adapter_boundary | low |  | custom OCR engine, whole-screen OCR strategy |
| policy | A4 | pure Python rule functions, py_trees | candidate | low |  | online RL controller before reliable observations, hidden game-state assumptions |
| input_safety | A5 | Windows SendInput, dry-run backend | integrated | high |  | kernel drivers, anti-cheat bypass, network match automation |
| state_fusion | A9 | Python dataclasses, typed JSON schemas | integrated | low |  | hidden game-state readers, memory-based entity synchronization |
| evaluation | A6 | pytest, Polars, DuckDB, future Rerun, future MLflow | candidate | medium | quality_gates | custom dataframe engine, custom experiment tracker |
| research_governance | A7 | official documentation, official repositories | integrated | low |  | unverified dependency claims, runtime adoption without documented boundary |
| pipeline_infra | A8 | Pydantic, pytest, ruff | integrated | low | recording_readiness | custom config parser, custom test framework |
| event_bus | A8 | asyncio | defer | medium |  | custom message broker, queueing full image payloads |
