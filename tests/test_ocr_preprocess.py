from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from vision_ai.ocr_preprocess import OCRPreprocessConfig, preprocess_ocr_crop


def test_preprocess_none_returns_rgb_without_resizing() -> None:
    image = Image.new("L", (10, 5), 120)

    processed = preprocess_ocr_crop(image, OCRPreprocessConfig(mode="none", scale=4))

    assert processed.mode == "RGB"
    assert processed.size == (10, 5)


def test_preprocess_contrast_upscales_crop() -> None:
    image = Image.new("RGB", (10, 5), "black")

    processed = preprocess_ocr_crop(image, OCRPreprocessConfig(mode="contrast", scale=3))

    assert processed.mode == "RGB"
    assert processed.size == (30, 15)


def test_preprocess_threshold_outputs_binary_rgb() -> None:
    image = Image.new("L", (2, 1))
    image.putpixel((0, 0), 50)
    image.putpixel((1, 0), 220)

    processed = preprocess_ocr_crop(image, OCRPreprocessConfig(mode="threshold", scale=1, threshold=180))

    assert processed.mode == "RGB"
    assert processed.getpixel((0, 0)) == (0, 0, 0)
    assert processed.getpixel((1, 0)) == (255, 255, 255)


def test_preprocess_invert_threshold_outputs_dark_text_style() -> None:
    image = Image.new("L", (2, 1))
    image.putpixel((0, 0), 50)
    image.putpixel((1, 0), 220)

    processed = preprocess_ocr_crop(image, OCRPreprocessConfig(mode="invert_threshold", scale=1, threshold=180))

    assert processed.getpixel((0, 0)) == (255, 255, 255)
    assert processed.getpixel((1, 0)) == (0, 0, 0)
