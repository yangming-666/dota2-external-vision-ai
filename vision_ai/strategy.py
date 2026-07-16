from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .policy_rules import (
    PolicyContext,
    attack_visible_candidate_rule,
    idle_camera_rule,
    retreat_rule,
    select_attack_candidate,
    should_retreat,
)
from .types import Action, GameState

__all__ = ["Strategy", "select_attack_candidate", "should_retreat"]


@dataclass
class Strategy:
    config: dict[str, Any]

    def decide(self, state: GameState) -> Action:
        context = PolicyContext(state=state, config=self.config)
        for rule in (retreat_rule, attack_visible_candidate_rule, idle_camera_rule):
            action = rule(context)
            if action is not None:
                return action
        raise RuntimeError("strategy policy rules produced no action")
