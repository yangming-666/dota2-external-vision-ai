from __future__ import annotations

import time
from dataclasses import dataclass, field

from .types import Action, ActionType


@dataclass(frozen=True)
class QueuedAction:
    action: Action
    created_at: float = field(default_factory=time.monotonic)
    not_before: float | None = None
    priority: int = 0
    reason: str = ""
    source: str = ""

    def __post_init__(self) -> None:
        if self.not_before is None:
            object.__setattr__(self, "not_before", self.created_at)


class ActionQueue:
    def __init__(self) -> None:
        self._items: list[QueuedAction] = []

    def enqueue(
        self,
        action: Action,
        *,
        created_at: float | None = None,
        not_before: float | None = None,
        priority: int = 0,
        reason: str = "",
        source: str = "",
    ) -> QueuedAction:
        queued = QueuedAction(
            action=action,
            created_at=time.monotonic() if created_at is None else created_at,
            not_before=not_before,
            priority=priority,
            reason=reason,
            source=source,
        )
        self._items.append(queued)
        return queued

    def pop_ready(self, now: float | None = None) -> QueuedAction | None:
        current_time = time.monotonic() if now is None else now
        ready = [
            (index, item)
            for index, item in enumerate(self._items)
            if item.not_before is not None and item.not_before <= current_time
        ]
        if not ready:
            return None

        index, item = min(
            ready,
            key=lambda entry: (-entry[1].priority, entry[1].created_at, entry[1].not_before or 0.0),
        )
        del self._items[index]
        return item

    def clear(self) -> None:
        self._items.clear()

    def __len__(self) -> int:
        return len(self._items)


def reject_high_risk_when_uncertain(
    action: Action,
    confidence: float,
    threshold: float,
) -> bool:
    high_risk_actions = {ActionType.RETREAT, ActionType.ATTACK_MOVE}
    return action.kind in high_risk_actions and confidence < threshold
