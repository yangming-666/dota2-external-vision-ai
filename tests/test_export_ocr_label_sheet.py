from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.export_ocr_label_sheet import export_ocr_label_sheet


def write_annotations(path: Path, image_name: str = "screen.png") -> None:
    path.write_text(
        json.dumps(
            {
                "format": "ocr_annotations_v1",
                "samples": [
                    {
                        "image": image_name,
                        "field": "health_value",
                        "roi": [10, 20, 50, 12],
                        "expected_text": "",
                        "visible": True,
                        "needs_manual_label": True,
                        "source": "health_bar",
                    },
                    {
                        "image": image_name,
                        "field": "mana_value",
                        "roi": [15, 40, 45, 10],
                        "expected_text": "621/621",
                        "visible": True,
                        "needs_manual_label": False,
                        "source": "mana_bar",
                    },
                ],
            }
        ),
        encoding="utf-8",
    )


def test_export_ocr_label_sheet_writes_crops_manifest_and_html(tmp_path: Path) -> None:
    image = tmp_path / "screen.png"
    Image.new("RGB", (100, 80), "black").save(image)
    annotations = tmp_path / "ocr_annotations.json"
    write_annotations(annotations)
    out = tmp_path / "label_sheet"

    manifest = export_ocr_label_sheet(annotations, out)

    assert manifest["format"] == "ocr_label_sheet_v1"
    assert manifest["entry_count"] == 2
    assert manifest["source_annotations"] == "../ocr_annotations.json"
    assert (out / "manifest.json").is_file()
    assert (out / "index.html").is_file()
    assert (out / "labels_template.csv").is_file()
    assert (out / "crops" / "000_health_value.png").is_file()
    assert (out / "crops" / "001_mana_value.png").is_file()
    assert manifest["entries"][0]["crop"] == "crops/000_health_value.png"
    assert manifest["labels_template"] == "labels_template.csv"
    assert manifest["entries"][0]["needs_manual_label"] is True
    html = (out / "index.html").read_text(encoding="utf-8")
    assert "health_value" in html
    assert "mana_value" in html
    csv_text = (out / "labels_template.csv").read_text(encoding="utf-8")
    assert "id,field,expected_text,visible" in csv_text
    assert "000000_health_value,health_value,,true" in csv_text


def test_export_ocr_label_sheet_rejects_missing_image(tmp_path: Path) -> None:
    annotations = tmp_path / "ocr_annotations.json"
    write_annotations(annotations, "missing.png")

    with pytest.raises(FileNotFoundError, match="missing.png"):
        export_ocr_label_sheet(annotations, tmp_path / "label_sheet")


def test_export_ocr_label_sheet_rejects_invalid_roi(tmp_path: Path) -> None:
    image = tmp_path / "screen.png"
    Image.new("RGB", (100, 80), "black").save(image)
    annotations = tmp_path / "ocr_annotations.json"
    annotations.write_text(
        json.dumps({"samples": [{"image": "screen.png", "field": "gold", "roi": [0, 0, 0, 10]}]}),
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="width and height"):
        export_ocr_label_sheet(annotations, tmp_path / "label_sheet")
