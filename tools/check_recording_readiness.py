from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Any

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from vision_ai.config import load_config
from vision_ai.hud_layout import detect_color_bar, draw_preview
from vision_ai.perception import Perception
from vision_ai.screen_capture import ScreenCapture
from vision_ai.types import GameState
from vision_ai.window_utils import (
    MonitorInfo,
    WindowInfo,
    find_window_by_title,
    list_display_monitors,
    select_monitor_for_window,
)

READINESS_FORMAT = "recording_readiness_v1"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Check whether Dota 2 is ready for read-only observation recording.")
    parser.add_argument("--config", type=Path, default=Path("config.local.json"))
    parser.add_argument("--out", type=Path, default=None, help="Optional JSON report path.")
    parser.add_argument("--frames", type=int, default=3, help="HUD samples to inspect.")
    parser.add_argument("--interval", type=float, default=0.2, help="Seconds between HUD samples.")
    parser.add_argument("--record-seconds", type=float, default=300)
    parser.add_argument("--record-fps", type=float, default=1)
    parser.add_argument(
        "--debug-dir", type=Path, default=None, help="Optional directory for screenshot, ROI crops, and preview."
    )
    return parser.parse_args()


def state_summary(state: GameState) -> dict[str, Any]:
    return {
        "timestamp": state.timestamp,
        "health_ratio": state.health_ratio,
        "mana_ratio": state.mana_ratio,
        "hero_confidence": state.hero.confidence if state.hero else 0.0,
        "notes": list(state.notes),
    }


def hud_stability(states: list[GameState], min_bar_ratio: float, stable_frames_required: int) -> dict[str, Any]:
    stable = 0
    max_stable = 0
    for state in states:
        if state.health_ratio is not None and state.mana_ratio is not None:
            if state.health_ratio >= min_bar_ratio and state.mana_ratio >= min_bar_ratio:
                stable += 1
                max_stable = max(max_stable, stable)
                continue
        stable = 0
    return {
        "stable_frames": stable,
        "max_stable_frames": max_stable,
        "stable_frames_required": stable_frames_required,
        "min_bar_ratio": min_bar_ratio,
        "detected": max_stable >= stable_frames_required,
    }


def recording_command(config_path: Path, seconds: float, fps: float) -> str:
    return (
        "python record_observations.py "
        f"--config {config_path.as_posix()} "
        "--out observations "
        f"--seconds {seconds:g} "
        f"--fps {fps:g}"
    )


def crop_rect(image: Image.Image, rect: list[int]) -> Image.Image:
    x, y, w, h = [int(value) for value in rect]
    return image.crop((x, y, x + max(1, w), y + max(1, h)))


def roi_within_frame(frame: Image.Image, rect: list[int]) -> bool:
    x, y, w, h = [int(value) for value in rect]
    return x >= 0 and y >= 0 and w > 0 and h > 0 and x + w <= frame.width and y + h <= frame.height


def roi_color_diagnostics(crop: Image.Image, threshold: list[int], dominant: int) -> dict[str, Any]:
    rgb = crop.convert("RGB")
    total = max(1, rgb.width * rgb.height)
    sums = [0, 0, 0]
    non_dark = 0
    threshold_hits = 0
    matched_columns = 0
    for x in range(rgb.width):
        column_hits = 0
        for y in range(rgb.height):
            r, g, b = rgb.getpixel((x, y))
            values = (r, g, b)
            sums[0] += r
            sums[1] += g
            sums[2] += b
            if max(values) >= 35:
                non_dark += 1
            if r >= threshold[0] and g >= threshold[1] and b >= threshold[2] and values[dominant] == max(values):
                threshold_hits += 1
                column_hits += 1
        if column_hits >= max(1, int(rgb.height * 0.15)):
            matched_columns += 1
    return {
        "crop_size": [rgb.width, rgb.height],
        "mean_rgb": [round(value / total, 2) for value in sums],
        "non_dark_ratio": non_dark / total,
        "threshold_pixel_ratio": threshold_hits / total,
        "matched_column_ratio": matched_columns / max(1, rgb.width),
        "threshold": threshold,
        "dominant_channel": dominant,
    }


def roi_debug_entry(
    frame: Image.Image, rect: list[int], crop_path: Path, threshold: list[int], dominant: int
) -> dict[str, Any]:
    crop = crop_rect(frame, rect)
    crop.save(crop_path)
    diagnostics = roi_color_diagnostics(crop, threshold, dominant)
    diagnostics.update(
        {
            "path": crop_path.as_posix(),
            "roi": [int(value) for value in rect],
            "within_frame": roi_within_frame(frame, rect),
        }
    )
    return diagnostics


def write_debug_artifacts(
    debug_dir: Path,
    *,
    frame: Image.Image,
    config: dict[str, Any],
    state: GameState,
) -> dict[str, Any]:
    debug_dir.mkdir(parents=True, exist_ok=True)
    screenshot_path = debug_dir / "latest_frame.png"
    preview_path = debug_dir / "hud_preview.png"
    frame.save(screenshot_path)

    rois = config.get("perception", {}).get("rois", {})
    if isinstance(rois, dict):
        draw_preview(frame, {str(key): value for key, value in rois.items() if isinstance(value, list)}, preview_path)

    auto_detected_bars = {
        "health_bar": detect_color_bar(frame, "health"),
        "mana_bar": detect_color_bar(frame, "mana"),
    }
    crops: dict[str, Any] = {}
    threshold = config.get("perception", {}).get("health_green_threshold", [70, 90, 70])
    if not isinstance(threshold, list) or len(threshold) != 3:
        threshold = [70, 90, 70]
    for name, dominant in (("health_bar", 1), ("mana_bar", 2)):
        raw = rois.get(name) if isinstance(rois, dict) else None
        if isinstance(raw, list) and len(raw) == 4:
            crop_path = debug_dir / f"{name}.png"
            crops[name] = roi_debug_entry(frame, raw, crop_path, threshold, dominant)

    return {
        "dir": debug_dir.as_posix(),
        "frame": screenshot_path.as_posix(),
        "preview": preview_path.as_posix() if preview_path.exists() else None,
        "crops": crops,
        "auto_detected_bars": auto_detected_bars,
        "frame_size": [frame.width, frame.height],
        "configured_rois": rois,
        "latest_state": state_summary(state),
    }


def readiness_report(
    *,
    config_path: Path,
    config: dict[str, Any],
    window: WindowInfo | None,
    states: list[GameState],
    record_seconds: float,
    record_fps: float,
    debug: dict[str, Any] | None = None,
    monitor_inventory: list[MonitorInfo] | None = None,
) -> dict[str, Any]:
    safety = config.get("safety", {})
    min_bar_ratio = float(safety.get("game_started_min_bar_ratio", 0.03))
    stable_frames_required = max(1, int(safety.get("game_started_stable_frames", 3)))
    stability = hud_stability(states, min_bar_ratio, stable_frames_required)

    if window is None:
        status = "waiting_for_dota_window"
        ready = False
        reason = "Dota 2 window was not found."
    elif not stability["detected"]:
        status = "waiting_for_in_game_hud"
        ready = False
        reason = "Dota 2 window exists, but stable in-game HUD health/mana bars were not detected."
    else:
        status = "ready"
        ready = True
        reason = "Dota 2 window and stable in-game HUD were detected."

    phase_hint = classify_phase_hint(window=window, stability=stability, debug=debug)
    monitors = monitor_inventory if monitor_inventory is not None else list_display_monitors()
    window_monitor = select_monitor_for_window(window, monitors) if window is not None else None

    return {
        "format": READINESS_FORMAT,
        "ready": ready,
        "status": status,
        "reason": reason,
        "phase_hint": phase_hint,
        "source_config": config_path.as_posix(),
        "window": None
        if window is None
        else {
            "title": window.title,
            "left": window.left,
            "top": window.top,
            "width": window.width,
            "height": window.height,
        },
        "display": {
            "monitor_count": len(monitors),
            "monitors": [monitor_summary(monitor) for monitor in monitors],
            "window_monitor": monitor_summary(window_monitor) if window_monitor is not None else None,
            "window_spans_multiple_monitors": window_spans_multiple_monitors(window, monitors)
            if window is not None
            else False,
        },
        "hud": stability,
        "samples": [state_summary(state) for state in states],
        "debug": debug,
        "next_command": recording_command(config_path, record_seconds, record_fps) if ready else None,
        "safe_to_execute": ready,
        "safety_boundary": [
            "screen_capture_only",
            "no_process_memory_read",
            "no_packet_or_realtime_game_data",
            "no_input_sent",
        ],
    }


def monitor_summary(monitor: MonitorInfo) -> dict[str, Any]:
    return {
        "index": monitor.index,
        "left": monitor.left,
        "top": monitor.top,
        "width": monitor.width,
        "height": monitor.height,
        "primary": monitor.primary,
    }


def window_spans_multiple_monitors(window: WindowInfo, monitors: list[MonitorInfo]) -> bool:
    hits = 0
    for monitor in monitors:
        matched = select_monitor_for_window(window, [monitor])
        if matched is not None:
            hits += 1
    return hits > 1


def classify_phase_hint(
    *,
    window: WindowInfo | None,
    stability: dict[str, Any],
    debug: dict[str, Any] | None,
) -> dict[str, Any]:
    if window is None:
        return {
            "phase": "window_missing",
            "confidence": 1.0,
            "reasons": ["Dota 2 window was not found"],
            "next_action": "Open Dota 2 or make the Dota 2 window visible.",
        }

    if stability.get("detected") is True:
        return {
            "phase": "in_game_hud",
            "confidence": 0.95,
            "reasons": ["health and mana bars were stable for the required samples"],
            "next_action": "Run or unlock read-only observation recording.",
        }

    reasons: list[str] = ["Dota 2 window exists but in-game HUD bars are not stable"]
    confidence = 0.65
    phase = "hud_not_detected"
    next_action = "Enter a local practice/replay game and wait until the bottom in-game HUD is visible."

    crops = debug.get("crops") if isinstance(debug, dict) else None
    if isinstance(crops, dict):
        dark_or_empty: list[str] = []
        no_color_match: list[str] = []
        out_of_frame: list[str] = []
        for name in ("health_bar", "mana_bar"):
            entry = crops.get(name)
            if not isinstance(entry, dict):
                continue
            if entry.get("within_frame") is False:
                out_of_frame.append(name)
            if float(entry.get("non_dark_ratio", 0.0)) < 0.05:
                dark_or_empty.append(name)
            if float(entry.get("matched_column_ratio", 0.0)) <= 0.0:
                no_color_match.append(name)
        if out_of_frame:
            phase = "roi_out_of_frame"
            confidence = 0.9
            reasons.append(f"configured ROI is outside the captured frame: {', '.join(out_of_frame)}")
            next_action = "Re-run calibration for the current Dota 2 window resolution."
        elif len(dark_or_empty) == 2:
            phase = "non_game_hud_screen"
            confidence = 0.85
            reasons.append("configured health/mana ROIs are mostly dark")
            next_action = "This usually means the game is still in menu, hero browser, pick screen, loading, or another non-HUD view."
        elif len(no_color_match) == 2 and all(
            not isinstance((debug.get("auto_detected_bars") or {}).get(name), list)
            for name in ("health_bar", "mana_bar")
        ):
            phase = "non_game_hud_screen"
            confidence = 0.8
            reasons.append("health/mana ROIs and automatic scan found no HUD color bars")
            next_action = "Enter a local practice/bot game and wait until the bottom in-game HUD is visible."
        elif len(no_color_match) == 2:
            phase = "hud_color_threshold_mismatch"
            confidence = 0.75
            reasons.append("health/mana ROIs have pixels but no columns match the configured color threshold")
            next_action = "Inspect readiness_debug crops, then recalibrate or adjust HUD color thresholds from samples."

    auto_detected = debug.get("auto_detected_bars") if isinstance(debug, dict) else None
    if (
        phase in {"hud_not_detected", "non_game_hud_screen", "hud_color_threshold_mismatch"}
        and isinstance(auto_detected, dict)
        and isinstance(auto_detected.get("health_bar"), list)
        and isinstance(auto_detected.get("mana_bar"), list)
    ):
        phase = "roi_mismatch_recalibration_available"
        confidence = 0.9
        reasons.append(
            "automatic HUD color scan found health and mana bar candidates outside the configured readiness gate"
        )
        next_action = (
            "Use auto_detected_bars from recording_readiness.json to update config.local.json or re-run calibration."
        )

    return {
        "phase": phase,
        "confidence": confidence,
        "reasons": reasons,
        "next_action": next_action,
    }


def capture_states(
    config: dict[str, Any],
    frames: int,
    interval: float,
) -> tuple[WindowInfo | None, list[GameState], Image.Image | None]:
    title = str(config.get("capture", {}).get("window_title", "Dota 2"))
    window = find_window_by_title(title)
    if window is None:
        return None, [], None

    capture = ScreenCapture(config["capture"])
    perception = Perception(config["perception"])
    states: list[GameState] = []
    last_frame: Image.Image | None = None
    for index in range(max(1, frames)):
        frame: Image.Image = capture.grab(wait=False)
        last_frame = frame
        states.append(perception.estimate(frame))
        if index < frames - 1 and interval > 0:
            time.sleep(interval)
    return window, states, last_frame


def check_recording_readiness(
    config_path: Path,
    *,
    frames: int = 3,
    interval: float = 0.2,
    record_seconds: float = 300,
    record_fps: float = 1,
    debug_dir: Path | None = None,
) -> dict[str, Any]:
    config = load_config(config_path).to_runtime_dict()
    window, states, last_frame = capture_states(config, frames, interval)
    debug = None
    if debug_dir is not None and last_frame is not None and states:
        debug = write_debug_artifacts(debug_dir, frame=last_frame, config=config, state=states[-1])
    return readiness_report(
        config_path=config_path,
        config=config,
        window=window,
        states=states,
        record_seconds=record_seconds,
        record_fps=record_fps,
        debug=debug,
    )


def main() -> None:
    args = parse_args()
    report = check_recording_readiness(
        args.config,
        frames=args.frames,
        interval=args.interval,
        record_seconds=args.record_seconds,
        record_fps=args.record_fps,
        debug_dir=args.debug_dir,
    )
    text = json.dumps(report, ensure_ascii=False, indent=2)
    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text + "\n", encoding="utf-8")
        print(f"wrote {args.out}")
    else:
        print(text)
    raise SystemExit(0 if report["ready"] else 2)


if __name__ == "__main__":
    main()
