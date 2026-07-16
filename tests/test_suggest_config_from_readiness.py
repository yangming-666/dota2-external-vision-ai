from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.apply_config_suggestion import apply_config_suggestion, rollback_config  # noqa: E402
from tools.suggest_config_from_readiness import make_config_suggestion, suggest_config  # noqa: E402
from vision_ai.config import AppConfig  # noqa: E402


def config() -> dict:
    return {
        "capture": {"source": "dota_window", "window_title": "Dota 2"},
        "perception": {
            "rois": {
                "health_bar": [10, 20, 30, 8],
                "mana_bar": [10, 32, 30, 8],
                "center_play_area": [0, 0, 100, 80],
                "minimap": [0, 40, 20, 20],
            }
        },
        "strategy": {},
        "input": {"backend": "dry_run"},
        "safety": {},
    }


def readiness_with_candidates() -> dict:
    return {
        "format": "recording_readiness_v1",
        "source_config": "config.local.json",
        "phase_hint": {"phase": "roi_mismatch_recalibration_available"},
        "debug": {
            "auto_detected_bars": {
                "health_bar": [250, 470, 520, 22],
                "mana_bar": [250, 505, 520, 22],
            }
        },
    }


def test_make_config_suggestion_updates_only_bar_rois() -> None:
    suggested, summary = make_config_suggestion(config(), readiness_with_candidates())

    assert summary["format"] == "config_suggestion_from_readiness_v1"
    assert summary["change_count"] == 2
    assert suggested["perception"]["rois"]["health_bar"] == [250, 470, 520, 22]
    assert suggested["perception"]["rois"]["mana_bar"] == [250, 505, 520, 22]
    assert suggested["perception"]["rois"]["center_play_area"] == [0, 0, 100, 80]
    AppConfig.model_validate(suggested)


def test_make_config_suggestion_without_candidates_is_noop() -> None:
    suggested, summary = make_config_suggestion(
        config(),
        {"format": "recording_readiness_v1", "debug": {"auto_detected_bars": {}}},
    )

    assert summary["change_count"] == 0
    assert suggested["perception"]["rois"]["health_bar"] == [10, 20, 30, 8]


def test_suggest_config_writes_suggested_file_and_summary(tmp_path: Path) -> None:
    config_path = tmp_path / "config.local.json"
    readiness_path = tmp_path / "recording_readiness.json"
    out_path = tmp_path / "config.suggested.json"
    summary_path = tmp_path / "config_suggestion.json"
    config_path.write_text(json.dumps(config()), encoding="utf-8")
    readiness_path.write_text(json.dumps(readiness_with_candidates()), encoding="utf-8")

    summary = suggest_config(config_path, readiness_path, out_path, summary_path)

    assert summary["change_count"] == 2
    assert out_path.is_file()
    assert summary_path.is_file()
    written = json.loads(out_path.read_text(encoding="utf-8"))
    assert written["perception"]["rois"]["health_bar"] == [250, 470, 520, 22]


def test_apply_config_suggestion_backs_up_and_updates_config(tmp_path: Path) -> None:
    config_path = tmp_path / "config.local.json"
    readiness_path = tmp_path / "recording_readiness.json"
    suggested_path = tmp_path / "config.suggested.json"
    suggestion_summary_path = tmp_path / "config_suggestion.json"
    backup_path = tmp_path / "config.local.json.bak"
    apply_summary_path = tmp_path / "config_apply_summary.json"
    config_path.write_text(json.dumps(config()), encoding="utf-8")
    readiness_path.write_text(json.dumps(readiness_with_candidates()), encoding="utf-8")
    suggest_config(config_path, readiness_path, suggested_path, suggestion_summary_path)

    summary = apply_config_suggestion(
        config_path,
        suggested_path,
        suggestion_summary_path,
        backup_path,
        apply_summary_path,
    )

    assert summary["format"] == "config_suggestion_apply_v1"
    assert summary["applied_paths"] == ["perception.rois.health_bar", "perception.rois.mana_bar"]
    assert backup_path.is_file()
    assert apply_summary_path.is_file()
    updated = json.loads(config_path.read_text(encoding="utf-8"))
    backup = json.loads(backup_path.read_text(encoding="utf-8"))
    assert updated["perception"]["rois"]["health_bar"] == [250, 470, 520, 22]
    assert backup["perception"]["rois"]["health_bar"] == [10, 20, 30, 8]


def test_apply_config_suggestion_rejects_unsupported_changes(tmp_path: Path) -> None:
    config_path = tmp_path / "config.local.json"
    suggested_path = tmp_path / "config.suggested.json"
    suggestion_summary_path = tmp_path / "config_suggestion.json"
    base = config()
    suggested = config()
    suggested["input"]["backend"] = "sendinput"
    config_path.write_text(json.dumps(base), encoding="utf-8")
    suggested_path.write_text(json.dumps(suggested), encoding="utf-8")
    suggestion_summary_path.write_text(
        json.dumps(
            {
                "format": "config_suggestion_from_readiness_v1",
                "changes": [{"path": "input.backend", "old": "dry_run", "new": "sendinput"}],
            }
        ),
        encoding="utf-8",
    )

    try:
        apply_config_suggestion(
            config_path,
            suggested_path,
            suggestion_summary_path,
            tmp_path / "config.local.json.bak",
            tmp_path / "config_apply_summary.json",
        )
    except ValueError as exc:
        assert "unsupported change path" in str(exc)
    else:
        raise AssertionError("expected unsupported change to be rejected")


def test_rollback_config_restores_backup(tmp_path: Path) -> None:
    config_path = tmp_path / "config.local.json"
    backup_path = tmp_path / "config.local.json.bak"
    rollback_summary_path = tmp_path / "config_rollback_summary.json"
    original = config()
    updated = config()
    updated["perception"]["rois"]["health_bar"] = [250, 470, 520, 22]
    config_path.write_text(json.dumps(updated), encoding="utf-8")
    backup_path.write_text(json.dumps(original), encoding="utf-8")

    summary = rollback_config(config_path, backup_path, rollback_summary_path)

    assert summary["format"] == "config_suggestion_rollback_v1"
    restored = json.loads(config_path.read_text(encoding="utf-8"))
    assert restored["perception"]["rois"]["health_bar"] == [10, 20, 30, 8]
