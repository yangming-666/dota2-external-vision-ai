from __future__ import annotations

import argparse
import time
from pathlib import Path

from vision_ai.config import load_config as load_typed_config
from vision_ai.events import JsonlEventLogger
from vision_ai.input_controller import create_controller
from vision_ai.perception import Perception
from vision_ai.screen_capture import ScreenCapture
from vision_ai.strategy import Strategy


def load_config(path: Path) -> dict:
    return load_typed_config(path).to_runtime_dict()


def main() -> None:
    parser = argparse.ArgumentParser(description="External vision-only Dota 2 AI technical prototype.")
    parser.add_argument("--config", type=Path, default=Path("config.example.json"))
    parser.add_argument("--frames", type=int, default=0, help="Stop after N frames. 0 means run forever.")
    parser.add_argument("--verbose", action="store_true", help="Print estimated state before each action.")
    parser.add_argument("--no-wait", action="store_true", help="Do not wait for Dota 2 window or in-game HUD.")
    parser.add_argument("--wait-timeout", type=float, default=None, help="Maximum seconds to wait for window/HUD.")
    parser.add_argument("--events", type=Path, default=None, help="Optional JSONL event log path.")
    args = parser.parse_args()

    config = load_config(args.config)
    capture = ScreenCapture(config["capture"])
    perception = Perception(config["perception"])
    strategy = Strategy(config["strategy"])
    controller = create_controller(config["input"], config["safety"])

    fps = max(float(config["capture"].get("fps", 5)), 1.0)
    delay = 1.0 / fps
    frame_count = 0
    safety = config.get("safety", {})
    wait_for_window = bool(safety.get("wait_for_dota_window", True)) and not args.no_wait
    wait_for_game = bool(safety.get("wait_for_game_started", True)) and not args.no_wait
    min_bar_ratio = float(safety.get("game_started_min_bar_ratio", 0.03))
    stable_frames_required = max(1, int(safety.get("game_started_stable_frames", 3)))
    stable_hud_frames = 0
    wait_started_at = time.monotonic()
    logging = config.get("logging", {})
    event_path = args.events
    if event_path is None and bool(logging.get("enabled", False)):
        event_path = Path(str(logging.get("events_path", "events/events.jsonl")))
    event_logger = JsonlEventLogger(event_path, enabled=event_path is not None)

    try:
        event_logger.write(
            "run_started",
            {
                "config": str(args.config),
                "frames": args.frames,
                "wait_for_window": wait_for_window,
                "wait_for_game": wait_for_game,
                "input_backend": config["input"].get("backend"),
            },
        )
        while args.frames <= 0 or frame_count < args.frames:
            started = time.monotonic()
            frame = capture.grab(wait=wait_for_window, wait_timeout=args.wait_timeout)
            state = perception.estimate(frame)
            if wait_for_game and perception.is_game_started(state, min_bar_ratio):
                stable_hud_frames += 1
            elif wait_for_game:
                stable_hud_frames = 0

            if wait_for_game and stable_hud_frames < stable_frames_required:
                if args.wait_timeout is not None and time.monotonic() - wait_started_at >= args.wait_timeout:
                    raise TimeoutError("Dota 2 window was found, but in-game HUD was not detected.")
                if args.verbose:
                    print(
                        "waiting for in-game HUD "
                        f"health={state.health_ratio} "
                        f"mana={state.mana_ratio} "
                        f"stable={stable_hud_frames}/{stable_frames_required} "
                        f"notes={list(state.notes)}"
                    )
                event_logger.write(
                    "waiting_for_in_game_hud",
                    {
                        "health_ratio": state.health_ratio,
                        "mana_ratio": state.mana_ratio,
                        "stable_hud_frames": stable_hud_frames,
                        "stable_frames_required": stable_frames_required,
                        "notes": state.notes,
                    },
                )
                time.sleep(float(config["capture"].get("wait_interval_seconds", 2.0)))
                continue

            action = strategy.decide(state)
            if args.verbose:
                hero_confidence = state.hero.confidence if state.hero else 0.0
                hud_confidence = state.hud.confidence if state.hud else 0.0
                print(
                    "state "
                    f"health={state.health_ratio} "
                    f"mana={state.mana_ratio} "
                    f"hero_conf={hero_confidence} "
                    f"hud_conf={hud_confidence} "
                    f"enemies={len(state.visible_enemies)} "
                    f"notes={list(state.notes)}"
                )
            controller.perform(action)
            event_logger.write(
                "action_performed",
                {
                    "frame": frame_count,
                    "health_ratio": state.health_ratio,
                    "mana_ratio": state.mana_ratio,
                    "hero_confidence": state.hero.confidence if state.hero else 0.0,
                    "hud_confidence": state.hud.confidence if state.hud else 0.0,
                    "visible_enemy_count": len(state.visible_enemies),
                    "action": action,
                },
            )
            frame_count += 1

            elapsed = time.monotonic() - started
            if elapsed < delay:
                time.sleep(delay - elapsed)
    finally:
        event_logger.write("run_completed", {"frame_count": frame_count})
        event_logger.close()
        controller.close()


if __name__ == "__main__":
    main()
