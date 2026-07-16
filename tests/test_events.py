from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from vision_ai.events import EVENT_SCHEMA_VERSION, JsonlEventLogger, to_jsonable
from vision_ai.types import Action, ActionType, FusionMetadata, HeroStatus


def test_to_jsonable_handles_dataclasses_enums_and_tuples() -> None:
    value = {
        "action": Action(ActionType.RETREAT, {"direction": (1, 0)}),
        "hero": HeroStatus(health_ratio=0.5, mana_ratio=0.25, confidence=0.9),
        "fusion": FusionMetadata("state_fusion_v1", enemy_labels=("enemy_hero",)),
    }

    assert to_jsonable(value) == {
        "action": {"kind": "RETREAT", "params": {"direction": [1, 0]}},
        "hero": {
            "health_ratio": 0.5,
            "mana_ratio": 0.25,
            "health_current": None,
            "health_max": None,
            "mana_current": None,
            "mana_max": None,
            "level": None,
            "is_alive": None,
            "confidence": 0.9,
        },
        "fusion": {
            "schema_version": "state_fusion_v1",
            "visible_enemies_source": "unknown",
            "detection_count": 0,
            "track_count": 0,
            "min_detection_confidence": 0.0,
            "min_track_confidence": 0.0,
            "enemy_labels": ["enemy_hero"],
        },
    }


def test_jsonl_event_logger_writes_schema_event_type_and_payload(tmp_path: Path) -> None:
    path = tmp_path / "events" / "events.jsonl"

    with JsonlEventLogger(path) as logger:
        logger.write("test_event", {"action": Action(ActionType.NOOP)})

    records = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    assert len(records) == 1
    assert records[0]["schema"] == EVENT_SCHEMA_VERSION
    assert records[0]["event_type"] == "test_event"
    assert records[0]["payload"] == {"action": {"kind": "NOOP", "params": {}}}
    assert isinstance(records[0]["timestamp"], float)
    assert isinstance(records[0]["monotonic"], float)


def test_jsonl_event_logger_can_be_disabled(tmp_path: Path) -> None:
    path = tmp_path / "events.jsonl"

    logger = JsonlEventLogger(path, enabled=False)
    logger.write("ignored", {"value": 1})

    assert not path.exists()
