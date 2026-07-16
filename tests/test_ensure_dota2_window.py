from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.ensure_dota2_window import STEAM_DOTA2_URI, ensure_dota2_window


def write_config(path: Path) -> Path:
    path.write_text(json.dumps({"capture": {"window_title": "Dota 2"}}), encoding="utf-8")
    return path


def diagnostics(window_found: bool, dota_running: bool = False, steam_running: bool = True) -> dict:
    return {
        "window_found": window_found,
        "processes": {
            "dota_process_running": dota_running,
            "steam_process_running": steam_running,
        },
        "operator_next_action": "run_live_readiness_queue" if window_found else "launch_dota2_from_steam_or_restore_client",
    }


def test_ensure_dota2_window_dry_run_does_not_launch(monkeypatch, tmp_path: Path) -> None:
    launched: list[str] = []
    monkeypatch.setattr(
        "tools.ensure_dota2_window.export_live_window_diagnostics",
        lambda config_path, title=None: diagnostics(False),
    )

    summary = ensure_dota2_window(
        config_path=write_config(tmp_path / "config.json"),
        execute=False,
        diagnostics_out=tmp_path / "live_window_diagnostics.json",
        launcher=launched.append,
    )

    assert summary["status"] == "planned"
    assert summary["valid"] is True
    assert summary["launched"] is False
    assert launched == []
    assert (tmp_path / "live_window_diagnostics.json").is_file()


def test_ensure_dota2_window_execute_launches_once_and_waits(monkeypatch, tmp_path: Path) -> None:
    launched: list[str] = []
    calls = [diagnostics(False), diagnostics(True, dota_running=True), diagnostics(True, dota_running=True)]
    monkeypatch.setattr(
        "tools.ensure_dota2_window.export_live_window_diagnostics",
        lambda config_path, title=None: calls.pop(0),
    )

    summary = ensure_dota2_window(
        config_path=write_config(tmp_path / "config.json"),
        execute=True,
        timeout=10,
        poll_interval=0.1,
        stable_window_checks=2,
        diagnostics_out=tmp_path / "live_window_diagnostics.json",
        launcher=launched.append,
        sleeper=lambda seconds: None,
        monotonic=iter([0, 0, 1, 1, 2, 2]).__next__,
    )

    assert summary["status"] == "ready"
    assert summary["final_window_found"] is True
    assert summary["final_stable_windows"] == 2
    assert summary["launched"] is True
    assert launched == [STEAM_DOTA2_URI]


def test_ensure_dota2_window_execute_times_out(monkeypatch, tmp_path: Path) -> None:
    launched: list[str] = []
    monkeypatch.setattr(
        "tools.ensure_dota2_window.export_live_window_diagnostics",
        lambda config_path, title=None: diagnostics(False),
    )

    summary = ensure_dota2_window(
        config_path=write_config(tmp_path / "config.json"),
        execute=True,
        timeout=0,
        diagnostics_out=tmp_path / "live_window_diagnostics.json",
        launcher=launched.append,
        sleeper=lambda seconds: None,
        monotonic=iter([0, 0, 1]).__next__,
    )

    assert summary["status"] == "timeout"
    assert summary["valid"] is False
    assert summary["launched"] is True
