from __future__ import annotations

import argparse
import json
import time
from pathlib import Path
from typing import Any

from vision_ai.hud_layout import detect_hud_rois, draw_preview
from vision_ai.perception import Perception
from vision_ai.screen_capture import ScreenCapture


def load_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def save_json(path: Path, data: dict[str, Any]) -> None:
    with path.open("w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.write("\n")


def main() -> None:
    parser = argparse.ArgumentParser(description="Create config.local.json from the Dota 2 window.")
    parser.add_argument("--base", type=Path, default=Path("config.example.json"))
    parser.add_argument("--out", type=Path, default=Path("config.local.json"))
    parser.add_argument("--preview", type=Path, default=Path("calibration_preview.png"))
    parser.add_argument("--screenshot", type=Path, default=Path("calibration_screenshot.png"))
    parser.add_argument("--monitor", type=int, default=None, help="Override capture.monitor from base config.")
    parser.add_argument("--no-wait", action="store_true", help="Do not wait for Dota 2 window or in-game HUD.")
    parser.add_argument("--wait-timeout", type=float, default=None, help="Maximum seconds to wait for window/HUD.")
    args = parser.parse_args()

    config = load_json(args.base)
    if args.monitor is not None:
        config["capture"]["monitor"] = args.monitor

    capture_config = dict(config["capture"])
    capture_config["resize_width"] = None
    capture = ScreenCapture(capture_config)
    wait_started_at = time.monotonic()
    stable_frames_required = max(1, int(config.get("safety", {}).get("game_started_stable_frames", 3)))
    stable_hud_frames = 0

    while True:
        frame = capture.grab(wait=not args.no_wait, wait_timeout=args.wait_timeout)
        width, height = frame.size
        rois = detect_hud_rois(frame)
        config["capture"]["resize_width"] = width
        config["perception"]["rois"] = rois
        config["input"]["backend"] = "dry_run"

        perception = Perception(config["perception"])
        state = perception.estimate(frame)
        min_bar_ratio = float(config.get("safety", {}).get("game_started_min_bar_ratio", 0.03))
        if args.no_wait:
            break
        if perception.is_game_started(state, min_bar_ratio):
            stable_hud_frames += 1
        else:
            stable_hud_frames = 0
        if stable_hud_frames >= stable_frames_required:
            break
        if args.wait_timeout is not None and time.monotonic() - wait_started_at >= args.wait_timeout:
            raise TimeoutError("Dota 2 window was found, but in-game HUD was not detected.")
        print(
            "waiting for in-game HUD "
            f"health={state.health_ratio} "
            f"mana={state.mana_ratio} "
            f"stable={stable_hud_frames}/{stable_frames_required}"
        )
        time.sleep(float(config["capture"].get("wait_interval_seconds", 2.0)))

    frame.save(args.screenshot)
    draw_preview(frame, rois, args.preview)
    save_json(args.out, config)

    print(f"wrote {args.out}")
    print(f"wrote {args.preview}")
    print(f"wrote {args.screenshot}")
    print(f"screen={width}x{height}")
    print(f"health_ratio={state.health_ratio}")
    print(f"mana_ratio={state.mana_ratio}")
    print(f"enemy_candidates={len(state.visible_enemies)}")
    print(f"health_bar={rois['health_bar']}")
    print(f"mana_bar={rois['mana_bar']}")


if __name__ == "__main__":
    main()
