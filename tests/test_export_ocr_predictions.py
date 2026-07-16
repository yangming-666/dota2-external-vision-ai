from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import tools.export_ocr_predictions as export_module  # noqa: E402
from tools.export_ocr_predictions import export_predictions


def write_samples(path: Path) -> None:
    image_path = path.parent / "frame.png"
    Image.new("RGB", (20, 20), "black").save(image_path)
    path.write_text(
        json.dumps(
            {
                "format": "ocr_samples_v1",
                "samples": [
                    {
                        "id": "000000_level",
                        "image": "frame.png",
                        "field": "hero_level",
                        "roi": [1, 2, 3, 4],
                        "expected_text": "7",
                        "visible": True,
                    },
                    {
                        "id": "000001_hidden",
                        "image": "frame.png",
                        "field": "mana_value",
                        "roi": [1, 2, 3, 4],
                        "expected_text": "621",
                        "visible": False,
                    },
                ],
            }
        ),
        encoding="utf-8",
    )


def test_export_predictions_uses_static_reader_and_skips_hidden(tmp_path: Path) -> None:
    samples = tmp_path / "ocr_samples.json"
    out = tmp_path / "ocr_predictions.json"
    write_samples(samples)

    manifest = export_predictions(
        samples,
        out,
        "static",
        {"results": [{"text": "7", "confidence": 0.9, "source": "test"}]},
    )

    assert manifest["format"] == "ocr_predictions_v1"
    assert manifest["engine"] == "static"
    assert manifest["prediction_count"] == 1
    assert manifest["predictions"] == [
        {
            "id": "000000_level",
            "field": "hero_level",
            "text": "7",
            "confidence": 0.9,
            "source": "test",
            "result_count": 1,
        }
    ]
    assert out.is_file()


def test_export_predictions_can_include_hidden_samples(tmp_path: Path) -> None:
    samples = tmp_path / "ocr_samples.json"
    out = tmp_path / "ocr_predictions.json"
    write_samples(samples)

    manifest = export_predictions(
        samples,
        out,
        "static",
        {"results": [{"text": "7", "confidence": 0.9, "source": "test"}]},
        include_hidden=True,
    )

    assert manifest["prediction_count"] == 2


def test_export_predictions_can_skip_missing_optional_engine(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    samples = tmp_path / "ocr_samples.json"
    out = tmp_path / "ocr_predictions.json"
    write_samples(samples)

    class MissingReader:
        def read(self, *_args):
            raise RuntimeError("RapidOCR is not installed.")

    monkeypatch.setattr(export_module, "create_ocr_reader", lambda *_args: MissingReader())
    manifest = export_predictions(samples, out, "rapidocr", allow_missing_engine=True)

    assert manifest["format"] == "ocr_predictions_v1"
    assert manifest["status"] == "skipped_missing_engine"
    assert manifest["valid"] is True
    assert manifest["prediction_count"] == 0
    assert manifest["install_command"] == "pip install -e .[rapidocr]"
    assert out.is_file()
