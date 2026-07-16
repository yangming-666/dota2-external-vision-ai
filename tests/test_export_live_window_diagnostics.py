from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.export_live_window_diagnostics import export_live_window_diagnostics
from vision_ai.window_utils import MonitorInfo, WindowInfo, WindowSnapshot


def write_config(path: Path) -> Path:
    path.write_text(json.dumps({"capture": {"window_title": "Dota 2"}}), encoding="utf-8")
    return path


def test_export_live_window_diagnostics_reports_found_window(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr(
        "tools.export_live_window_diagnostics.list_display_monitors",
        lambda: [MonitorInfo(index=1, left=0, top=0, width=1920, height=1080, primary=True)],
    )
    monkeypatch.setattr(
        "tools.export_live_window_diagnostics.find_window_by_title",
        lambda title: WindowInfo(hwnd=1, title=title, left=100, top=100, width=1280, height=720),
    )
    monkeypatch.setattr(
        "tools.export_live_window_diagnostics.list_top_level_windows",
        lambda title, min_width, min_height, include_untitled=False: [
            WindowSnapshot(1, "Dota 2", 100, 100, 1280, 720, True, False, True)
        ],
    )
    monkeypatch.setattr("tools.export_live_window_diagnostics.process_rows", lambda: [])

    summary = export_live_window_diagnostics(config_path=write_config(tmp_path / "config.json"))

    assert summary["format"] == "live_window_diagnostics_v1"
    assert summary["window_found"] is True
    assert summary["found_window"]["monitor"]["index"] == 1
    assert summary["operator_next_action"] == "run_live_readiness_queue"


def test_export_live_window_diagnostics_reports_minimized_candidate(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr(
        "tools.export_live_window_diagnostics.list_display_monitors",
        lambda: [MonitorInfo(index=1, left=0, top=0, width=1920, height=1080, primary=True)],
    )
    monkeypatch.setattr("tools.export_live_window_diagnostics.find_window_by_title", lambda title: None)
    monkeypatch.setattr(
        "tools.export_live_window_diagnostics.list_top_level_windows",
        lambda title, min_width, min_height, include_untitled=False: [
            WindowSnapshot(2, "Dota 2", -32000, -32000, 1280, 720, True, True, True)
        ],
    )
    monkeypatch.setattr("tools.export_live_window_diagnostics.process_rows", lambda: [])

    summary = export_live_window_diagnostics(config_path=write_config(tmp_path / "config.json"))

    assert summary["window_found"] is False
    assert summary["matching_window_count"] == 1
    assert summary["operator_next_action"] == "restore_dota2_window"


def test_export_live_window_diagnostics_reports_dota_process_without_window(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr(
        "tools.export_live_window_diagnostics.list_display_monitors",
        lambda: [MonitorInfo(index=1, left=0, top=0, width=1920, height=1080, primary=True)],
    )
    monkeypatch.setattr("tools.export_live_window_diagnostics.find_window_by_title", lambda title: None)
    monkeypatch.setattr(
        "tools.export_live_window_diagnostics.list_top_level_windows",
        lambda title, min_width, min_height, include_untitled=False: [],
    )
    monkeypatch.setattr(
        "tools.export_live_window_diagnostics.process_rows",
        lambda: [{"image_name": "dota2.exe", "pid": "42"}, {"image_name": "steam.exe", "pid": "7"}],
    )

    summary = export_live_window_diagnostics(config_path=write_config(tmp_path / "config.json"))

    assert summary["window_found"] is False
    assert summary["processes"]["dota_process_running"] is True
    assert summary["operator_next_action"] == 'dota2_process_running_but_window_missing_check_renderer_or_title="Dota 2"'


def test_export_live_window_diagnostics_reports_process_window_title_mismatch(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr(
        "tools.export_live_window_diagnostics.list_display_monitors",
        lambda: [MonitorInfo(index=1, left=0, top=0, width=1920, height=1080, primary=True)],
    )
    monkeypatch.setattr("tools.export_live_window_diagnostics.find_window_by_title", lambda title: None)
    monkeypatch.setattr(
        "tools.export_live_window_diagnostics.list_top_level_windows",
        lambda title, min_width, min_height, include_untitled=False: [
            WindowSnapshot(3, "", 0, 0, 1920, 1080, True, False, False, process_id=42)
        ],
    )
    monkeypatch.setattr(
        "tools.export_live_window_diagnostics.process_rows",
        lambda: [{"image_name": "dota2.exe", "pid": "42"}],
    )

    summary = export_live_window_diagnostics(config_path=write_config(tmp_path / "config.json"))

    assert summary["process_window_candidate_count"] == 1
    assert summary["process_window_candidates"][0]["process_id"] == 42
    assert summary["operator_next_action"] == 'dota2_process_window_found_but_title_mismatch_config_title="Dota 2"'
