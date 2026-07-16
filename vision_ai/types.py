from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any


class ActionType(StrEnum):
    NOOP = "NOOP"
    RETREAT = "RETREAT"
    ATTACK_MOVE = "ATTACK_MOVE"
    MOVE_CAMERA = "MOVE_CAMERA"


@dataclass(frozen=True)
class UnitCandidate:
    x: int
    y: int
    confidence: float
    kind: str = "unknown"


@dataclass(frozen=True)
class Rect:
    x: int
    y: int
    width: int
    height: int


@dataclass(frozen=True)
class HudLayout:
    health_bar: Rect
    mana_bar: Rect
    center_play_area: Rect
    minimap: Rect
    confidence: float


@dataclass(frozen=True)
class HeroStatus:
    health_ratio: float | None = None
    mana_ratio: float | None = None
    health_current: int | None = None
    health_max: int | None = None
    mana_current: int | None = None
    mana_max: int | None = None
    level: int | None = None
    is_alive: bool | None = None
    confidence: float = 0.0


@dataclass(frozen=True)
class FusionMetadata:
    schema_version: str
    visible_enemies_source: str = "unknown"
    detection_count: int = 0
    track_count: int = 0
    min_detection_confidence: float = 0.0
    min_track_confidence: float = 0.0
    enemy_labels: tuple[str, ...] = ()


@dataclass(frozen=True)
class GameState:
    timestamp: float
    health_ratio: float | None = None
    mana_ratio: float | None = None
    hero: HeroStatus | None = None
    hud: HudLayout | None = None
    visible_enemies: tuple[UnitCandidate, ...] = ()
    fusion: FusionMetadata | None = None
    notes: tuple[str, ...] = ()


@dataclass(frozen=True)
class Action:
    kind: ActionType
    params: dict[str, Any] = field(default_factory=dict)
