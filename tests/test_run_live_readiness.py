from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.run_live_readiness import run_live_readiness


def test_run_live_readiness_ensures_window_before_auto_configure(monkeypatch, tmp_path: Path) -> None:
    calls: list[str] = []

    def fake_ensure(**kwargs):
        calls.append("ensure")
        assert kwargs["execute"] is True
        assert kwargs["diagnostics_out"] == tmp_path / "live_window_diagnostics.json"
        return {"format": "dota2_window_ensure_v1", "valid": True, "status": "ready", "final_window_found": True}

    def fake_auto(**kwargs):
        calls.append("auto")
        assert kwargs["config_path"] == tmp_path / "config.local.json"
        assert kwargs["out_path"] == tmp_path / "readiness_auto_configure.json"
        assert kwargs["execute_recording"] is True
        return {"format": "recording_readiness_auto_configure_v1", "ready": True, "status": "ready"}

    monkeypatch.setattr("tools.run_live_readiness.ensure_dota2_window", fake_ensure)
    monkeypatch.setattr("tools.run_live_readiness.auto_configure_readiness", fake_auto)

    summary = run_live_readiness(
        config_path=tmp_path / "config.local.json",
        window_out_path=tmp_path / "dota2_window_ensure.json",
        window_diagnostics_path=tmp_path / "live_window_diagnostics.json",
        auto_configure_out_path=tmp_path / "readiness_auto_configure.json",
        execute_recording=True,
    )

    assert calls == ["ensure", "auto"]
    assert summary["format"] == "live_readiness_run_v1"
    assert summary["valid"] is True
    assert summary["status"] == "ready"


def test_run_live_readiness_stops_when_window_not_ready(monkeypatch, tmp_path: Path) -> None:
    def fake_ensure(**_kwargs):
        return {"format": "dota2_window_ensure_v1", "valid": False, "status": "timeout"}

    def fake_auto(**_kwargs):
        raise AssertionError("auto configure should not run when window ensure fails")

    monkeypatch.setattr("tools.run_live_readiness.ensure_dota2_window", fake_ensure)
    monkeypatch.setattr("tools.run_live_readiness.auto_configure_readiness", fake_auto)

    summary = run_live_readiness(config_path=tmp_path / "config.local.json")

    assert summary["valid"] is False
    assert summary["status"] == "window_not_ready"
    assert summary["auto_configure"] is None


def test_run_live_readiness_does_not_auto_configure_planned_window(monkeypatch, tmp_path: Path) -> None:
    def fake_ensure(**_kwargs):
        return {
            "format": "dota2_window_ensure_v1",
            "valid": True,
            "status": "planned",
            "final_window_found": False,
        }

    def fake_auto(**_kwargs):
        raise AssertionError("auto configure should not run until an actual Dota 2 window is found")

    monkeypatch.setattr("tools.run_live_readiness.ensure_dota2_window", fake_ensure)
    monkeypatch.setattr("tools.run_live_readiness.auto_configure_readiness", fake_auto)

    summary = run_live_readiness(config_path=tmp_path / "config.local.json", launch_window=False)

    assert summary["valid"] is False
    assert summary["status"] == "window_not_ready"
    assert summary["auto_configure"] is None
