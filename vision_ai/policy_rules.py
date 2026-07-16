from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .types import Action, ActionType, GameState, HeroStatus, UnitCandidate


@dataclass(frozen=True)
class PolicyContext:
    state: GameState
    config: dict[str, Any]
    now: float | None = None


def should_retreat(hero: HeroStatus | None, retreat_threshold: float, min_confidence: float = 0.8) -> bool:
    if hero is None or hero.health_ratio is None:
        return False
    if hero.confidence < min_confidence:
        return False
    return hero.health_ratio < retreat_threshold


def select_attack_candidate(candidates: tuple[UnitCandidate, ...], min_confidence: float) -> UnitCandidate | None:
    eligible = [u for u in candidates if u.confidence >= min_confidence]
    if not eligible:
        return None
    return max(eligible, key=lambda u: u.confidence)


def retreat_rule(context: PolicyContext) -> Action | None:
    state = context.state
    retreat_threshold = float(context.config.get("retreat_health_ratio", 0.28))
    min_hero_confidence = float(context.config.get("hero_status_min_confidence", 0.8))
    if not should_retreat(state.hero, retreat_threshold, min_hero_confidence):
        return None

    return Action(
        ActionType.RETREAT,
        {
            "reason": "low_health",
            "health_ratio": state.hero.health_ratio if state.hero else state.health_ratio,
            "confidence": state.hero.confidence if state.hero else 0.0,
        },
    )


def attack_visible_candidate_rule(context: PolicyContext) -> Action | None:
    min_confidence = float(context.config.get("attack_candidate_min_confidence", 0.55))
    target = select_attack_candidate(context.state.visible_enemies, min_confidence)
    if target is None:
        return None

    return Action(
        ActionType.ATTACK_MOVE,
        {"x": target.x, "y": target.y, "confidence": target.confidence, "kind": target.kind},
    )


def idle_camera_rule(context: PolicyContext) -> Action | None:
    return Action(ActionType.MOVE_CAMERA, {"dx": 0, "dy": 0})
