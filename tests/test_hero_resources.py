from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from vision_ai.hero_resources import hero_status_from_resource_text


def test_hero_status_from_resource_text_uses_explicit_health_and_mana() -> None:
    hero = hero_status_from_resource_text(
        health_text="468／692",
        mana_text="246 / 471",
        fallback_health_ratio=0.1,
        fallback_mana_ratio=0.1,
    )

    assert hero.health_current == 468
    assert hero.health_max == 692
    assert round(hero.health_ratio or 0.0, 3) == 0.676
    assert hero.mana_current == 246
    assert hero.mana_max == 471
    assert round(hero.mana_ratio or 0.0, 3) == 0.522
    assert hero.is_alive is True
    assert hero.confidence == 1.0


def test_hero_status_from_resource_text_recovers_extra_ocr_digit() -> None:
    hero = hero_status_from_resource_text(mana_text="2461471", fallback_health_ratio=0.7)

    assert hero.health_ratio == 0.7
    assert hero.mana_current == 246
    assert hero.mana_max == 471
    assert round(hero.mana_ratio or 0.0, 3) == 0.522
    assert hero.confidence == 0.58


def test_hero_status_from_resource_text_uses_fallback_when_ocr_missing() -> None:
    hero = hero_status_from_resource_text(
        health_text="hp",
        mana_text=None,
        fallback_health_ratio=0.4,
        fallback_mana_ratio=0.2,
        fallback_confidence=0.3,
    )

    assert hero.health_current is None
    assert hero.health_ratio == 0.4
    assert hero.mana_ratio == 0.2
    assert hero.confidence == 0.3
