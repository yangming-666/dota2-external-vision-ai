from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from vision_ai.policy_tree import PyTreesStrategy, py_trees_available  # noqa: E402
from vision_ai.types import ActionType, GameState, HeroStatus, UnitCandidate  # noqa: E402

pytestmark = pytest.mark.skipif(not py_trees_available(), reason="py_trees is not installed")


def config() -> dict[str, float]:
    return {
        "retreat_health_ratio": 0.28,
        "hero_status_min_confidence": 0.8,
        "attack_candidate_min_confidence": 0.55,
    }


def test_py_trees_strategy_prefers_retreat_over_attack() -> None:
    state = GameState(
        timestamp=1.0,
        hero=HeroStatus(health_ratio=0.1, mana_ratio=0.5, confidence=0.9),
        visible_enemies=(UnitCandidate(10, 20, 0.9, "enemy_hero"),),
    )

    action = PyTreesStrategy(config()).decide(state)

    assert action.kind == ActionType.RETREAT
    assert action.params["reason"] == "low_health"


def test_py_trees_strategy_attacks_when_retreat_rule_fails() -> None:
    state = GameState(
        timestamp=1.0,
        hero=HeroStatus(health_ratio=0.8, mana_ratio=0.5, confidence=0.9),
        visible_enemies=(UnitCandidate(30, 40, 0.9, "enemy_creep"),),
    )

    action = PyTreesStrategy(config()).decide(state)

    assert action.kind == ActionType.ATTACK_MOVE
    assert action.params["x"] == 30


def test_py_trees_strategy_falls_back_to_idle_camera() -> None:
    action = PyTreesStrategy(config()).decide(GameState(timestamp=1.0))

    assert action.kind == ActionType.MOVE_CAMERA
