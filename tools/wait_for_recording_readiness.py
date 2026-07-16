from __future__ import annotations

import argparse
import json
import sys
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.check_recording_readiness import check_recording_readiness
from tools.run_agent_acceptance import is_safe_acceptance_command, run_command

WAIT_FORMAT = "recording_readiness_wait_v1"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Poll recording readiness until Dota 2 in-game HUD is stable.")
    parser.add_argument("--config", type=Path, default=Path("config.local.json"))
    parser.add_argument("--out", type=Path, default=Path("recording_readiness.json"))
    parser.add_argument("--history", type=Path, default=Path("recording_readiness_history.jsonl"))
    parser.add_argument("--debug-dir", type=Path, default=Path("readiness_debug"))
    parser.add_argument("--timeout", type=float, default=0, help="Maximum seconds to wait. 0 means wait forever.")
    parser.add_argument("--poll-interval", type=float, default=2.0)
    parser.add_argument("--frames", type=int, default=3)
    parser.add_argument("--sample-interval", type=float, default=0.2)
    parser.add_argument("--record-seconds", type=float, default=300)
    parser.add_argument("--record-fps", type=float, default=1)
    parser.add_argument(
        "--execute-recording", action="store_true", help="Run record_observations.py after readiness passes."
    )
    return parser.parse_args()


def append_history(path: Path, attempt: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(attempt, ensure_ascii=False) + "\n")


def compact_attempt(report: dict[str, Any], index: int, elapsed_seconds: float) -> dict[str, Any]:
    latest = report.get("samples", [])[-1] if isinstance(report.get("samples"), list) and report.get("samples") else {}
    return {
        "attempt": index,
        "elapsed_seconds": round(elapsed_seconds, 3),
        "ready": report.get("ready"),
        "status": report.get("status"),
        "phase": report.get("phase_hint", {}).get("phase") if isinstance(report.get("phase_hint"), dict) else None,
        "reason": report.get("reason"),
        "health_ratio": latest.get("health_ratio") if isinstance(latest, dict) else None,
        "mana_ratio": latest.get("mana_ratio") if isinstance(latest, dict) else None,
        "hud": report.get("hud", {}),
        "debug_dir": report.get("debug", {}).get("dir") if isinstance(report.get("debug"), dict) else None,
    }


def operator_next_action(ready: bool, final_phase: str | None) -> str:
    if ready:
        return "record_observations"
    if final_phase == "window_missing":
        return "open_dota2_window_and_enter_local_game"
    if final_phase == "roi_mismatch_recalibration_available":
        return "run_auto_configure_readiness"
    if final_phase in {"hud_not_detected", "non_game_hud_screen", "hud_color_threshold_mismatch"}:
        return "wait_until_in_game_hud_is_visible"
    return "continue_waiting_for_readiness"


def wait_for_readiness(
    *,
    config_path: Path,
    out_path: Path,
    history_path: Path,
    debug_dir: Path | None,
    timeout_seconds: float,
    poll_interval: float,
    frames: int,
    sample_interval: float,
    record_seconds: float,
    record_fps: float,
    execute_recording: bool = False,
    checker: Callable[..., dict[str, Any]] = check_recording_readiness,
) -> dict[str, Any]:
    started = time.monotonic()
    attempts: list[dict[str, Any]] = []
    attempt_index = 0
    final_report: dict[str, Any] | None = None

    while True:
        attempt_index += 1
        report = checker(
            config_path,
            frames=frames,
            interval=sample_interval,
            record_seconds=record_seconds,
            record_fps=record_fps,
            debug_dir=debug_dir,
        )
        final_report = report
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

        elapsed = time.monotonic() - started
        attempt = compact_attempt(report, attempt_index, elapsed)
        attempts.append(attempt)
        append_history(history_path, attempt)

        if report.get("ready") is True:
            break
        if timeout_seconds > 0 and elapsed >= timeout_seconds:
            break
        time.sleep(max(0.1, poll_interval))

    ready = bool(final_report and final_report.get("ready") is True)
    record_result: dict[str, Any] | None = None
    next_command = final_report.get("next_command") if isinstance(final_report, dict) else None
    if ready and execute_recording and isinstance(next_command, str):
        safe = is_safe_acceptance_command(next_command)
        record_result = {"command": next_command, "safe_to_execute": safe, "status": "unsafe"}
        if safe:
            run = run_command(next_command, ROOT)
            record_result.update(run)
            record_result["status"] = "passed" if run["exit_code"] == 0 else "failed"

    status = "ready" if ready else "timeout" if timeout_seconds > 0 else "waiting"
    if record_result is not None and record_result.get("status") != "passed":
        status = "recording_failed"
    final_phase = (
        final_report.get("phase_hint", {}).get("phase")
        if isinstance(final_report, dict) and isinstance(final_report.get("phase_hint"), dict)
        else None
    )

    return {
        "format": WAIT_FORMAT,
        "ready": ready,
        "status": status,
        "attempt_count": attempt_index,
        "timeout_seconds": timeout_seconds,
        "poll_interval": poll_interval,
        "source_config": config_path.as_posix(),
        "readiness_report": out_path.as_posix(),
        "history": history_path.as_posix(),
        "final_readiness_status": final_report.get("status") if isinstance(final_report, dict) else None,
        "final_phase": final_phase,
        "final_reason": final_report.get("reason") if isinstance(final_report, dict) else None,
        "operator_next_action": operator_next_action(ready, final_phase),
        "next_command": next_command if ready else None,
        "recording": record_result,
        "attempts": attempts,
    }


def main() -> None:
    args = parse_args()
    summary = wait_for_readiness(
        config_path=args.config,
        out_path=args.out,
        history_path=args.history,
        debug_dir=args.debug_dir,
        timeout_seconds=args.timeout,
        poll_interval=args.poll_interval,
        frames=args.frames,
        sample_interval=args.sample_interval,
        record_seconds=args.record_seconds,
        record_fps=args.record_fps,
        execute_recording=args.execute_recording,
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    if summary["status"] in {"ready"}:
        raise SystemExit(0)
    if summary["status"] == "recording_failed":
        raise SystemExit(1)
    raise SystemExit(2)


if __name__ == "__main__":
    main()
