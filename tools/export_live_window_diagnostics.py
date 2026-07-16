from __future__ import annotations

import argparse
import csv
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from vision_ai.window_utils import (
    MonitorInfo,
    WindowInfo,
    WindowSnapshot,
    find_window_by_title,
    list_display_monitors,
    list_top_level_windows,
    select_monitor_for_window,
)

DIAGNOSTICS_FORMAT = "live_window_diagnostics_v1"
TARGET_PROCESSES = ("dota2.exe", "steam.exe")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Export read-only Dota 2 window and monitor diagnostics.")
    parser.add_argument("--config", type=Path, default=Path("config.local.json"))
    parser.add_argument("--title", type=str, default=None)
    parser.add_argument("--out", type=Path, default=Path("live_window_diagnostics.json"))
    parser.add_argument("--max-windows", type=int, default=30)
    return parser.parse_args()


def target_title_from_config(config_path: Path) -> str:
    if not config_path.exists():
        return "Dota 2"
    data = json.loads(config_path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        return "Dota 2"
    capture = data.get("capture")
    if not isinstance(capture, dict):
        return "Dota 2"
    title = capture.get("window_title")
    return str(title) if isinstance(title, str) and title.strip() else "Dota 2"


def monitor_summary(monitor: MonitorInfo) -> dict[str, Any]:
    return {
        "index": monitor.index,
        "left": monitor.left,
        "top": monitor.top,
        "width": monitor.width,
        "height": monitor.height,
        "primary": monitor.primary,
    }


def window_summary(window: WindowSnapshot) -> dict[str, Any]:
    return {
        "hwnd": window.hwnd,
        "process_id": window.process_id,
        "title": window.title,
        "left": window.left,
        "top": window.top,
        "width": window.width,
        "height": window.height,
        "visible": window.visible,
        "minimized": window.minimized,
        "title_matches": window.title_matches,
    }


def found_window_summary(window: WindowInfo, monitors: list[MonitorInfo]) -> dict[str, Any]:
    selected = select_monitor_for_window(window, monitors)
    return {
        "hwnd": window.hwnd,
        "title": window.title,
        "left": window.left,
        "top": window.top,
        "width": window.width,
        "height": window.height,
        "monitor": monitor_summary(selected) if selected is not None else None,
    }


def process_rows() -> list[dict[str, str]]:
    if sys.platform != "win32":
        return []
    completed = subprocess.run(
        ["tasklist", "/FO", "CSV", "/NH"],
        check=False,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if completed.returncode != 0:
        return []
    rows: list[dict[str, str]] = []
    reader = csv.reader(completed.stdout.splitlines())
    for row in reader:
        if len(row) < 2:
            continue
        rows.append({"image_name": row[0], "pid": row[1]})
    return rows


def target_process_summary(rows: list[dict[str, str]]) -> dict[str, Any]:
    by_name: dict[str, list[dict[str, str]]] = {name: [] for name in TARGET_PROCESSES}
    for row in rows:
        image_name = row.get("image_name", "")
        for target in TARGET_PROCESSES:
            if image_name.lower() == target:
                by_name[target].append(row)
    return {
        "targets": [
            {"image_name": name, "running": bool(items), "count": len(items), "pids": [item["pid"] for item in items]}
            for name, items in by_name.items()
        ],
        "dota_process_running": bool(by_name["dota2.exe"]),
        "steam_process_running": bool(by_name["steam.exe"]),
        "dota_pids": [item["pid"] for item in by_name["dota2.exe"]],
    }


def next_action(
    found: WindowInfo | None,
    exact_candidates: list[WindowSnapshot],
    process_candidates: list[WindowSnapshot],
    title: str,
    processes: dict[str, Any],
) -> str:
    if found is not None:
        return "run_live_readiness_queue"
    if process_candidates:
        return f'dota2_process_window_found_but_title_mismatch_config_title="{title}"'
    if any(candidate.title_matches and candidate.minimized for candidate in exact_candidates):
        return "restore_dota2_window"
    if any(candidate.title_matches and not candidate.visible for candidate in exact_candidates):
        return "make_dota2_window_visible"
    if processes.get("dota_process_running") is True:
        return f'dota2_process_running_but_window_missing_check_renderer_or_title="{title}"'
    if processes.get("steam_process_running") is True:
        return "launch_dota2_from_steam_or_restore_client"
    return f'open_dota2_or_adjust_config_window_title="{title}"'


def export_live_window_diagnostics(
    *,
    config_path: Path,
    title: str | None = None,
    max_windows: int = 30,
) -> dict[str, Any]:
    target_title = title or target_title_from_config(config_path)
    monitors = list_display_monitors()
    found = find_window_by_title(target_title)
    processes = target_process_summary(process_rows())
    windows = list_top_level_windows(target_title, min_width=120, min_height=80, include_untitled=True)
    matching = [window for window in windows if window.title_matches]
    dota_pids = {int(pid) for pid in processes.get("dota_pids", []) if str(pid).isdigit()}
    process_candidates = [window for window in windows if window.process_id in dota_pids]
    visible_large = [window for window in windows if window.visible and not window.minimized]
    visible_large.sort(key=lambda item: item.width * item.height, reverse=True)

    return {
        "format": DIAGNOSTICS_FORMAT,
        "valid": True,
        "source_config": config_path.as_posix(),
        "target_title": target_title,
        "window_found": found is not None,
        "found_window": found_window_summary(found, monitors) if found is not None else None,
        "monitor_count": len(monitors),
        "monitors": [monitor_summary(monitor) for monitor in monitors],
        "matching_window_count": len(matching),
        "matching_windows": [window_summary(window) for window in matching[:max_windows]],
        "processes": processes,
        "process_window_candidate_count": len(process_candidates),
        "process_window_candidates": [window_summary(window) for window in process_candidates[:max_windows]],
        "visible_window_sample_count": min(max_windows, len(visible_large)),
        "visible_window_samples": [window_summary(window) for window in visible_large[:max_windows]],
        "operator_next_action": next_action(found, matching, process_candidates, target_title, processes),
        "safety_boundary": [
            "window_metadata_only",
            "process_metadata_only",
            "no_screen_capture",
            "no_process_memory_read",
            "no_input_sent",
        ],
    }


def main() -> None:
    args = parse_args()
    summary = export_live_window_diagnostics(config_path=args.config, title=args.title, max_windows=args.max_windows)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {args.out}")


if __name__ == "__main__":
    main()
