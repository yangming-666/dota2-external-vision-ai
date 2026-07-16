from __future__ import annotations

import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.classify_dota_screen_phase import classify_dota_screen_phase


def write_json(path: Path, data: dict) -> Path:
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def readiness(phase: str = "non_game_hud_screen", ready: bool = False) -> dict:
    return {
        "format": "recording_readiness_v1",
        "ready": ready,
        "status": "ready" if ready else "waiting_for_in_game_hud",
        "phase_hint": {"phase": "in_game_hud" if ready else phase},
        "debug": {
            "crops": {
                "health_bar": {"within_frame": True, "non_dark_ratio": 0.0, "matched_column_ratio": 0.0},
                "mana_bar": {"within_frame": True, "non_dark_ratio": 0.0, "matched_column_ratio": 0.0},
            },
            "auto_detected_bars": {"health_bar": None, "mana_bar": None},
        },
    }


def settings_frame(path: Path) -> Path:
    image = Image.new("RGB", (1000, 600), (5, 8, 12))
    draw = ImageDraw.Draw(image)
    draw.rectangle((320, 100, 850, 500), fill=(55, 60, 66))
    draw.rectangle((0, 500, 1000, 600), fill=(4, 6, 10))
    image.save(path)
    return path


def test_classify_dota_screen_phase_identifies_settings_or_menu_overlay(tmp_path: Path) -> None:
    summary = classify_dota_screen_phase(
        write_json(tmp_path / "recording_readiness.json", readiness()),
        settings_frame(tmp_path / "frame.png"),
    )

    assert summary["format"] == "dota_screen_phase_v1"
    assert summary["classification"]["phase"] == "settings_or_menu_overlay"
    assert summary["classification"]["operator_next_action"] == "close_menu_and_enter_local_practice_or_bot_game"


def test_classify_dota_screen_phase_accepts_ready_hud(tmp_path: Path) -> None:
    summary = classify_dota_screen_phase(
        write_json(tmp_path / "recording_readiness.json", readiness(ready=True)),
        settings_frame(tmp_path / "frame.png"),
    )

    assert summary["classification"]["phase"] == "in_game_hud"
    assert summary["classification"]["operator_next_action"] == "record_observations"


def test_classify_dota_screen_phase_reports_window_missing(tmp_path: Path) -> None:
    raw = readiness("window_missing")
    raw["status"] = "waiting_for_dota_window"
    summary = classify_dota_screen_phase(write_json(tmp_path / "recording_readiness.json", raw), None)

    assert summary["classification"]["phase"] == "window_missing"
    assert summary["classification"]["operator_next_action"] == "ensure_dota2_window"
