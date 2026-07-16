from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from vision_ai.strategy import Strategy, select_attack_candidate, should_retreat
from vision_ai.types import ActionType, GameState, HeroStatus, UnitCandidate


def test_should_retreat_requires_confident_low_health() -> None:
    assert should_retreat(HeroStatus(health_ratio=0.2, mana_ratio=0.5, confidence=0.9), 0.28)
    assert not should_retreat(HeroStatus(health_ratio=0.2, mana_ratio=0.5, confidence=0.6), 0.28)
    assert not should_retreat(HeroStatus(health_ratio=0.8, mana_ratio=0.5, confidence=0.9), 0.28)


def test_select_attack_candidate_uses_confidence_threshold() -> None:
    candidates = (
        UnitCandidate(10, 20, 0.4, "weak"),
        UnitCandidate(30, 40, 0.8, "strong"),
        UnitCandidate(50, 60, 0.7, "medium"),
    )

    target = select_attack_candidate(candidates, 0.55)

    assert target is not None
    assert target.kind == "strong"
    assert select_attack_candidate(candidates, 0.9) is None


def test_strategy_does_not_retreat_when_hud_uncertain() -> None:
    state = GameState(
        timestamp=1.0,
        health_ratio=0.1,
        mana_ratio=0.5,
        hero=HeroStatus(health_ratio=0.1, mana_ratio=0.5, confidence=0.25),
    )

    action = Strategy({"retreat_health_ratio": 0.28}).decide(state)

    assert action.kind == ActionType.MOVE_CAMERA


def test_strategy_retreats_with_reason_when_hud_confident() -> None:
    state = GameState(
        timestamp=1.0,
        health_ratio=0.1,
        mana_ratio=0.5,
        hero=HeroStatus(health_ratio=0.1, mana_ratio=0.5, confidence=0.95),
    )

    action = Strategy({"retreat_health_ratio": 0.28}).decide(state)

    assert action.kind == ActionType.RETREAT
    assert action.params["reason"] == "low_health"
