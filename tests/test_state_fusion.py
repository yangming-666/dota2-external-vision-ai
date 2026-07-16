from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from vision_ai.detection import Detection
from vision_ai.state_fusion import STATE_FUSION_VERSION, FusionInput, fuse_state, tracks_to_unit_candidates
from vision_ai.tracking import Track
from vision_ai.types import HeroStatus, Rect


def test_fuse_state_uses_detections_when_tracks_absent() -> None:
    state = fuse_state(
        FusionInput(
            timestamp=10.0,
            hero=HeroStatus(health_ratio=0.8, mana_ratio=0.6, confidence=0.9),
            detections=(
                Detection(Rect(10, 20, 30, 40), "enemy_hero", 0.9),
                Detection(Rect(50, 60, 20, 20), "ally_hero", 0.9),
            ),
        ),
        min_detection_confidence=0.5,
    )

    assert state.timestamp == 10.0
    assert state.health_ratio == 0.8
    assert len(state.visible_enemies) == 1
    assert state.visible_enemies[0].kind == "enemy_hero"
    assert state.fusion is not None
    assert state.fusion.schema_version == STATE_FUSION_VERSION
    assert state.fusion.visible_enemies_source == "detections"
    assert state.fusion.detection_count == 2
    assert state.fusion.track_count == 0
    assert state.fusion.min_detection_confidence == 0.5
    assert state.fusion.enemy_labels == ("enemy_creep", "enemy_hero", "enemy_unit")
    assert STATE_FUSION_VERSION in state.notes
    assert "visible_enemies_from_detections" in state.notes


def test_fuse_state_prefers_tracks_over_detections() -> None:
    state = fuse_state(
        FusionInput(
            timestamp=10.0,
            hero=HeroStatus(health_ratio=0.8, mana_ratio=0.6, confidence=0.9),
            detections=(Detection(Rect(10, 20, 30, 40), "enemy_hero", 0.9),),
            tracks=(Track(7, Rect(100, 120, 20, 20), "enemy_creep", 0.8),),
        )
    )

    assert len(state.visible_enemies) == 1
    assert state.visible_enemies[0].kind == "enemy_creep"
    assert state.visible_enemies[0].x == 110
    assert state.fusion is not None
    assert state.fusion.visible_enemies_source == "tracks"
    assert state.fusion.detection_count == 1
    assert state.fusion.track_count == 1
    assert "visible_enemies_from_tracks" in state.notes


def test_tracks_to_unit_candidates_reduces_confidence_for_missed_tracks() -> None:
    candidates = tracks_to_unit_candidates((Track(1, Rect(0, 0, 10, 10), "enemy_hero", 0.8, missed=1),))

    assert len(candidates) == 1
    assert candidates[0].confidence == 0.4


def test_fuse_state_marks_missing_hero_and_no_enemies() -> None:
    state = fuse_state(FusionInput(timestamp=1.0))

    assert state.hero is None
    assert state.fusion is not None
    assert state.fusion.visible_enemies_source == "none"
    assert "hero_unavailable" in state.notes
    assert "no_visible_enemy_candidate" in state.notes


def test_fuse_state_records_custom_enemy_labels_and_track_threshold() -> None:
    state = fuse_state(
        FusionInput(
            timestamp=1.0,
            tracks=(
                Track(1, Rect(0, 0, 10, 10), "neutral_creep", 0.8),
                Track(2, Rect(20, 20, 10, 10), "enemy_hero", 0.8),
            ),
        ),
        enemy_labels={"neutral_creep"},
        min_track_confidence=0.7,
    )

    assert len(state.visible_enemies) == 1
    assert state.visible_enemies[0].kind == "neutral_creep"
    assert state.fusion is not None
    assert state.fusion.enemy_labels == ("neutral_creep",)
    assert state.fusion.min_track_confidence == 0.7
