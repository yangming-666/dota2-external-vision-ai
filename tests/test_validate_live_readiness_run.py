from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.validate_live_readiness_run import validate_live_readiness_run


def write_json(path: Path, data: dict) -> Path:
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def test_validate_live_readiness_run_accepts_window_not_ready(tmp_path: Path) -> None:
    run = write_json(
        tmp_path / "live_readiness_run.json",
        {
            "format": "live_readiness_run_v1",
            "valid": False,
            "status": "window_not_ready",
            "window": {"format": "dota2_window_ensure_v1", "valid": False, "status": "timeout"},
            "auto_configure": None,
        },
    )
    diagnostics = write_json(
        tmp_path / "live_window_diagnostics.json",
        {"format": "live_window_diagnostics_v1", "valid": True, "window_found": False},
    )

    summary = validate_live_readiness_run(run, diagnostics)

    assert summary["format"] == "live_readiness_run_validation_v1"
    assert summary["valid"] is True
    assert summary["error_count"] == 0


def test_validate_live_readiness_run_rejects_auto_configure_without_window(tmp_path: Path) -> None:
    run = write_json(
        tmp_path / "live_readiness_run.json",
        {
            "format": "live_readiness_run_v1",
            "valid": False,
            "status": "window_not_ready",
            "window": {"format": "dota2_window_ensure_v1", "valid": False, "status": "timeout"},
            "auto_configure": {"format": "recording_readiness_auto_configure_v1", "status": "waiting"},
        },
    )

    summary = validate_live_readiness_run(run, tmp_path / "missing_diagnostics.json")

    assert summary["valid"] is False
    assert any(issue["code"] == "window_not_ready_must_not_auto_configure" for issue in summary["issues"])


def test_validate_live_readiness_run_accepts_ready_summary(tmp_path: Path) -> None:
    run = write_json(
        tmp_path / "live_readiness_run.json",
        {
            "format": "live_readiness_run_v1",
            "valid": True,
            "status": "ready",
            "window": {
                "format": "dota2_window_ensure_v1",
                "valid": True,
                "status": "ready",
                "final_window_found": True,
            },
            "auto_configure": {"format": "recording_readiness_auto_configure_v1", "status": "ready"},
        },
    )

    summary = validate_live_readiness_run(run, tmp_path / "missing_diagnostics.json")

    assert summary["valid"] is True
