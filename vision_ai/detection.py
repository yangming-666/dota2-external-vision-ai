from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from PIL import Image

from .types import Rect


@dataclass(frozen=True)
class Detection:
    bbox: Rect
    label: str
    confidence: float
    source: str = "unknown"

    @property
    def center(self) -> tuple[int, int]:
        return (self.bbox.x + self.bbox.width // 2, self.bbox.y + self.bbox.height // 2)


class Detector(Protocol):
    def detect(self, frame: Image.Image) -> tuple[Detection, ...]:
        """Return visual detections in frame coordinates."""


class NullDetector:
    def detect(self, frame: Image.Image) -> tuple[Detection, ...]:
        return ()


class StaticDetector:
    def __init__(self, detections: tuple[Detection, ...]) -> None:
        self._detections = detections

    def detect(self, frame: Image.Image) -> tuple[Detection, ...]:
        return self._detections


def detections_to_unit_candidates(
    detections: tuple[Detection, ...],
    enemy_labels: set[str] | None = None,
    min_confidence: float = 0.0,
) -> tuple:
    from .types import UnitCandidate

    labels = enemy_labels or {"enemy_hero", "enemy_creep", "enemy_unit"}
    candidates: list[UnitCandidate] = []
    for detection in detections:
        if detection.label not in labels or detection.confidence < min_confidence:
            continue
        x, y = detection.center
        candidates.append(UnitCandidate(x, y, detection.confidence, detection.label))
    return tuple(candidates)
