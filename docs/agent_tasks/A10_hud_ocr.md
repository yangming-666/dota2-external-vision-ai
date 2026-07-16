# A10: HUD OCR

Status: `in_progress`

## Scope

HUD number ROI extraction, OCR adapter boundary, OCR sample/prediction/evaluation loop.

## Owned Paths

- `vision_ai/ocr.py`
- `vision_ai/ocr_adapters/`
- `vision_ai/hud_roi_extractor.py`
- `vision_ai/ocr_preprocess.py`
- `vision_ai/hud_resource_ocr.py`
- `tools/seed_ocr_annotations.py`
- `tools/export_ocr_label_sheet.py`
- `tools/init_ocr_labels.py`
- `tools/suggest_ocr_labels.py`
- `tools/summarize_ocr_label_candidates.py`
- `tools/export_ocr_label_review.py`
- `tools/apply_ocr_labels.py`
- `tools/build_ocr_samples.py`
- `tools/export_ocr_predictions.py`
- `tools/evaluate_ocr_samples.py`
- `tools/summarize_ocr_technical_eval.py`

## Not Responsible For

- policy decisions
- detector training

## Open Source Stack

- RapidOCR
- PaddleOCR
- Tesseract fallback

## Deliverables

- OCR reader protocol
- RapidOCR lazy adapter
- OCR annotation seeding from calibrated HUD ROI
- OCR label sheet export
- OCR labels CSV initialization
- OCR label candidate suggestions
- OCR crop preprocessing comparison
- HUD resource OCR parser
- OCR label candidate summary
- OCR label review page
- OCR manual labels application
- ocr_samples_v1
- ocr_predictions_v1
- OCR eval
- ocr_technical_eval_v1

## Acceptance Commands

- `python -m pytest tests/test_ocr_adapters.py tests/test_hud_roi_extractor.py tests/test_ocr_preprocess.py tests/test_hud_resource_ocr.py tests/test_seed_ocr_annotations.py tests/test_export_ocr_label_sheet.py tests/test_init_ocr_labels.py tests/test_suggest_ocr_labels.py tests/test_summarize_ocr_label_candidates.py tests/test_export_ocr_label_review.py tests/test_apply_ocr_labels.py tests/test_build_ocr_samples.py tests/test_export_ocr_predictions.py tests/test_evaluate_ocr_samples.py tests/test_summarize_ocr_technical_eval.py`

## Package Safety Boundary

- screen_samples_only
- offline_ocr_eval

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
