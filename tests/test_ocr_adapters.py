from __future__ import annotations

import sys
import types
from pathlib import Path

import pytest
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from vision_ai.ocr import NullOCRReader, OCRResult, StaticOCRReader, best_numeric_result
from vision_ai.ocr_adapters import PaddleOCRAdapter, RapidOCRAdapter, TesseractAdapter, create_ocr_reader
from vision_ai.ocr_adapters.rapidocr_adapter import parse_rapidocr_result
from vision_ai.types import Rect


def test_static_and_null_ocr_readers_follow_contract() -> None:
    frame = Image.new("RGB", (100, 100))
    result = OCRResult("123", 0.9, Rect(10, 10, 20, 20), "test")

    assert NullOCRReader().read(frame) == ()
    assert StaticOCRReader((result,)).read(frame) == (result,)
    assert StaticOCRReader((result,)).read(frame, Rect(0, 0, 5, 5)) == ()
    assert StaticOCRReader((result,)).read(frame, Rect(15, 15, 5, 5)) == (result,)


def test_best_numeric_result_filters_non_numeric_text_and_confidence() -> None:
    results = (
        OCRResult("abc", 0.99),
        OCRResult("12", 0.4),
        OCRResult("34", 0.8),
    )

    best = best_numeric_result(results, min_confidence=0.5)

    assert best is not None
    assert best.text == "34"


def test_create_ocr_reader_builds_null_and_static_readers() -> None:
    null = create_ocr_reader("null")
    static = create_ocr_reader("static", {"results": [{"text": "7", "confidence": 0.9, "bbox": [1, 2, 3, 4]}]})

    assert isinstance(null, NullOCRReader)
    assert isinstance(static, StaticOCRReader)
    assert static.read(Image.new("RGB", (10, 10)))[0].text == "7"


def test_create_ocr_reader_rejects_unknown_adapter() -> None:
    with pytest.raises(ValueError, match="Unknown OCR adapter"):
        create_ocr_reader("unknown")


def test_paddle_and_tesseract_adapters_are_explicit_stubs() -> None:
    frame = Image.new("RGB", (10, 10))
    for cls in (PaddleOCRAdapter, TesseractAdapter):
        reader = cls({"model": "placeholder"})
        with pytest.raises(NotImplementedError, match=cls.framework_name):
            reader.read(frame)


def test_rapidocr_adapter_reports_missing_dependency(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(sys.modules, "rapidocr", None)
    reader = RapidOCRAdapter({})

    with pytest.raises(RuntimeError, match="pip install rapidocr onnxruntime"):
        reader.read(Image.new("RGB", (10, 10)))


def test_rapidocr_adapter_uses_lazy_engine(monkeypatch: pytest.MonkeyPatch) -> None:
    class FakeRapidOCR:
        def __init__(self, **kwargs):
            self.kwargs = kwargs

        def __call__(self, image):
            assert image.size == (3, 4)
            return [[[[0, 0], [3, 0], [3, 4], [0, 4]], "7", 0.98]]

    fake_module = types.SimpleNamespace(RapidOCR=FakeRapidOCR)
    monkeypatch.setitem(sys.modules, "rapidocr", fake_module)

    reader = RapidOCRAdapter({"init_kwargs": {"Det.model_path": "placeholder"}})
    results = reader.read(Image.new("RGB", (10, 10)), Rect(1, 2, 3, 4))

    assert results == (OCRResult("7", 0.98, Rect(0, 0, 3, 4), "rapidocr"),)


def test_parse_rapidocr_result_supports_attribute_output() -> None:
    output = types.SimpleNamespace(
        txts=["621"],
        scores=[0.91],
        boxes=[[[0, 0], [10, 0], [10, 5], [0, 5]]],
    )

    assert parse_rapidocr_result(output) == (OCRResult("621", 0.91, Rect(0, 0, 10, 5), "rapidocr"),)


def test_parse_rapidocr_result_supports_numpy_like_boxes() -> None:
    class ArrayLike:
        def __iter__(self):
            return iter([[[0, 0], [10, 0], [10, 5], [0, 5]]])

        def __bool__(self):
            raise ValueError("ambiguous truth value")

    output = types.SimpleNamespace(
        txts=["846"],
        scores=[0.88],
        boxes=ArrayLike(),
    )

    assert parse_rapidocr_result(output) == (OCRResult("846", 0.88, Rect(0, 0, 10, 5), "rapidocr"),)
