from __future__ import annotations

import argparse
import json
import time
from pathlib import Path
from typing import Any

from vision_ai.config import load_config as load_typed_config
from vision_ai.events import JsonlEventLogger, to_jsonable
from vision_ai.perception import Perception
from vision_ai.screen_capture import ScreenCapture
from vision_ai.strategy import Strategy
from vision_ai.types import Action, GameState

OBSERVATION_SESSION_FORMAT = "observation_session_v1"


def load_config(path: Path) -> dict[str, Any]:
    return load_typed_config(path).to_runtime_dict()


def observation_record(index: int, state: GameState, action: Action, screenshot_name: str) -> dict[str, Any]:
    return {
        "index": index,
        "timestamp": state.timestamp,
        "screenshot": screenshot_name,
        "state": to_jsonable(state),
        "suggested_action": to_jsonable(action),
    }


def new_observation_stats() -> dict[str, Any]:
    return {
        "frame_count": 0,
        "first_timestamp": None,
        "last_timestamp": None,
        "action_counts": {},
        "hero_confidence": {"count": 0, "min": None, "max": None, "sum": 0.0},
        "health_ratio": {"count": 0, "min": None, "max": None, "sum": 0.0},
        "mana_ratio": {"count": 0, "min": None, "max": None, "sum": 0.0},
        "health_current": {"count": 0, "min": None, "max": None, "sum": 0.0},
        "health_max": {"count": 0, "min": None, "max": None, "sum": 0.0},
        "mana_current": {"count": 0, "min": None, "max": None, "sum": 0.0},
        "mana_max": {"count": 0, "min": None, "max": None, "sum": 0.0},
    }


def _add_metric(stats: dict[str, Any], name: str, value: float | None) -> None:
    if value is None:
        return
    metric = stats[name]
    metric["count"] += 1
    metric["sum"] += float(value)
    metric["min"] = float(value) if metric["min"] is None else min(metric["min"], float(value))
    metric["max"] = float(value) if metric["max"] is None else max(metric["max"], float(value))


def add_observation_to_stats(stats: dict[str, Any], record: dict[str, Any]) -> None:
    stats["frame_count"] += 1
    timestamp = record.get("timestamp")
    if isinstance(timestamp, (int, float)):
        stats["first_timestamp"] = (
            timestamp if stats["first_timestamp"] is None else min(stats["first_timestamp"], timestamp)
        )
        stats["last_timestamp"] = (
            timestamp if stats["last_timestamp"] is None else max(stats["last_timestamp"], timestamp)
        )

    action = record.get("suggested_action")
    if isinstance(action, dict):
        kind = str(action.get("kind", "UNKNOWN"))
        stats["action_counts"][kind] = stats["action_counts"].get(kind, 0) + 1

    state = record.get("state")
    if not isinstance(state, dict):
        return
    hero = state.get("hero")
    hero_confidence = hero.get("confidence") if isinstance(hero, dict) else None
    _add_metric(stats, "hero_confidence", _float_or_none(hero_confidence))
    _add_metric(stats, "health_ratio", _float_or_none(state.get("health_ratio")))
    _add_metric(stats, "mana_ratio", _float_or_none(state.get("mana_ratio")))
    if isinstance(hero, dict):
        _add_metric(stats, "health_current", _float_or_none(hero.get("health_current")))
        _add_metric(stats, "health_max", _float_or_none(hero.get("health_max")))
        _add_metric(stats, "mana_current", _float_or_none(hero.get("mana_current")))
        _add_metric(stats, "mana_max", _float_or_none(hero.get("mana_max")))


def _float_or_none(value: Any) -> float | None:
    if isinstance(value, (int, float)):
        return float(value)
    return None


def finalized_stats(stats: dict[str, Any]) -> dict[str, Any]:
    result = dict(stats)
    for name in (
        "hero_confidence",
        "health_ratio",
        "mana_ratio",
        "health_current",
        "health_max",
        "mana_current",
        "mana_max",
    ):
        metric = dict(stats[name])
        count = metric["count"]
        metric["mean"] = None if count == 0 else metric["sum"] / count
        del metric["sum"]
        result[name] = metric
    return result


def write_observation_manifest(
    out_dir: Path,
    *,
    config_path: Path,
    observations_path: Path,
    screenshot_dir: Path,
    seconds: float,
    fps: float,
    wait_for_window: bool,
    wait_for_game: bool,
    wait_timeout: float | None,
    min_bar_ratio: float,
    stable_frames_required: int,
    stats: dict[str, Any],
    events_path: Path | None = None,
) -> dict[str, Any]:
    manifest = {
        "format": OBSERVATION_SESSION_FORMAT,
        "source_config": str(config_path),
        "observations": observations_path.relative_to(out_dir).as_posix(),
        "screenshots_dir": screenshot_dir.relative_to(out_dir).as_posix(),
        "events": None if events_path is None else events_path.relative_to(out_dir).as_posix(),
        "requested": {
            "seconds": seconds,
            "fps": fps,
            "wait_for_window": wait_for_window,
            "wait_for_game": wait_for_game,
            "wait_timeout": wait_timeout,
        },
        "hud_gate": {
            "min_bar_ratio": min_bar_ratio,
            "stable_frames_required": stable_frames_required,
        },
        "summary": finalized_stats(stats),
    }
    manifest_path = out_dir / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description="Record Dota 2 visual observations without sending input.")
    parser.add_argument("--config", type=Path, default=Path("config.local.json"))
    parser.add_argument("--out", type=Path, default=Path("observations"))
    parser.add_argument("--seconds", type=float, default=300)
    parser.add_argument("--fps", type=float, default=1)
    parser.add_argument("--no-wait", action="store_true", help="Do not wait for Dota 2 window or in-game HUD.")
    parser.add_argument("--wait-timeout", type=float, default=None)
    parser.add_argument("--no-events", action="store_true", help="Do not write events.jsonl beside observations.jsonl.")
    args = parser.parse_args()

    config = load_config(args.config)
    capture = ScreenCapture(config["capture"])
    perception = Perception(config["perception"])
    strategy = Strategy(config["strategy"])

    args.out.mkdir(parents=True, exist_ok=True)
    screenshot_dir = args.out / "screenshots"
    screenshot_dir.mkdir(parents=True, exist_ok=True)
    jsonl_path = args.out / "observations.jsonl"
    events_path = args.out / "events.jsonl"

    safety = config.get("safety", {})
    wait_for_window = bool(safety.get("wait_for_dota_window", True)) and not args.no_wait
    wait_for_game = bool(safety.get("wait_for_game_started", True)) and not args.no_wait
    min_bar_ratio = float(safety.get("game_started_min_bar_ratio", 0.03))
    stable_frames_required = max(1, int(safety.get("game_started_stable_frames", 3)))
    stable_hud_frames = 0
    wait_started_at = time.monotonic()

    interval = 1.0 / max(args.fps, 0.1)
    end_at = time.monotonic() + max(args.seconds, 0)
    index = 0
    stats = new_observation_stats()

    event_logger = JsonlEventLogger(events_path, enabled=not args.no_events)
    with jsonl_path.open("w", encoding="utf-8") as f, event_logger:
        event_logger.write(
            "recording_started",
            {
                "config": str(args.config),
                "out": str(args.out),
                "seconds": args.seconds,
                "fps": args.fps,
                "wait_for_window": wait_for_window,
                "wait_for_game": wait_for_game,
            },
        )
        while time.monotonic() < end_at:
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
                print(
                    "waiting for in-game HUD "
                    f"health={state.health_ratio} "
                    f"mana={state.mana_ratio} "
                    f"stable={stable_hud_frames}/{stable_frames_required}"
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
            screenshot_name = f"frame_{index:06d}.png"
            frame.save(screenshot_dir / screenshot_name)
            record = observation_record(index, state, action, screenshot_name)
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
            f.flush()
            add_observation_to_stats(stats, record)
            event_logger.write(
                "observation_recorded",
                {
                    "index": index,
                    "screenshot": screenshot_name,
                    "health_ratio": state.health_ratio,
                    "mana_ratio": state.mana_ratio,
                    "health_current": state.hero.health_current if state.hero else None,
                    "health_max": state.hero.health_max if state.hero else None,
                    "mana_current": state.hero.mana_current if state.hero else None,
                    "mana_max": state.hero.mana_max if state.hero else None,
                    "hero_confidence": state.hero.confidence if state.hero else 0.0,
                    "action": action.kind,
                },
            )

            print(
                f"recorded {index} "
                f"health={state.health_ratio} "
                f"mana={state.mana_ratio} "
                f"hero_conf={state.hero.confidence if state.hero else 0.0} "
                f"action={action.kind.value}"
            )
            index += 1

            elapsed = time.monotonic() - started
            if elapsed < interval:
                time.sleep(interval - elapsed)
        events_for_manifest = None if args.no_events else events_path
        manifest = write_observation_manifest(
            args.out,
            config_path=args.config,
            observations_path=jsonl_path,
            screenshot_dir=screenshot_dir,
            seconds=args.seconds,
            fps=args.fps,
            wait_for_window=wait_for_window,
            wait_for_game=wait_for_game,
            wait_timeout=args.wait_timeout,
            min_bar_ratio=min_bar_ratio,
            stable_frames_required=stable_frames_required,
            stats=stats,
            events_path=events_for_manifest,
        )
        event_logger.write(
            "recording_completed",
            {
                "frame_count": index,
                "observations_path": str(jsonl_path),
                "manifest_path": str(args.out / "manifest.json"),
                "action_counts": manifest["summary"]["action_counts"],
            },
        )

    print(f"wrote {jsonl_path}")
    print(f"wrote screenshots to {screenshot_dir}")
    print(f"wrote {args.out / 'manifest.json'}")


if __name__ == "__main__":
    main()
