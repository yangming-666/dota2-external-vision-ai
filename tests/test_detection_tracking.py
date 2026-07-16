from __future__ import annotations

import sys
from pathlib import Path

import pytest
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from vision_ai.detection import Detection, NullDetector, StaticDetector, detections_to_unit_candidates
from vision_ai.tracking import NorfairTracker, SimpleTracker, norfair_available
from vision_ai.types import Rect


def test_static_and_null_detectors_follow_detector_contract() -> None:
    frame = Image.new("RGB", (100, 100))
    detection = Detection(Rect(10, 20, 30, 40), "enemy_hero", 0.9, "test")

    assert NullDetector().detect(frame) == ()
    assert StaticDetector((detection,)).detect(frame) == (detection,)
    assert detection.center == (25, 40)


def test_detections_to_unit_candidates_filters_enemy_labels_and_confidence() -> None:
    detections = (
        Detection(Rect(10, 20, 30, 40), "enemy_hero", 0.9),
        Detection(Rect(50, 60, 20, 20), "ally_hero", 0.95),
        Detection(Rect(70, 80, 20, 20), "enemy_creep", 0.2),
    )

    candidates = detections_to_unit_candidates(detections, min_confidence=0.5)

    assert len(candidates) == 1
    assert candidates[0].kind == "enemy_hero"
    assert candidates[0].x == 25
    assert candidates[0].y == 40


def test_simple_tracker_preserves_ids_for_nearby_same_label_detections() -> None:
    tracker = SimpleTracker(max_distance=30)

    first = tracker.update((Detection(Rect(10, 10, 20, 20), "enemy_hero", 0.8),))
    second = tracker.update((Detection(Rect(18, 12, 20, 20), "enemy_hero", 0.85),))

    assert len(first) == 1
    assert len(second) == 1
    assert first[0].track_id == second[0].track_id
    assert second[0].age == 2
    assert second[0].missed == 0


def test_simple_tracker_creates_new_id_for_far_detection_and_expires_missed_tracks() -> None:
    tracker = SimpleTracker(max_distance=10, max_missed=1)

    first = tracker.update((Detection(Rect(10, 10, 20, 20), "enemy_hero", 0.8),))
    second = tracker.update((Detection(Rect(200, 200, 20, 20), "enemy_hero", 0.8),))
    third = tracker.update(())

    assert [track.track_id for track in first] == [1]
    assert [track.track_id for track in second] == [1, 2]
    assert [track.track_id for track in third] == [2]
    assert third[0].missed == 1


@pytest.mark.skipif(not norfair_available(), reason="norfair is not installed")
def test_norfair_tracker_preserves_ids_for_nearby_same_label_detections() -> None:
    tracker = NorfairTracker(distance_threshold=30)

    first = tracker.update((Detection(Rect(10, 10, 20, 20), "enemy_hero", 0.8),))
    second = tracker.update((Detection(Rect(18, 12, 20, 20), "enemy_hero", 0.85),))

    assert len(first) == 1
    assert len(second) == 1
    assert first[0].track_id == second[0].track_id
    assert second[0].label == "enemy_hero"
    assert second[0].confidence == 0.85


@pytest.mark.skipif(not norfair_available(), reason="norfair is not installed")
def test_norfair_tracker_keeps_labels_from_cross_matching() -> None:
    tracker = NorfairTracker(distance_threshold=100)

    first = tracker.update((Detection(Rect(10, 10, 20, 20), "enemy_hero", 0.8),))
    second = tracker.update((Detection(Rect(12, 12, 20, 20), "ally_hero", 0.8),))

    assert len(first) == 1
    assert {track.label for track in second} == {"enemy_hero", "ally_hero"}
