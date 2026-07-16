from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from vision_ai.actions import ActionQueue, reject_high_risk_when_uncertain
from vision_ai.types import Action, ActionType


def action(kind: ActionType, label: str) -> Action:
    return Action(kind, {"label": label})


def test_pop_ready_prefers_priority_then_created_at() -> None:
    queue = ActionQueue()
    queue.enqueue(action(ActionType.MOVE_CAMERA, "old-low"), created_at=1.0, not_before=1.0, priority=1)
    queue.enqueue(action(ActionType.MOVE_CAMERA, "new-high"), created_at=3.0, not_before=1.0, priority=5)
    queue.enqueue(action(ActionType.MOVE_CAMERA, "old-high"), created_at=2.0, not_before=1.0, priority=5)

    first = queue.pop_ready(10.0)
    second = queue.pop_ready(10.0)
    third = queue.pop_ready(10.0)

    assert first is not None
    assert second is not None
    assert third is not None
    assert first.action.params["label"] == "old-high"
    assert second.action.params["label"] == "new-high"
    assert third.action.params["label"] == "old-low"


def test_pop_ready_honors_not_before_delay() -> None:
    queue = ActionQueue()
    queue.enqueue(action(ActionType.MOVE_CAMERA, "later"), created_at=1.0, not_before=5.0, priority=10)
    queue.enqueue(action(ActionType.MOVE_CAMERA, "now"), created_at=2.0, not_before=2.0, priority=1)

    ready = queue.pop_ready(3.0)

    assert ready is not None
    assert ready.action.params["label"] == "now"
    assert len(queue) == 1
    assert queue.pop_ready(4.0) is None
    assert queue.pop_ready(5.0) is not None


def test_clear_removes_all_queued_actions() -> None:
    queue = ActionQueue()
    queue.enqueue(action(ActionType.MOVE_CAMERA, "one"), created_at=1.0)
    queue.enqueue(action(ActionType.MOVE_CAMERA, "two"), created_at=2.0)

    queue.clear()

    assert len(queue) == 0
    assert queue.pop_ready(10.0) is None


def test_reject_high_risk_when_uncertain() -> None:
    assert reject_high_risk_when_uncertain(Action(ActionType.RETREAT), 0.49, 0.5)
    assert reject_high_risk_when_uncertain(Action(ActionType.ATTACK_MOVE), 0.49, 0.5)
    assert not reject_high_risk_when_uncertain(Action(ActionType.RETREAT), 0.5, 0.5)
    assert not reject_high_risk_when_uncertain(Action(ActionType.MOVE_CAMERA), 0.1, 0.5)
