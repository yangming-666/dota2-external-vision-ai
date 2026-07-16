from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.init_ocr_labels import init_ocr_labels


def write_sheet(tmp_path: Path, rows: str = "000000_health,health,,true\n") -> Path:
    sheet = tmp_path / "dataset" / "ocr_label_sheet"
    sheet.mkdir(parents=True)
    (sheet / "labels_template.csv").write_text("id,field,expected_text,visible\n" + rows, encoding="utf-8")
    manifest = {
        "format": "ocr_label_sheet_v1",
        "entry_count": 1,
        "labels_template": "labels_template.csv",
        "entries": [],
    }
    path = sheet / "manifest.json"
    path.write_text(json.dumps(manifest), encoding="utf-8")
    return path


def test_init_ocr_labels_creates_root_labels_from_template(tmp_path: Path) -> None:
    sheet = write_sheet(tmp_path)
    out = tmp_path / "ocr_labels.csv"

    summary = init_ocr_labels(sheet, out)

    assert summary["format"] == "ocr_labels_init_v1"
    assert summary["status"] == "created"
    assert summary["row_count"] == 1
    assert summary["empty_expected_text_count"] == 1
    assert out.read_text(encoding="utf-8").startswith("id,field,expected_text,visible")


def test_init_ocr_labels_keeps_existing_file_without_force(tmp_path: Path) -> None:
    sheet = write_sheet(tmp_path)
    out = tmp_path / "ocr_labels.csv"
    out.write_text("id,field,expected_text,visible\n000000_health,health,846,true\n", encoding="utf-8")

    summary = init_ocr_labels(sheet, out)

    assert summary["status"] == "exists"
    assert summary["empty_expected_text_count"] == 0
    assert "846" in out.read_text(encoding="utf-8")


def test_init_ocr_labels_force_overwrites_existing_file(tmp_path: Path) -> None:
    sheet = write_sheet(tmp_path)
    out = tmp_path / "ocr_labels.csv"
    out.write_text("id,field,expected_text,visible\n000000_health,health,846,true\n", encoding="utf-8")

    summary = init_ocr_labels(sheet, out, force=True)

    assert summary["status"] == "created"
    assert summary["overwritten"] is True
    assert ",846," not in out.read_text(encoding="utf-8")


def test_init_ocr_labels_rejects_invalid_template_columns(tmp_path: Path) -> None:
    sheet = write_sheet(tmp_path)
    (sheet.parent / "labels_template.csv").write_text("field,expected_text\nhealth,\n", encoding="utf-8")

    with pytest.raises(ValueError, match="missing required"):
        init_ocr_labels(sheet, tmp_path / "ocr_labels.csv")
