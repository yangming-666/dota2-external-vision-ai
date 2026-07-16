from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.check_recording_readiness import (  # noqa: E402
    classify_phase_hint,
    hud_stability,
    readiness_report,
    write_debug_artifacts,
)
from vision_ai.types import GameState, HeroStatus  # noqa: E402
from vision_ai.window_utils import MonitorInfo, WindowInfo  # noqa: E402


def state(health: float, mana: float, confidence: float = 0.95) -> GameState:
    return GameState(
        timestamp=1.0,
        health_ratio=health,
        mana_ratio=mana,
        hero=HeroStatus(health_ratio=health, mana_ratio=mana, confidence=confidence),
    )


def config() -> dict:
    return {
        "capture": {"window_title": "Dota 2"},
        "perception": {
            "rois": {
                "health_bar": [10, 20, 30, 8],
                "mana_bar": [10, 32, 30, 8],
                "center_play_area": [0, 0, 80, 40],
                "minimap": [0, 40, 20, 20],
            }
        },
        "safety": {"game_started_min_bar_ratio": 0.03, "game_started_stable_frames": 3},
    }


def test_hud_stability_requires_consecutive_valid_samples() -> None:
    summary = hud_stability(
        [state(0.5, 0.4), state(0.01, 0.4), state(0.5, 0.4), state(0.5, 0.4)],
        min_bar_ratio=0.03,
        stable_frames_required=3,
    )

    assert summary["detected"] is False
    assert summary["stable_frames"] == 2
    assert summary["max_stable_frames"] == 2


def test_readiness_waits_when_window_is_missing() -> None:
    report = readiness_report(
        config_path=Path("config.local.json"),
        config=config(),
        window=None,
        states=[],
        record_seconds=300,
        record_fps=1,
    )

    assert report["format"] == "recording_readiness_v1"
    assert report["ready"] is False
    assert report["status"] == "waiting_for_dota_window"
    assert report["phase_hint"]["phase"] == "window_missing"
    assert report["next_command"] is None
    assert report["safe_to_execute"] is False


def test_readiness_waits_when_hud_is_not_stable() -> None:
    report = readiness_report(
        config_path=Path("config.local.json"),
        config=config(),
        window=WindowInfo(1, "Dota 2", 0, 0, 1920, 1080),
        states=[state(0.01, 0.4), state(0.5, 0.01), state(0.5, 0.4)],
        record_seconds=300,
        record_fps=1,
    )

    assert report["ready"] is False
    assert report["status"] == "waiting_for_in_game_hud"
    assert report["hud"]["detected"] is False
    assert report["phase_hint"]["phase"] == "hud_not_detected"


def test_readiness_returns_recording_command_when_ready() -> None:
    report = readiness_report(
        config_path=Path("config.local.json"),
        config=config(),
        window=WindowInfo(1, "Dota 2", 100, 200, 1920, 1080),
        states=[state(0.5, 0.4), state(0.5, 0.4), state(0.5, 0.4)],
        record_seconds=60,
        record_fps=2,
    )

    assert report["ready"] is True
    assert report["status"] == "ready"
    assert report["phase_hint"]["phase"] == "in_game_hud"
    assert report["hud"]["stable_frames"] == 3
    assert (
        report["next_command"]
        == "python record_observations.py --config config.local.json --out observations --seconds 60 --fps 2"
    )
    assert report["safe_to_execute"] is True


def test_readiness_reports_window_monitor_on_secondary_display() -> None:
    report = readiness_report(
        config_path=Path("config.local.json"),
        config=config(),
        window=WindowInfo(1, "Dota 2", -1900, 50, 1800, 1000),
        states=[state(0.5, 0.4), state(0.5, 0.4), state(0.5, 0.4)],
        record_seconds=60,
        record_fps=2,
        monitor_inventory=[
            MonitorInfo(index=1, left=0, top=0, width=1920, height=1080, primary=True),
            MonitorInfo(index=2, left=-1920, top=0, width=1920, height=1080, primary=False),
        ],
    )

    assert report["display"]["monitor_count"] == 2
    assert report["display"]["window_monitor"]["index"] == 2
    assert report["display"]["window_monitor"]["left"] == -1920
    assert report["display"]["window_spans_multiple_monitors"] is False


def test_readiness_reports_window_spanning_multiple_displays() -> None:
    report = readiness_report(
        config_path=Path("config.local.json"),
        config=config(),
        window=WindowInfo(1, "Dota 2", -100, 0, 300, 500),
        states=[state(0.5, 0.4), state(0.5, 0.4), state(0.5, 0.4)],
        record_seconds=60,
        record_fps=2,
        monitor_inventory=[
            MonitorInfo(index=1, left=0, top=0, width=1920, height=1080, primary=True),
            MonitorInfo(index=2, left=-1920, top=0, width=1920, height=1080, primary=False),
        ],
    )

    assert report["display"]["window_monitor"]["index"] == 1
    assert report["display"]["window_spans_multiple_monitors"] is True


def test_write_debug_artifacts_saves_frame_preview_and_bar_crops(tmp_path: Path) -> None:
    frame = Image.new("RGB", (100, 80), "black")

    debug = write_debug_artifacts(
        tmp_path / "debug",
        frame=frame,
        config=config(),
        state=state(0.0, 0.0, 0.25),
    )

    assert Path(debug["frame"]).is_file()
    assert Path(debug["preview"]).is_file()
    assert Path(debug["crops"]["health_bar"]["path"]).is_file()
    assert Path(debug["crops"]["mana_bar"]["path"]).is_file()
    assert debug["crops"]["health_bar"]["within_frame"] is True
    assert debug["crops"]["health_bar"]["crop_size"] == [30, 8]
    assert debug["crops"]["health_bar"]["matched_column_ratio"] == 0.0
    assert debug["auto_detected_bars"]["health_bar"] is None
    assert debug["frame_size"] == [100, 80]
    assert debug["latest_state"]["health_ratio"] == 0.0


def test_classify_phase_hint_identifies_dark_hud_rois_as_non_game_screen() -> None:
    hint = classify_phase_hint(
        window=WindowInfo(1, "Dota 2", 0, 0, 1920, 1080),
        stability={"detected": False},
        debug={
            "crops": {
                "health_bar": {"within_frame": True, "non_dark_ratio": 0.0, "matched_column_ratio": 0.0},
                "mana_bar": {"within_frame": True, "non_dark_ratio": 0.0, "matched_column_ratio": 0.0},
            }
        },
    )

    assert hint["phase"] == "non_game_hud_screen"
    assert hint["confidence"] >= 0.8


def test_classify_phase_hint_identifies_no_auto_bars_as_non_game_screen() -> None:
    hint = classify_phase_hint(
        window=WindowInfo(1, "Dota 2", 0, 0, 3840, 2160),
        stability={"detected": False},
        debug={
            "crops": {
                "health_bar": {"within_frame": True, "non_dark_ratio": 0.19, "matched_column_ratio": 0.0},
                "mana_bar": {"within_frame": True, "non_dark_ratio": 0.06, "matched_column_ratio": 0.0},
            },
            "auto_detected_bars": {"health_bar": None, "mana_bar": None},
        },
    )

    assert hint["phase"] == "non_game_hud_screen"
    assert "in-game HUD" in hint["next_action"]


def test_classify_phase_hint_identifies_out_of_frame_roi() -> None:
    hint = classify_phase_hint(
        window=WindowInfo(1, "Dota 2", 0, 0, 1920, 1080),
        stability={"detected": False},
        debug={
            "crops": {
                "health_bar": {"within_frame": False, "non_dark_ratio": 1.0, "matched_column_ratio": 0.0},
                "mana_bar": {"within_frame": True, "non_dark_ratio": 1.0, "matched_column_ratio": 0.0},
            }
        },
    )

    assert hint["phase"] == "roi_out_of_frame"
    assert "calibration" in hint["next_action"].lower()


def test_debug_auto_detects_bars_for_recalibration_hint(tmp_path: Path) -> None:
    frame = Image.new("RGB", (1000, 600), "black")
    draw = ImageDraw.Draw(frame)
    draw.rectangle((250, 470, 760, 490), fill=(50, 210, 45))
    draw.rectangle((250, 505, 760, 525), fill=(45, 110, 220))

    debug = write_debug_artifacts(
        tmp_path / "debug",
        frame=frame,
        config=config(),
        state=state(0.0, 0.0, 0.25),
    )
    hint = classify_phase_hint(
        window=WindowInfo(1, "Dota 2", 0, 0, 1000, 600),
        stability={"detected": False},
        debug=debug,
    )

    assert debug["auto_detected_bars"]["health_bar"] is not None
    assert debug["auto_detected_bars"]["mana_bar"] is not None
    assert hint["phase"] == "roi_mismatch_recalibration_available"
