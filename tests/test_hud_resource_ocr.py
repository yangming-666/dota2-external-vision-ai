from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from vision_ai.hud_resource_ocr import best_resource_value, candidate_resource_values, normalize_resource_text


def test_normalize_resource_text_maps_fullwidth_separator() -> None:
    assert normalize_resource_text("468／692") == "468/692"


def test_best_resource_value_parses_explicit_separator() -> None:
    value = best_resource_value("468／692")

    assert value is not None
    assert value.current == 468
    assert value.maximum == 692
    assert round(value.ratio, 3) == 0.676
    assert value.correction == "explicit_separator"


def test_candidate_resource_values_can_recover_from_extra_digit() -> None:
    candidates = candidate_resource_values("2461471")
    normalized = {candidate.normalized_text: candidate for candidate in candidates}

    assert "246/471" in normalized
    assert normalized["246/471"].correction.startswith("delete_digit_")
    assert normalized["246/471"].confidence < 1.0


def test_best_resource_value_returns_none_for_no_digits() -> None:
    assert best_resource_value("mana") is None
