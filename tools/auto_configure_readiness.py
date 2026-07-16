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

from tools.apply_config_suggestion import apply_config_suggestion
from tools.check_recording_readiness import check_recording_readiness
from tools.run_agent_acceptance import is_safe_acceptance_command, run_command
from tools.suggest_config_from_readiness import suggest_config
from tools.wait_for_recording_readiness import append_history, compact_attempt

AUTO_CONFIGURE_FORMAT = "recording_readiness_auto_configure_v1"
RECONFIGURABLE_PHASE = "roi_mismatch_recalibration_available"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Wait for Dota 2 readiness and safely apply HUD ROI config suggestions."
    )
    parser.add_argument("--config", type=Path, default=Path("config.local.json"))
    parser.add_argument("--readiness", type=Path, default=Path("recording_readiness.json"))
    parser.add_argument("--history", type=Path, default=Path("recording_readiness_history.jsonl"))
    parser.add_argument("--debug-dir", type=Path, default=Path("readiness_debug"))
    parser.add_argument("--suggested", type=Path, default=Path("config.suggested.json"))
    parser.add_argument("--suggestion-summary", type=Path, default=Path("config_suggestion.json"))
    parser.add_argument("--backup", type=Path, default=Path("config.local.json.bak"))
    parser.add_argument("--apply-summary", type=Path, default=Path("config_apply_summary.json"))
    parser.add_argument("--out", type=Path, default=Path("readiness_auto_configure.json"))
    parser.add_argument("--timeout", type=float, default=0, help="Maximum seconds to wait. 0 means wait forever.")
    parser.add_argument("--poll-interval", type=float, default=2.0)
    parser.add_argument("--frames", type=int, default=3)
    parser.add_argument("--sample-interval", type=float, default=0.2)
    parser.add_argument("--record-seconds", type=float, default=300)
    parser.add_argument("--record-fps", type=float, default=1)
    parser.add_argument("--max-reconfigurations", type=int, default=1)
    parser.add_argument("--no-apply", action="store_true", help="Only write suggestion files; do not update config.")
    parser.add_argument(
        "--execute-recording", action="store_true", help="Run record_observations.py after readiness passes."
    )
    return parser.parse_args()


def readiness_phase(report: dict[str, Any]) -> str | None:
    phase_hint = report.get("phase_hint")
    if isinstance(phase_hint, dict) and isinstance(phase_hint.get("phase"), str):
        return phase_hint["phase"]
    return None


def write_json(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def auto_configure_readiness(
    *,
    config_path: Path,
    readiness_path: Path,
    history_path: Path,
    debug_dir: Path | None,
    suggested_path: Path,
    suggestion_summary_path: Path,
    backup_path: Path,
    apply_summary_path: Path,
    out_path: Path,
    timeout_seconds: float,
    poll_interval: float,
    frames: int,
    sample_interval: float,
    record_seconds: float,
    record_fps: float,
    max_reconfigurations: int,
    apply: bool = True,
    execute_recording: bool = False,
    checker: Callable[..., dict[str, Any]] = check_recording_readiness,
) -> dict[str, Any]:
    started = time.monotonic()
    attempts: list[dict[str, Any]] = []
    reconfigurations: list[dict[str, Any]] = []
    reconfiguration_count = 0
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
        write_json(readiness_path, report)

        elapsed = time.monotonic() - started
        attempt = compact_attempt(report, attempt_index, elapsed)
        attempts.append(attempt)
        append_history(history_path, attempt)

        if report.get("ready") is True:
            status = "ready"
            break

        phase = readiness_phase(report)
        if phase == RECONFIGURABLE_PHASE and reconfiguration_count < max(0, max_reconfigurations):
            suggestion = suggest_config(config_path, readiness_path, suggested_path, suggestion_summary_path)
            reconfiguration: dict[str, Any] = {
                "attempt": attempt_index,
                "phase": phase,
                "suggestion": suggestion,
                "applied": False,
            }
            if apply:
                apply_summary = apply_config_suggestion(
                    config_path,
                    suggested_path,
                    suggestion_summary_path,
                    backup_path,
                    apply_summary_path,
                )
                reconfiguration["applied"] = True
                reconfiguration["apply_summary"] = apply_summary
            reconfigurations.append(reconfiguration)
            reconfiguration_count += 1
            continue

        if phase == RECONFIGURABLE_PHASE and not apply:
            status = "suggestion_ready"
            break
        if timeout_seconds > 0 and elapsed >= timeout_seconds:
            status = "timeout"
            break
        time.sleep(max(0.1, poll_interval))

    ready = bool(final_report and final_report.get("ready") is True)
    record_result: dict[str, Any] | None = None
    next_command = final_report.get("next_command") if ready and isinstance(final_report, dict) else None
    if ready and execute_recording and isinstance(next_command, str):
        safe = is_safe_acceptance_command(next_command)
        record_result = {"command": next_command, "safe_to_execute": safe, "status": "unsafe"}
        if safe:
            run = run_command(next_command, ROOT)
            record_result.update(run)
            record_result["status"] = "passed" if run["exit_code"] == 0 else "failed"
        if record_result["status"] != "passed":
            status = "recording_failed"

    summary = {
        "format": AUTO_CONFIGURE_FORMAT,
        "ready": ready,
        "status": status,
        "attempt_count": attempt_index,
        "reconfiguration_count": reconfiguration_count,
        "max_reconfigurations": max_reconfigurations,
        "apply_enabled": apply,
        "timeout_seconds": timeout_seconds,
        "poll_interval": poll_interval,
        "source_config": config_path.as_posix(),
        "readiness_report": readiness_path.as_posix(),
        "history": history_path.as_posix(),
        "suggested_config": suggested_path.as_posix(),
        "suggestion_summary": suggestion_summary_path.as_posix(),
        "backup": backup_path.as_posix() if reconfiguration_count else None,
        "apply_summary": apply_summary_path.as_posix() if apply and reconfiguration_count else None,
        "final_readiness_status": final_report.get("status") if isinstance(final_report, dict) else None,
        "final_phase": readiness_phase(final_report) if isinstance(final_report, dict) else None,
        "final_reason": final_report.get("reason") if isinstance(final_report, dict) else None,
        "next_command": next_command,
        "recording": record_result,
        "reconfigurations": reconfigurations,
        "attempts": attempts,
    }
    write_json(out_path, summary)
    return summary


def main() -> None:
    args = parse_args()
    summary = auto_configure_readiness(
        config_path=args.config,
        readiness_path=args.readiness,
        history_path=args.history,
        debug_dir=args.debug_dir,
        suggested_path=args.suggested,
        suggestion_summary_path=args.suggestion_summary,
        backup_path=args.backup,
        apply_summary_path=args.apply_summary,
        out_path=args.out,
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
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    if summary["status"] == "ready":
        raise SystemExit(0)
    if summary["status"] == "recording_failed":
        raise SystemExit(1)
    if summary["status"] == "suggestion_ready":
        raise SystemExit(3)
    raise SystemExit(2)


if __name__ == "__main__":
    main()
