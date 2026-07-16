from __future__ import annotations

import json
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.export_ocr_label_review import export_ocr_label_review


def write_json(path: Path, data: dict) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def test_export_ocr_label_review_combines_crops_candidates_and_summary(tmp_path: Path) -> None:
    sheet_dir = tmp_path / "sheet"
    crops = sheet_dir / "crops"
    crops.mkdir(parents=True)
    Image.new("RGB", (20, 10), "black").save(crops / "000_health.png")
    sheet = write_json(
        sheet_dir / "manifest.json",
        {
            "format": "ocr_label_sheet_v1",
            "entries": [
                {
                    "id": "000000_health",
                    "field": "health_value",
                    "crop": "crops/000_health.png",
                    "expected_text": "",
                }
            ],
        },
    )
    candidates = write_json(
        tmp_path / "candidates.json",
        {
            "format": "ocr_label_candidates_v1",
            "preprocess": {"mode": "threshold"},
            "candidates": [
                {
                    "id": "000000_health",
                    "field": "health_value",
                    "suggested_text": "846",
                    "confidence": 0.9,
                }
            ],
        },
    )
    summary = write_json(
        tmp_path / "summary.json",
        {
            "format": "ocr_label_candidate_summary_v1",
            "recommendation": {"action": "review_candidate_csv", "mode": "threshold", "reason": "ok"},
        },
    )

    review = export_ocr_label_review(
        sheet,
        [candidates],
        summary,
        tmp_path / "review.json",
        tmp_path / "review.html",
    )

    assert review["format"] == "ocr_label_review_v1"
    assert review["valid"] is True
    assert review["entry_count"] == 1
    assert review["candidate_sets"][0]["mode"] == "threshold"
    assert review["entries"][0]["candidates"]["threshold"]["suggested_text"] == "846"
    html = (tmp_path / "review.html").read_text(encoding="utf-8")
    assert "health_value" in html
    assert "846" in html
