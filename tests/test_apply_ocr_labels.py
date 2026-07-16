from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.apply_ocr_labels import apply_ocr_labels


def write_annotations(path: Path) -> None:
    path.write_text(
        json.dumps(
            {
                "format": "ocr_annotations_v1",
                "samples": [
                    {
                        "image": "screen.png",
                        "field": "hero_level",
                        "roi": [10, 20, 30, 40],
                        "expected_text": "",
                        "visible": True,
                        "needs_manual_label": True,
                    },
                    {
                        "image": "screen.png",
                        "field": "mana_value",
                        "roi": [10, 70, 30, 20],
                        "expected_text": "",
                        "visible": True,
                        "needs_manual_label": True,
                    },
                ],
            }
        ),
        encoding="utf-8",
    )


def test_apply_ocr_labels_updates_annotations_by_field(tmp_path: Path) -> None:
    annotations = tmp_path / "ocr_annotations.json"
    labels = tmp_path / "labels.csv"
    out = tmp_path / "labeled.json"
    write_annotations(annotations)
    labels.write_text("field,expected_text\nhero_level,7\nmana_value,621/621\n", encoding="utf-8")

    summary = apply_ocr_labels(annotations, labels, out)
    labeled = json.loads(out.read_text(encoding="utf-8"))

    assert summary["format"] == "ocr_labels_apply_v1"
    assert summary["applied_count"] == 2
    assert summary["label_status"] == "complete"
    assert labeled["samples"][0]["expected_text"] == "7"
    assert labeled["samples"][0]["needs_manual_label"] is False
    assert labeled["samples"][1]["expected_text"] == "621/621"


def test_apply_ocr_labels_updates_annotations_by_id(tmp_path: Path) -> None:
    annotations = tmp_path / "ocr_annotations.json"
    labels = tmp_path / "labels.tsv"
    out = tmp_path / "labeled.json"
    write_annotations(annotations)
    labels.write_text("id\texpected_text\n000000_hero_level\t8\n000001_mana_value\t500/621\n", encoding="utf-8")

    summary = apply_ocr_labels(annotations, labels, out)
    labeled = json.loads(out.read_text(encoding="utf-8"))

    assert summary["label_status"] == "complete"
    assert labeled["samples"][0]["expected_text"] == "8"
    assert labeled["samples"][1]["expected_text"] == "500/621"


def test_apply_ocr_labels_rejects_missing_visible_labels(tmp_path: Path) -> None:
    annotations = tmp_path / "ocr_annotations.json"
    labels = tmp_path / "labels.csv"
    write_annotations(annotations)
    labels.write_text("field,expected_text\nhero_level,7\n", encoding="utf-8")

    with pytest.raises(ValueError, match="mana_value"):
        apply_ocr_labels(annotations, labels, tmp_path / "labeled.json")


def test_apply_ocr_labels_allows_partial_when_requested(tmp_path: Path) -> None:
    annotations = tmp_path / "ocr_annotations.json"
    labels = tmp_path / "labels.csv"
    out = tmp_path / "labeled.json"
    write_annotations(annotations)
    labels.write_text("field,expected_text\nhero_level,7\n", encoding="utf-8")

    summary = apply_ocr_labels(annotations, labels, out, allow_partial=True)

    assert summary["label_status"] == "partial"
    assert summary["missing_visible"] == ["000001_mana_value"]
    assert out.is_file()


def test_apply_ocr_labels_accepts_hidden_empty_text(tmp_path: Path) -> None:
    annotations = tmp_path / "ocr_annotations.json"
    labels = tmp_path / "labels.csv"
    out = tmp_path / "labeled.json"
    write_annotations(annotations)
    labels.write_text("field,expected_text,visible\nhero_level,7,true\nmana_value,,false\n", encoding="utf-8")

    summary = apply_ocr_labels(annotations, labels, out)
    labeled = json.loads(out.read_text(encoding="utf-8"))

    assert summary["label_status"] == "complete"
    assert labeled["samples"][1]["visible"] is False
    assert labeled["samples"][1]["expected_text"] == ""
    assert labeled["samples"][1]["needs_manual_label"] is False


def test_apply_ocr_labels_rejects_duplicate_field(tmp_path: Path) -> None:
    annotations = tmp_path / "ocr_annotations.json"
    labels = tmp_path / "labels.csv"
    write_annotations(annotations)
    labels.write_text("field,expected_text\nhero_level,7\nhero_level,8\nmana_value,621\n", encoding="utf-8")

    with pytest.raises(ValueError, match="duplicate field"):
        apply_ocr_labels(annotations, labels, tmp_path / "labeled.json")
