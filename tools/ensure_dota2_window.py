from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path
from typing import Any, Callable

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.export_live_window_diagnostics import export_live_window_diagnostics

ENSURE_FORMAT = "dota2_window_ensure_v1"
STEAM_DOTA2_URI = "steam://rungameid/570"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Ensure a Dota 2 window exists before live HUD readiness.")
    parser.add_argument("--config", type=Path, default=Path("config.local.json"))
    parser.add_argument("--title", type=str, default=None)
    parser.add_argument("--out", type=Path, default=Path("dota2_window_ensure.json"))
    parser.add_argument("--diagnostics-out", type=Path, default=Path("live_window_diagnostics.json"))
    parser.add_argument("--timeout", type=float, default=120)
    parser.add_argument("--poll-interval", type=float, default=2)
    parser.add_argument("--stable-window-checks", type=int, default=2)
    parser.add_argument("--execute", action="store_true", help="Launch Dota 2 through Steam URI if no window exists.")
    return parser.parse_args()


def default_launcher(uri: str) -> None:
    if sys.platform == "win32":
        os.startfile(uri)  # type: ignore[attr-defined]
        return
    raise RuntimeError("Steam URI launch is only implemented for Windows.")


def write_json(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def ensure_dota2_window(
    *,
    config_path: Path,
    title: str | None = None,
    timeout: float = 120,
    poll_interval: float = 2,
    stable_window_checks: int = 2,
    execute: bool = False,
    diagnostics_out: Path | None = Path("live_window_diagnostics.json"),
    launcher: Callable[[str], None] = default_launcher,
    sleeper: Callable[[float], None] = time.sleep,
    monotonic: Callable[[], float] = time.monotonic,
) -> dict[str, Any]:
    attempts: list[dict[str, Any]] = []
    started = monotonic()
    launched = False
    stable_windows = 0
    required_stable_windows = max(1, stable_window_checks)

    while True:
        diagnostics = export_live_window_diagnostics(config_path=config_path, title=title)
        if diagnostics_out is not None:
            write_json(diagnostics_out, diagnostics)
        if diagnostics["window_found"] is True:
            stable_windows += 1
        else:
            stable_windows = 0

        attempts.append(
            {
                "elapsed_seconds": round(monotonic() - started, 3),
                "window_found": diagnostics["window_found"],
                "stable_windows": stable_windows,
                "stable_windows_required": required_stable_windows,
                "dota_process_running": diagnostics["processes"]["dota_process_running"],
                "steam_process_running": diagnostics["processes"]["steam_process_running"],
                "operator_next_action": diagnostics["operator_next_action"],
            }
        )

        if stable_windows >= required_stable_windows:
            status = "ready"
            break

        if not execute:
            status = "planned"
            break

        if not launched:
            launcher(STEAM_DOTA2_URI)
            launched = True

        if timeout >= 0 and monotonic() - started >= timeout:
            status = "timeout"
            break

        sleeper(max(0.1, poll_interval))

    final = attempts[-1] if attempts else {}
    return {
        "format": ENSURE_FORMAT,
        "valid": status in {"ready", "planned"},
        "execute": execute,
        "status": status,
        "steam_uri": STEAM_DOTA2_URI,
        "launched": launched,
        "attempt_count": len(attempts),
        "stable_windows_required": required_stable_windows,
        "final_window_found": final.get("window_found"),
        "final_stable_windows": final.get("stable_windows"),
        "final_dota_process_running": final.get("dota_process_running"),
        "final_steam_process_running": final.get("steam_process_running"),
        "operator_next_action": final.get("operator_next_action"),
        "attempts": attempts,
        "safety_boundary": [
            "steam_uri_launch_only_when_execute",
            "window_metadata_only",
            "process_metadata_only",
            "no_game_input_sent",
            "no_process_memory_read",
        ],
    }


def main() -> None:
    args = parse_args()
    summary = ensure_dota2_window(
        config_path=args.config,
        title=args.title,
        timeout=args.timeout,
        poll_interval=args.poll_interval,
        stable_window_checks=args.stable_window_checks,
        execute=args.execute,
        diagnostics_out=args.diagnostics_out,
    )
    write_json(args.out, summary)
    print(f"wrote {args.out}")
    raise SystemExit(0 if summary["valid"] else 2)


if __name__ == "__main__":
    main()
