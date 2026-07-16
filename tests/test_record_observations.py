from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from record_observations import (  # noqa: E402
    OBSERVATION_SESSION_FORMAT,
    add_observation_to_stats,
    new_observation_stats,
    observation_record,
    write_observation_manifest,
)
from vision_ai.types import Action, ActionType, GameState, HeroStatus  # noqa: E402


def test_observation_stats_summarize_hud_and_actions(tmp_path: Path) -> None:
    stats = new_observation_stats()
    records = [
        observation_record(
            0,
            GameState(
                timestamp=10.0,
                health_ratio=0.75,
                mana_ratio=0.5,
                hero=HeroStatus(
                    health_ratio=0.75,
                    mana_ratio=0.5,
                    health_current=750,
                    health_max=1000,
                    mana_current=250,
                    mana_max=500,
                    confidence=0.9,
                ),
            ),
            Action(ActionType.MOVE_CAMERA, {"dx": 0, "dy": 0}),
            "frame_000000.png",
        ),
        observation_record(
            1,
            GameState(
                timestamp=11.0,
                health_ratio=0.25,
                mana_ratio=0.2,
                hero=HeroStatus(
                    health_ratio=0.25,
                    mana_ratio=0.2,
                    health_current=250,
                    health_max=1000,
                    mana_current=100,
                    mana_max=500,
                    confidence=0.8,
                ),
            ),
            Action(ActionType.RETREAT, {"reason": "low_health"}),
            "frame_000001.png",
        ),
    ]

    for record in records:
        add_observation_to_stats(stats, record)

    out_dir = tmp_path / "observations"
    out_dir.mkdir()
    manifest = write_observation_manifest(
        out_dir,
        config_path=Path("config.local.json"),
        observations_path=out_dir / "observations.jsonl",
        screenshot_dir=out_dir / "screenshots",
        seconds=2,
        fps=1,
        wait_for_window=True,
        wait_for_game=True,
        wait_timeout=30,
        min_bar_ratio=0.03,
        stable_frames_required=3,
        stats=stats,
    )

    assert manifest["format"] == OBSERVATION_SESSION_FORMAT
    assert manifest["summary"]["frame_count"] == 2
    assert manifest["summary"]["first_timestamp"] == 10.0
    assert manifest["summary"]["last_timestamp"] == 11.0
    assert manifest["summary"]["action_counts"] == {"MOVE_CAMERA": 1, "RETREAT": 1}
    assert manifest["summary"]["health_ratio"]["min"] == 0.25
    assert manifest["summary"]["health_ratio"]["max"] == 0.75
    assert manifest["summary"]["health_current"]["min"] == 250.0
    assert manifest["summary"]["health_current"]["max"] == 750.0
    assert manifest["summary"]["health_max"]["mean"] == 1000.0
    assert manifest["summary"]["mana_current"]["mean"] == 175.0
    assert manifest["summary"]["mana_max"]["mean"] == 500.0
    assert manifest["summary"]["hero_confidence"]["mean"] == 0.8500000000000001


def test_write_observation_manifest_writes_relative_session_metadata(tmp_path: Path) -> None:
    out_dir = tmp_path / "observations"
    screenshot_dir = out_dir / "screenshots"
    out_dir.mkdir()
    screenshot_dir.mkdir()
    stats = new_observation_stats()

    manifest = write_observation_manifest(
        out_dir,
        config_path=Path("config.local.json"),
        observations_path=out_dir / "observations.jsonl",
        screenshot_dir=screenshot_dir,
        seconds=300,
        fps=1,
        wait_for_window=True,
        wait_for_game=True,
        wait_timeout=None,
        min_bar_ratio=0.03,
        stable_frames_required=3,
        stats=stats,
        events_path=out_dir / "events.jsonl",
    )

    written = json.loads((out_dir / "manifest.json").read_text(encoding="utf-8"))
    assert written == manifest
    assert written["observations"] == "observations.jsonl"
    assert written["screenshots_dir"] == "screenshots"
    assert written["events"] == "events.jsonl"
    assert written["requested"]["wait_for_window"] is True
    assert written["hud_gate"] == {"min_bar_ratio": 0.03, "stable_frames_required": 3}
