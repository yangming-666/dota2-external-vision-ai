from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.check_environment import check_environment, check_item, summarize_checks


def test_summarize_checks_passes_with_warnings_only() -> None:
    summary = summarize_checks(
        [
            check_item("required", "ok", "ready"),
            check_item("optional", "warn", "missing optional dependency"),
        ]
    )

    assert summary["format"] == "environment_check_v1"
    assert summary["passed"] is True
    assert summary["error_count"] == 0
    assert summary["warning_count"] == 1


def test_summarize_checks_fails_on_error() -> None:
    summary = summarize_checks([check_item("config", "error", "bad config")])

    assert summary["passed"] is False
    assert summary["error_count"] == 1


def test_check_environment_validates_config_without_window_check(tmp_path: Path) -> None:
    config = json.loads((ROOT / "config.example.json").read_text(encoding="utf-8"))
    config_path = tmp_path / "config.json"
    config_path.write_text(json.dumps(config), encoding="utf-8")

    summary = check_environment(config_path, check_window=False)
    checks = {item["name"]: item for item in summary["checks"]}

    assert checks["config"]["status"] == "ok"
    assert "dota_window" not in checks


def test_check_environment_reports_invalid_config(tmp_path: Path) -> None:
    config_path = tmp_path / "bad_config.json"
    config_path.write_text(json.dumps({"capture": {}}), encoding="utf-8")

    summary = check_environment(config_path, check_window=False)
    checks = {item["name"]: item for item in summary["checks"]}

    assert summary["passed"] is False
    assert checks["config"]["status"] == "error"
