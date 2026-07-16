from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from .policy_rules import PolicyContext, attack_visible_candidate_rule, idle_camera_rule, retreat_rule
from .types import Action, GameState

Rule = Callable[[PolicyContext], Action | None]


def py_trees_available() -> bool:
    try:
        import py_trees  # noqa: F401
    except ImportError:
        return False
    return True


@dataclass
class PyTreesStrategy:
    config: dict[str, Any] = field(default_factory=dict)
    rules: tuple[tuple[str, Rule], ...] = (
        ("retreat", retreat_rule),
        ("attack_visible_candidate", attack_visible_candidate_rule),
        ("idle_camera", idle_camera_rule),
    )

    def decide(self, state: GameState) -> Action:
        try:
            import py_trees
        except ImportError as exc:
            raise RuntimeError(
                "py_trees is not installed; install the policy extra before using PyTreesStrategy."
            ) from exc

        context = PolicyContext(state=state, config=self.config, now=state.timestamp)
        selected: dict[str, Action] = {}

        class RuleBehaviour(py_trees.behaviour.Behaviour):
            def __init__(self, name: str, rule: Rule) -> None:
                super().__init__(name=name)
                self.rule = rule

            def update(self) -> py_trees.common.Status:
                action = self.rule(context)
                if action is None:
                    return py_trees.common.Status.FAILURE
                selected["action"] = action
                return py_trees.common.Status.SUCCESS

        root = py_trees.composites.Selector(name="visible_state_policy", memory=False)
        root.add_children([RuleBehaviour(name, rule) for name, rule in self.rules])
        tree = py_trees.trees.BehaviourTree(root)
        tree.tick()
        action = selected.get("action")
        if action is None:
            raise RuntimeError("py_trees policy produced no action")
        return action
