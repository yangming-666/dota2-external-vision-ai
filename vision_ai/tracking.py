from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from .detection import Detection
from .types import Rect


@dataclass(frozen=True)
class Track:
    track_id: int
    bbox: Rect
    label: str
    confidence: float
    age: int = 1
    missed: int = 0


class Tracker(Protocol):
    def update(self, detections: tuple[Detection, ...]) -> tuple[Track, ...]:
        """Update tracks with current frame detections."""


def norfair_available() -> bool:
    try:
        import norfair  # noqa: F401
    except ImportError:
        return False
    return True


def bbox_center(rect: Rect) -> tuple[float, float]:
    return (rect.x + rect.width / 2.0, rect.y + rect.height / 2.0)


def squared_distance(a: Rect, b: Rect) -> float:
    ax, ay = bbox_center(a)
    bx, by = bbox_center(b)
    return (ax - bx) ** 2 + (ay - by) ** 2


class SimpleTracker:
    def __init__(self, max_distance: float = 80.0, max_missed: int = 3) -> None:
        self.max_distance_sq = max_distance * max_distance
        self.max_missed = max_missed
        self._next_id = 1
        self._tracks: list[Track] = []

    def update(self, detections: tuple[Detection, ...]) -> tuple[Track, ...]:
        unmatched_track_indexes = set(range(len(self._tracks)))
        unmatched_detection_indexes = set(range(len(detections)))
        assignments: list[tuple[int, int]] = []

        pairs: list[tuple[float, int, int]] = []
        for track_index, track in enumerate(self._tracks):
            for detection_index, detection in enumerate(detections):
                if track.label != detection.label:
                    continue
                distance = squared_distance(track.bbox, detection.bbox)
                if distance <= self.max_distance_sq:
                    pairs.append((distance, track_index, detection_index))

        for _, track_index, detection_index in sorted(pairs, key=lambda item: item[0]):
            if track_index not in unmatched_track_indexes or detection_index not in unmatched_detection_indexes:
                continue
            assignments.append((track_index, detection_index))
            unmatched_track_indexes.remove(track_index)
            unmatched_detection_indexes.remove(detection_index)

        updated: list[Track] = []
        for track_index, detection_index in assignments:
            track = self._tracks[track_index]
            detection = detections[detection_index]
            updated.append(
                Track(
                    track_id=track.track_id,
                    bbox=detection.bbox,
                    label=detection.label,
                    confidence=detection.confidence,
                    age=track.age + 1,
                    missed=0,
                )
            )

        for track_index in sorted(unmatched_track_indexes):
            track = self._tracks[track_index]
            missed = track.missed + 1
            if missed <= self.max_missed:
                updated.append(
                    Track(
                        track_id=track.track_id,
                        bbox=track.bbox,
                        label=track.label,
                        confidence=track.confidence,
                        age=track.age,
                        missed=missed,
                    )
                )

        for detection_index in sorted(unmatched_detection_indexes):
            detection = detections[detection_index]
            updated.append(
                Track(
                    track_id=self._next_id,
                    bbox=detection.bbox,
                    label=detection.label,
                    confidence=detection.confidence,
                )
            )
            self._next_id += 1

        self._tracks = sorted(updated, key=lambda track: track.track_id)
        return tuple(self._tracks)


class NorfairTracker:
    def __init__(self, distance_threshold: float = 80.0, hit_counter_max: int = 3) -> None:
        try:
            import norfair
            import numpy as np
        except ImportError as exc:
            raise RuntimeError(
                "norfair is not installed; install the tracking extra before using NorfairTracker."
            ) from exc

        self._norfair = norfair
        self._np = np
        self._tracker = norfair.Tracker(
            distance_function=self._distance,
            distance_threshold=distance_threshold,
            hit_counter_max=hit_counter_max,
            initialization_delay=0,
        )

    @staticmethod
    def _distance(detection: object, tracked_object: object) -> float:
        detection_label = getattr(detection, "label", None)
        tracked_label = getattr(getattr(tracked_object, "last_detection", None), "label", None)
        if detection_label != tracked_label:
            return float("inf")
        detection_points = detection.points
        tracked_points = tracked_object.estimate
        dx = float(detection_points[0][0] - tracked_points[0][0])
        dy = float(detection_points[0][1] - tracked_points[0][1])
        return (dx * dx + dy * dy) ** 0.5

    def _to_norfair_detection(self, detection: Detection) -> object:
        cx, cy = detection.center
        return self._norfair.Detection(
            points=self._np.array([[cx, cy]], dtype=float),
            scores=self._np.array([detection.confidence], dtype=float),
            data=detection,
            label=detection.label,
        )

    def update(self, detections: tuple[Detection, ...]) -> tuple[Track, ...]:
        tracked_objects = self._tracker.update([self._to_norfair_detection(detection) for detection in detections])
        tracks: list[Track] = []
        for obj in tracked_objects:
            detection = getattr(getattr(obj, "last_detection", None), "data", None)
            if not isinstance(detection, Detection):
                continue
            tracks.append(
                Track(
                    track_id=int(obj.id),
                    bbox=detection.bbox,
                    label=detection.label,
                    confidence=detection.confidence,
                    age=max(1, int(getattr(obj, "age", 0)) + 1),
                    missed=max(0, int(getattr(obj, "hit_counter_is_positive", True) is False)),
                )
            )
        return tuple(sorted(tracks, key=lambda track: track.track_id))
