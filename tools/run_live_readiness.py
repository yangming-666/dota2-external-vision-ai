from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.auto_configure_readiness import auto_configure_readiness
from tools.ensure_dota2_window import ensure_dota2_window

RUN_LIVE_READINESS_FORMAT = "live_readiness_run_v1"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Ensure Dota 2 window, then wait for in-game HUD readiness.")
    parser.add_argument("--config", type=Path, default=Path("config.local.json"))
    parser.add_argument("--window-out", type=Path, default=Path("dota2_window_ensure.json"))
    parser.add_argument("--window-diagnostics", type=Path, default=Path("live_window_diagnostics.json"))
    parser.add_argument("--window-timeout", type=float, default=120)
    parser.add_argument("--window-poll-interval", type=float, default=2)
    parser.add_argument("--stable-window-checks", type=int, default=2)
    parser.add_argument("--launch-window", action="store_true", help="Launch Dota 2 via Steam URI when no window exists.")
    parser.add_argument("--readiness", type=Path, default=Path("recording_readiness.json"))
    parser.add_argument("--history", type=Path, default=Path("recording_readiness_history.jsonl"))
    parser.add_argument("--debug-dir", type=Path, default=Path("readiness_debug"))
    parser.add_argument("--suggested", type=Path, default=Path("config.suggested.json"))
    parser.add_argument("--suggestion-summary", type=Path, default=Path("config_suggestion.json"))
    parser.add_argument("--backup", type=Path, default=Path("config.local.json.bak"))
    parser.add_argument("--apply-summary", type=Path, default=Path("config_apply_summary.json"))
    parser.add_argument("--auto-configure-out", type=Path, default=Path("readiness_auto_configure.json"))
    parser.add_argument("--timeout", type=float, default=0)
    parser.add_argument("--poll-interval", type=float, default=2)
    parser.add_argument("--frames", type=int, default=3)
    parser.add_argument("--sample-interval", type=float, default=0.2)
    parser.add_argument("--record-seconds", type=float, default=300)
    parser.add_argument("--record-fps", type=float, default=1)
    parser.add_argument("--max-reconfigurations", type=int, default=1)
    parser.add_argument("--no-apply", action="store_true")
    parser.add_argument("--execute-recording", action="store_true")
    parser.add_argument("--out", type=Path, default=Path("live_readiness_run.json"))
    return parser.parse_args()


def write_json(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def run_live_readiness(
    *,
    config_path: Path,
    window_out_path: Path = Path("dota2_window_ensure.json"),
    window_diagnostics_path: Path = Path("live_window_diagnostics.json"),
    window_timeout: float = 120,
    window_poll_interval: float = 2,
    stable_window_checks: int = 2,
    launch_window: bool = True,
    readiness_path: Path = Path("recording_readiness.json"),
    history_path: Path = Path("recording_readiness_history.jsonl"),
    debug_dir: Path | None = Path("readiness_debug"),
    suggested_path: Path = Path("config.suggested.json"),
    suggestion_summary_path: Path = Path("config_suggestion.json"),
    backup_path: Path = Path("config.local.json.bak"),
    apply_summary_path: Path = Path("config_apply_summary.json"),
    auto_configure_out_path: Path = Path("readiness_auto_configure.json"),
    timeout_seconds: float = 0,
    poll_interval: float = 2,
    frames: int = 3,
    sample_interval: float = 0.2,
    record_seconds: float = 300,
    record_fps: float = 1,
    max_reconfigurations: int = 1,
    apply: bool = True,
    execute_recording: bool = False,
) -> dict[str, Any]:
    window = ensure_dota2_window(
        config_path=config_path,
        timeout=window_timeout,
        poll_interval=window_poll_interval,
        stable_window_checks=stable_window_checks,
        execute=launch_window,
        diagnostics_out=window_diagnostics_path,
    )
    write_json(window_out_path, window)
    if window.get("valid") is not True or window.get("final_window_found") is not True:
        return {
            "format": RUN_LIVE_READINESS_FORMAT,
            "valid": False,
            "status": "window_not_ready",
            "window": window,
            "auto_configure": None,
        }
    auto = auto_configure_readiness(
        config_path=config_path,
        readiness_path=readiness_path,
        history_path=history_path,
        debug_dir=debug_dir,
        suggested_path=suggested_path,
        suggestion_summary_path=suggestion_summary_path,
        backup_path=backup_path,
        apply_summary_path=apply_summary_path,
        out_path=auto_configure_out_path,
        timeout_seconds=timeout_seconds,
        poll_interval=poll_interval,
        frames=frames,
        sample_interval=sample_interval,
        record_seconds=record_seconds,
        record_fps=record_fps,
        max_reconfigurations=max_reconfigurations,
        apply=apply,
        execute_recording=execute_recording,
    )
    ready = auto.get("status") == "ready"
    return {
        "format": RUN_LIVE_READINESS_FORMAT,
        "valid": ready,
        "status": "ready" if ready else "waiting",
        "window": window,
        "auto_configure": auto,
    }


def main() -> None:
    args = parse_args()
    summary = run_live_readiness(
        config_path=args.config,
        window_out_path=args.window_out,
        window_diagnostics_path=args.window_diagnostics,
        window_timeout=args.window_timeout,
        window_poll_interval=args.window_poll_interval,
        stable_window_checks=args.stable_window_checks,
        launch_window=args.launch_window,
        readiness_path=args.readiness,
        history_path=args.history,
        debug_dir=args.debug_dir,
        suggested_path=args.suggested,
        suggestion_summary_path=args.suggestion_summary,
        backup_path=args.backup,
        apply_summary_path=args.apply_summary,
        auto_configure_out_path=args.auto_configure_out,
        timeout_seconds=args.timeout,
        poll_interval=args.poll_interval,
        frames=args.frames,
        sample_interval=args.sample_interval,
        record_seconds=args.record_seconds,
        record_fps=args.record_fps,
        max_reconfigurations=args.max_reconfigurations,
        apply=not args.no_apply,
        execute_recording=args.execute_recording,
    )
    write_json(args.out, summary)
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    if summary["status"] == "ready":
        raise SystemExit(0)
    raise SystemExit(2)


if __name__ == "__main__":
    main()
