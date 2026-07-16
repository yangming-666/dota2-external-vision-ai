from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from vision_ai.hud_roi_extractor import (
    clamp_rect,
    derive_bar_number_rois,
    derive_hud_ocr_rois,
    derive_item_quantity_rois,
)
from vision_ai.types import HudLayout, Rect


def hud_layout(confidence: float = 1.0) -> HudLayout:
    return HudLayout(
        health_bar=Rect(400, 900, 600, 30),
        mana_bar=Rect(400, 935, 600, 24),
        center_play_area=Rect(0, 80, 1920, 800),
        minimap=Rect(0, 800, 280, 280),
        confidence=confidence,
    )


def test_bar_number_rois_are_derived_from_health_and_mana_bars() -> None:
    rois = derive_bar_number_rois(hud_layout())

    assert [roi.field for roi in rois] == ["health_value", "mana_value"]
    assert rois[0].rect.x > 400
    assert rois[0].rect.width > 1
    assert rois[0].confidence == 0.85


def test_item_quantity_rois_create_six_slots() -> None:
    rois = derive_item_quantity_rois(hud_layout())

    assert len(rois) == 6
    assert rois[0].field == "item_1_quantity"
    assert rois[-1].field == "item_6_quantity"
    assert rois[3].rect.y > rois[0].rect.y


def test_derive_hud_ocr_rois_returns_expected_field_set() -> None:
    rois = derive_hud_ocr_rois(hud_layout())
    fields = {roi.field for roi in rois}

    assert "hero_level" in fields
    assert "health_value" in fields
    assert "mana_value" in fields
    assert "ability_1_cooldown" in fields
    assert "ability_6_cooldown" in fields
    assert "item_1_quantity" in fields
    assert "item_6_quantity" in fields
    assert "gold" in fields


def test_derive_hud_ocr_rois_returns_empty_when_hud_uncertain() -> None:
    assert derive_hud_ocr_rois(hud_layout(confidence=0.0)) == ()


def test_clamp_rect_keeps_positive_dimensions() -> None:
    assert clamp_rect(Rect(-5, -4, 0, 0), width=10, height=10) == Rect(0, 0, 1, 1)
    assert clamp_rect(Rect(8, 8, 10, 10), width=10, height=10) == Rect(8, 8, 2, 2)
