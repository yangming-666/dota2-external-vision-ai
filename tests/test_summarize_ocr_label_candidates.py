from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.summarize_ocr_label_candidates import summarize_ocr_label_candidates


def write_candidates(path: Path, mode: str, texts: list[str]) -> Path:
    path.write_text(
        json.dumps(
            {
                "format": "ocr_label_candidates_v1",
                "engine": "rapidocr",
                "preprocess": {"mode": mode},
                "candidates": [
                    {"field": f"f{i}", "suggested_text": text, "confidence": 0.9}
                    for i, text in enumerate(texts)
                ],
            }
        ),
        encoding="utf-8",
    )
    return path


def test_summarize_ocr_label_candidates_counts_suspicious_text(tmp_path: Path) -> None:
    summary = summarize_ocr_label_candidates([write_candidates(tmp_path / "c.json", "threshold", ["1", "Q", ""])])

    assert summary["format"] == "ocr_label_candidate_summary_v1"
    assert summary["valid"] is True
    assert summary["entries"][0]["nonempty_count"] == 2
    assert summary["entries"][0]["numeric_like_count"] == 1
    assert summary["entries"][0]["suspicious_count"] == 1
    assert summary["recommendation"]["action"] == "manual_review_required"


def test_summarize_ocr_label_candidates_recommends_review_for_clean_numeric_candidates(tmp_path: Path) -> None:
    summary = summarize_ocr_label_candidates([write_candidates(tmp_path / "c.json", "contrast", ["1", "22", ""])])

    assert summary["recommendation"]["action"] == "review_candidate_csv"
    assert summary["recommendation"]["mode"] == "contrast"


def test_summarize_ocr_label_candidates_requests_manual_labels_when_no_numbers(tmp_path: Path) -> None:
    summary = summarize_ocr_label_candidates([write_candidates(tmp_path / "c.json", "none", ["", "Q"])])

    assert summary["recommendation"]["action"] == "manual_label_required"
