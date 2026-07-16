from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import tools.suggest_ocr_labels as suggest_module
from tools.suggest_ocr_labels import suggest_ocr_labels
from vision_ai.ocr import OCRResult


def write_sheet(tmp_path: Path) -> Path:
    sheet_dir = tmp_path / "sheet"
    crops = sheet_dir / "crops"
    crops.mkdir(parents=True)
    Image.new("RGB", (20, 10), "black").save(crops / "000_health.png")
    manifest = {
        "format": "ocr_label_sheet_v1",
        "entry_count": 1,
        "entries": [
            {
                "id": "000000_health",
                "field": "health_value",
                "crop": "crops/000_health.png",
                "visible": True,
            }
        ],
    }
    path = sheet_dir / "manifest.json"
    path.write_text(json.dumps(manifest), encoding="utf-8")
    return path


def test_suggest_ocr_labels_writes_candidate_json_and_review_csv(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    sheet = write_sheet(tmp_path)

    class Reader:
        def read(self, *_args):
            return (OCRResult("846", 0.91, source="test"),)

    monkeypatch.setattr(suggest_module, "create_ocr_reader", lambda *_args: Reader())
    manifest = suggest_ocr_labels(sheet, tmp_path / "candidates.json", tmp_path / "candidates.csv", engine_name="static")

    assert manifest["format"] == "ocr_label_candidates_v1"
    assert manifest["status"] == "completed"
    assert manifest["candidate_count"] == 1
    assert manifest["candidates"][0]["suggested_text"] == "846"
    csv_text = (tmp_path / "candidates.csv").read_text(encoding="utf-8")
    assert "suggested_text" in csv_text
    assert "health_value,,846" in csv_text


def test_suggest_ocr_labels_can_prefill_review_csv_above_threshold(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    sheet = write_sheet(tmp_path)

    class Reader:
        def read(self, *_args):
            return (OCRResult("621", 0.95, source="test"),)

    monkeypatch.setattr(suggest_module, "create_ocr_reader", lambda *_args: Reader())
    suggest_ocr_labels(
        sheet,
        tmp_path / "candidates.json",
        tmp_path / "candidates.csv",
        engine_name="static",
        prefill_confidence=0.9,
    )

    assert "health_value,621,621" in (tmp_path / "candidates.csv").read_text(encoding="utf-8")


def test_suggest_ocr_labels_can_save_preprocessed_crops(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    sheet = write_sheet(tmp_path)

    class Reader:
        def read(self, image, *_args):
            assert image.size == (60, 30)
            return (OCRResult("7", 0.8, source="test"),)

    monkeypatch.setattr(suggest_module, "create_ocr_reader", lambda *_args: Reader())
    manifest = suggest_ocr_labels(
        sheet,
        tmp_path / "candidates.json",
        tmp_path / "candidates.csv",
        engine_name="static",
        preprocess_config=suggest_module.OCRPreprocessConfig(mode="contrast", scale=3),
        preprocessed_dir=tmp_path / "preprocessed",
    )

    assert manifest["preprocess"]["mode"] == "contrast"
    assert Path(manifest["candidates"][0]["preprocessed_crop"]).is_file()


def test_suggest_ocr_labels_can_skip_missing_optional_engine(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    sheet = write_sheet(tmp_path)

    class MissingReader:
        def read(self, *_args):
            raise RuntimeError("RapidOCR is not installed.")

    monkeypatch.setattr(suggest_module, "create_ocr_reader", lambda *_args: MissingReader())
    manifest = suggest_ocr_labels(
        sheet,
        tmp_path / "candidates.json",
        tmp_path / "candidates.csv",
        engine_name="rapidocr",
        allow_missing_engine=True,
    )

    assert manifest["status"] == "skipped_missing_engine"
    assert manifest["install_command"] == "pip install -e .[rapidocr]"
    assert (tmp_path / "candidates.csv").is_file()
