from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from vision_ai.policy_rules import (
    PolicyContext,
    attack_visible_candidate_rule,
    idle_camera_rule,
    retreat_rule,
)
from vision_ai.strategy import Strategy
from vision_ai.types import ActionType, GameState, HeroStatus, UnitCandidate


def context(state: GameState) -> PolicyContext:
    return PolicyContext(
        state=state,
        config={
            "retreat_health_ratio": 0.28,
            "hero_status_min_confidence": 0.8,
            "attack_candidate_min_confidence": 0.55,
        },
    )


def test_retreat_rule_requires_confident_low_health() -> None:
    uncertain = GameState(
        timestamp=1.0,
        hero=HeroStatus(health_ratio=0.1, mana_ratio=0.5, confidence=0.6),
    )
    confident = GameState(
        timestamp=1.0,
        hero=HeroStatus(health_ratio=0.1, mana_ratio=0.5, confidence=0.9),
    )

    assert retreat_rule(context(uncertain)) is None
    assert retreat_rule(context(confident)).kind == ActionType.RETREAT


def test_attack_visible_candidate_rule_requires_candidate_confidence() -> None:
    state = GameState(
        timestamp=1.0,
        visible_enemies=(
            UnitCandidate(10, 20, 0.3, "enemy_hero"),
            UnitCandidate(30, 40, 0.9, "enemy_creep"),
        ),
    )

    action = attack_visible_candidate_rule(context(state))

    assert action is not None
    assert action.kind == ActionType.ATTACK_MOVE
    assert action.params["x"] == 30
    assert action.params["kind"] == "enemy_creep"


def test_idle_camera_rule_is_default_action() -> None:
    action = idle_camera_rule(context(GameState(timestamp=1.0)))

    assert action.kind == ActionType.MOVE_CAMERA


def test_strategy_rule_order_prefers_retreat_over_attack() -> None:
    state = GameState(
        timestamp=1.0,
        hero=HeroStatus(health_ratio=0.1, mana_ratio=0.5, confidence=0.9),
        visible_enemies=(UnitCandidate(10, 20, 0.9, "enemy_hero"),),
    )

    action = Strategy(
        {
            "retreat_health_ratio": 0.28,
            "hero_status_min_confidence": 0.8,
            "attack_candidate_min_confidence": 0.55,
        }
    ).decide(state)

    assert action.kind == ActionType.RETREAT
