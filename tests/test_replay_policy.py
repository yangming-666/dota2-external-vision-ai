from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.replay_policy import replay_file, replay_records, restore_state


def observation(index: int, health: float, confidence: float, original_action: str) -> dict:
    return {
        "index": index,
        "timestamp": float(index),
        "state": {
            "timestamp": float(index),
            "health_ratio": health,
            "mana_ratio": 0.7,
            "hero": {
                "health_ratio": health,
                "mana_ratio": 0.7,
                "confidence": confidence,
            },
            "visible_enemies": [],
        },
        "suggested_action": {"kind": original_action, "params": {}},
    }


def test_replay_records_counts_replayed_original_changed_and_high_risk() -> None:
    records = [
        observation(0, 0.9, 0.95, "MOVE_CAMERA"),
        observation(1, 0.2, 0.95, "MOVE_CAMERA"),
        {
            "index": 2,
            "timestamp": 2.0,
            "state": {
                "hero": {"health_ratio": 0.9, "mana_ratio": 0.7, "confidence": 0.95},
                "visible_enemies": [{"x": 10, "y": 20, "confidence": 0.9, "kind": "enemy_hero"}],
            },
            "suggested_action": {
                "kind": "ATTACK_MOVE",
                "params": {"x": 10, "y": 20, "confidence": 0.9, "kind": "enemy_hero"},
            },
        },
    ]
    config = {
        "strategy": {
            "retreat_health_ratio": 0.28,
            "hero_status_min_confidence": 0.8,
            "attack_candidate_min_confidence": 0.55,
        }
    }

    summary = replay_records(records, config)

    assert summary == {
        "frame_count": 3,
        "replayed_action_counts": {"ATTACK_MOVE": 1, "MOVE_CAMERA": 1, "RETREAT": 1},
        "original_action_counts": {"ATTACK_MOVE": 1, "MOVE_CAMERA": 2},
        "changed_action_count": 1,
        "high_risk_action_count": 2,
    }


def test_replay_file_reads_jsonl_and_config_dict(tmp_path: Path) -> None:
    jsonl_path = tmp_path / "observations.jsonl"
    records = [
        observation(0, 0.2, 0.95, "RETREAT"),
        observation(1, 0.2, 0.2, "RETREAT"),
    ]
    jsonl_path.write_text("\n".join(json.dumps(record) for record in records) + "\n", encoding="utf-8")

    summary = replay_file(
        jsonl_path,
        {
            "strategy": {
                "retreat_health_ratio": 0.28,
                "hero_status_min_confidence": 0.8,
                "attack_candidate_min_confidence": 0.55,
            }
        },
    )

    assert summary["frame_count"] == 2
    assert summary["replayed_action_counts"] == {"MOVE_CAMERA": 1, "RETREAT": 1}
    assert summary["original_action_counts"] == {"RETREAT": 2}
    assert summary["changed_action_count"] == 1
    assert summary["high_risk_action_count"] == 1


def test_restore_state_handles_missing_fields_conservatively() -> None:
    state = restore_state({"state": {"visible_enemies": [{"x": "bad", "confidence": 0.9}]}})

    assert state.timestamp == 0.0
    assert state.hero is None
    assert state.hud is None
    assert state.visible_enemies == ()


def test_restore_state_restores_fusion_metadata() -> None:
    state = restore_state(
        {
            "state": {
                "timestamp": 1.0,
                "fusion": {
                    "schema_version": "state_fusion_v1",
                    "visible_enemies_source": "tracks",
                    "detection_count": 2,
                    "track_count": 1,
                    "min_detection_confidence": 0.5,
                    "min_track_confidence": 0.7,
                    "enemy_labels": ["enemy_hero"],
                },
            }
        }
    )

    assert state.fusion is not None
    assert state.fusion.schema_version == "state_fusion_v1"
    assert state.fusion.visible_enemies_source == "tracks"
    assert state.fusion.detection_count == 2
    assert state.fusion.track_count == 1
    assert state.fusion.enemy_labels == ("enemy_hero",)
