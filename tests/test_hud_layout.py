from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from vision_ai.hud_layout import default_hud_rois, detect_color_bar, detect_hud_rois, group_runs


def test_group_runs_groups_contiguous_values() -> None:
    assert group_runs([1, 2, 3, 7, 8, 10]) == [(1, 3), (7, 8), (10, 10)]
    assert group_runs([]) == []


def test_group_runs_can_group_strided_scan_values() -> None:
    assert group_runs([0, 4, 8, 20, 24], max_gap=4) == [(0, 8), (20, 24)]


def test_default_hud_rois_scale_from_1080p() -> None:
    rois = default_hud_rois(3840, 2160)

    assert rois["health_bar"] == [864, 1860, 656, 36]
    assert rois["mana_bar"] == [864, 1900, 656, 28]


def test_detect_color_bar_finds_synthetic_health_and_mana_bars() -> None:
    image = Image.new("RGB", (1000, 600), (10, 10, 10))
    draw = ImageDraw.Draw(image)
    draw.rectangle((250, 470, 760, 490), fill=(50, 210, 45))
    draw.rectangle((250, 505, 760, 525), fill=(45, 110, 220))

    health = detect_color_bar(image, "health")
    mana = detect_color_bar(image, "mana")

    assert health is not None
    assert mana is not None
    assert health[0] <= 250
    assert health[0] + health[2] >= 760
    assert mana[0] <= 250
    assert mana[0] + mana[2] >= 760


def test_detect_hud_rois_uses_detected_bars_for_play_area() -> None:
    image = Image.new("RGB", (1000, 600), (10, 10, 10))
    draw = ImageDraw.Draw(image)
    draw.rectangle((250, 470, 760, 490), fill=(50, 210, 45))
    draw.rectangle((250, 505, 760, 525), fill=(45, 110, 220))

    rois = detect_hud_rois(image)

    assert rois["health_bar"][0] <= 250
    assert rois["mana_bar"][0] <= 250
    assert rois["center_play_area"][1] == 48
    assert rois["center_play_area"][3] < 470


def test_detect_color_bar_handles_scaled_hud_widths_below_fifteen_percent() -> None:
    image = Image.new("RGB", (3840, 2160), (10, 10, 10))
    draw = ImageDraw.Draw(image)
    draw.rectangle((1428, 2061, 1980, 2096), fill=(80, 171, 56))
    draw.rectangle((1428, 2104, 1852, 2115), fill=(57, 108, 188))

    health = detect_color_bar(image, "health")
    mana = detect_color_bar(image, "mana")

    assert health is not None
    assert health[0] <= 1428
    assert health[0] + health[2] >= 1980
    assert mana is not None
    assert mana[0] <= 1428
    assert mana[0] + mana[2] >= 1852
