from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tests.test_suggest_config_from_readiness import config, readiness_with_candidates  # noqa: E402
from tools.auto_configure_readiness import auto_configure_readiness  # noqa: E402


def ready_report() -> dict:
    return {
        "format": "recording_readiness_v1",
        "ready": True,
        "status": "ready",
        "reason": "ok",
        "phase_hint": {"phase": "in_game_hud"},
        "hud": {"stable_frames": 3, "stable_frames_required": 3},
        "samples": [{"health_ratio": 0.8, "mana_ratio": 0.7}],
        "next_command": "python record_observations.py --config config.local.json --out observations --seconds 10 --fps 1",
    }


def waiting_report(phase: str = "window_missing") -> dict:
    return {
        "format": "recording_readiness_v1",
        "ready": False,
        "status": "waiting_for_dota_window",
        "reason": "waiting",
        "phase_hint": {"phase": phase},
        "hud": {"stable_frames": 0, "stable_frames_required": 3},
        "samples": [{"health_ratio": 0.0, "mana_ratio": 0.0}],
        "next_command": None,
    }


def run_auto(
    tmp_path: Path, checker, *, apply: bool = True, timeout_seconds: float = 0.01, execute_recording: bool = False
) -> dict:
    return auto_configure_readiness(
        config_path=tmp_path / "config.local.json",
        readiness_path=tmp_path / "recording_readiness.json",
        history_path=tmp_path / "recording_readiness_history.jsonl",
        debug_dir=tmp_path / "readiness_debug",
        suggested_path=tmp_path / "config.suggested.json",
        suggestion_summary_path=tmp_path / "config_suggestion.json",
        backup_path=tmp_path / "config.local.json.bak",
        apply_summary_path=tmp_path / "config_apply_summary.json",
        out_path=tmp_path / "readiness_auto_configure.json",
        timeout_seconds=timeout_seconds,
        poll_interval=0.1,
        frames=3,
        sample_interval=0.0,
        record_seconds=10,
        record_fps=1,
        max_reconfigurations=1,
        apply=apply,
        execute_recording=execute_recording,
        checker=checker,
    )


def test_auto_configure_applies_suggestion_and_rechecks_until_ready(tmp_path: Path) -> None:
    (tmp_path / "config.local.json").write_text(json.dumps(config()), encoding="utf-8")
    reports = [readiness_with_candidates(), ready_report()]

    def checker(*_args, **_kwargs) -> dict:
        return reports.pop(0)

    summary = run_auto(tmp_path, checker)

    assert summary["format"] == "recording_readiness_auto_configure_v1"
    assert summary["status"] == "ready"
    assert summary["ready"] is True
    assert summary["attempt_count"] == 2
    assert summary["reconfiguration_count"] == 1
    assert (tmp_path / "config.local.json.bak").is_file()
    updated = json.loads((tmp_path / "config.local.json").read_text(encoding="utf-8"))
    assert updated["perception"]["rois"]["health_bar"] == [250, 470, 520, 22]


def test_auto_configure_executes_safe_recording_after_ready(tmp_path: Path, monkeypatch) -> None:
    (tmp_path / "config.local.json").write_text(json.dumps(config()), encoding="utf-8")
    runs: list[tuple[str, Path]] = []

    def checker(*_args, **_kwargs) -> dict:
        return ready_report()

    def fake_run_command(command: str, cwd: Path) -> dict:
        runs.append((command, cwd))
        return {"exit_code": 0, "duration_seconds": 0.01, "stdout_tail": "recorded", "stderr_tail": ""}

    monkeypatch.setattr("tools.auto_configure_readiness.run_command", fake_run_command)

    summary = run_auto(tmp_path, checker, execute_recording=True)

    assert summary["status"] == "ready"
    assert summary["recording"]["status"] == "passed"
    assert summary["recording"]["safe_to_execute"] is True
    assert runs == [
        ("python record_observations.py --config config.local.json --out observations --seconds 10 --fps 1", ROOT)
    ]


def test_auto_configure_no_apply_stops_with_suggestion_ready(tmp_path: Path) -> None:
    (tmp_path / "config.local.json").write_text(json.dumps(config()), encoding="utf-8")

    def checker(*_args, **_kwargs) -> dict:
        return readiness_with_candidates()

    summary = run_auto(tmp_path, checker, apply=False)

    assert summary["status"] == "suggestion_ready"
    assert summary["reconfiguration_count"] == 1
    assert (tmp_path / "config.suggested.json").is_file()
    assert not (tmp_path / "config.local.json.bak").exists()


def test_auto_configure_times_out_while_waiting_for_window(tmp_path: Path) -> None:
    (tmp_path / "config.local.json").write_text(json.dumps(config()), encoding="utf-8")

    def checker(*_args, **_kwargs) -> dict:
        return waiting_report()

    summary = run_auto(tmp_path, checker)

    assert summary["status"] == "timeout"
    assert summary["ready"] is False
    assert summary["final_phase"] == "window_missing"
    assert (tmp_path / "recording_readiness_history.jsonl").is_file()
