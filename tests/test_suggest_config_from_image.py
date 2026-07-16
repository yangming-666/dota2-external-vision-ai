from __future__ import annotations

import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tests.test_suggest_config_from_readiness import config
from tools.suggest_config_from_image import suggest_config_from_image


def test_suggest_config_from_image_writes_safe_bar_roi_suggestion(tmp_path: Path) -> None:
    config_path = tmp_path / "config.local.json"
    image_path = tmp_path / "screen.png"
    suggested_path = tmp_path / "config.suggested.json"
    summary_path = tmp_path / "config_suggestion.json"
    preview_path = tmp_path / "preview.png"
    config_path.write_text(json.dumps(config()), encoding="utf-8")
    image = Image.new("RGB", (3840, 2160), (10, 10, 10))
    draw = ImageDraw.Draw(image)
    draw.rectangle((1428, 2061, 1980, 2096), fill=(80, 171, 56))
    draw.rectangle((1428, 2104, 1852, 2115), fill=(57, 108, 188))
    image.save(image_path)

    summary = suggest_config_from_image(config_path, image_path, suggested_path, summary_path, preview_path)

    assert summary["format"] == "config_suggestion_from_readiness_v1"
    assert summary["change_count"] == 2
    assert suggested_path.is_file()
    assert summary_path.is_file()
    assert preview_path.is_file()
    suggested = json.loads(suggested_path.read_text(encoding="utf-8"))
    assert suggested["perception"]["rois"]["health_bar"][0] <= 1428
    assert suggested["perception"]["rois"]["mana_bar"][0] <= 1428
