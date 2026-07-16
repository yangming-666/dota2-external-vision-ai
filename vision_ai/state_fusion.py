from __future__ import annotations

import time
from dataclasses import dataclass

from .detection import Detection, detections_to_unit_candidates
from .tracking import Track
from .types import FusionMetadata, GameState, HeroStatus, HudLayout, UnitCandidate

STATE_FUSION_VERSION = "state_fusion_v1"


@dataclass(frozen=True)
class FusionInput:
    timestamp: float | None = None
    hero: HeroStatus | None = None
    hud: HudLayout | None = None
    detections: tuple[Detection, ...] = ()
    tracks: tuple[Track, ...] = ()
    notes: tuple[str, ...] = ()


def track_to_unit_candidate(track: Track) -> UnitCandidate:
    x = track.bbox.x + track.bbox.width // 2
    y = track.bbox.y + track.bbox.height // 2
    confidence = max(0.0, min(track.confidence, 1.0))
    if track.missed > 0:
        confidence *= 0.5
    return UnitCandidate(x, y, confidence, track.label)


def tracks_to_unit_candidates(
    tracks: tuple[Track, ...],
    enemy_labels: set[str] | None = None,
    min_confidence: float = 0.0,
) -> tuple[UnitCandidate, ...]:
    labels = enemy_labels or {"enemy_hero", "enemy_creep", "enemy_unit"}
    candidates = [
        track_to_unit_candidate(track)
        for track in tracks
        if track.label in labels and track.confidence >= min_confidence
    ]
    return tuple(candidates)


def fuse_state(
    fusion_input: FusionInput,
    enemy_labels: set[str] | None = None,
    min_detection_confidence: float = 0.0,
    min_track_confidence: float = 0.0,
) -> GameState:
    timestamp = fusion_input.timestamp if fusion_input.timestamp is not None else time.time()
    notes = [STATE_FUSION_VERSION, *fusion_input.notes]
    labels = enemy_labels or {"enemy_hero", "enemy_creep", "enemy_unit"}

    if fusion_input.tracks:
        visible_enemies = tracks_to_unit_candidates(fusion_input.tracks, labels, min_track_confidence)
        visible_enemies_source = "tracks"
        notes.append("visible_enemies_from_tracks")
    else:
        visible_enemies = detections_to_unit_candidates(
            fusion_input.detections,
            enemy_labels=labels,
            min_confidence=min_detection_confidence,
        )
        visible_enemies_source = "detections" if fusion_input.detections else "none"
        if fusion_input.detections:
            notes.append("visible_enemies_from_detections")

    if not visible_enemies:
        notes.append("no_visible_enemy_candidate")

    hero = fusion_input.hero
    if hero is None:
        notes.append("hero_unavailable")

    fusion = FusionMetadata(
        schema_version=STATE_FUSION_VERSION,
        visible_enemies_source=visible_enemies_source,
        detection_count=len(fusion_input.detections),
        track_count=len(fusion_input.tracks),
        min_detection_confidence=min_detection_confidence,
        min_track_confidence=min_track_confidence,
        enemy_labels=tuple(sorted(labels)),
    )

    return GameState(
        timestamp=timestamp,
        health_ratio=hero.health_ratio if hero else None,
        mana_ratio=hero.mana_ratio if hero else None,
        hero=hero,
        hud=fusion_input.hud,
        visible_enemies=visible_enemies,
        fusion=fusion,
        notes=tuple(notes),
    )
