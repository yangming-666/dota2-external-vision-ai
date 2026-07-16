from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.wait_for_recording_readiness import wait_for_readiness  # noqa: E402


def readiness(ready: bool, status: str = "ready") -> dict:
    return {
        "format": "recording_readiness_v1",
        "ready": ready,
        "status": status,
        "reason": "ok" if ready else "waiting",
        "phase_hint": {"phase": "in_game_hud" if ready else "window_missing"},
        "hud": {"stable_frames": 3 if ready else 0, "stable_frames_required": 3},
        "samples": [{"health_ratio": 0.8 if ready else 0.0, "mana_ratio": 0.6 if ready else 0.0}],
        "next_command": "python record_observations.py --config config.local.json --out observations --seconds 10 --fps 1"
        if ready
        else None,
    }


def test_wait_for_readiness_times_out_and_writes_history(tmp_path: Path) -> None:
    def checker(*_args, **_kwargs) -> dict:
        return readiness(False, "waiting_for_dota_window")

    summary = wait_for_readiness(
        config_path=Path("config.local.json"),
        out_path=tmp_path / "recording_readiness.json",
        history_path=tmp_path / "history.jsonl",
        debug_dir=tmp_path / "debug",
        timeout_seconds=0.01,
        poll_interval=0.1,
        frames=3,
        sample_interval=0.0,
        record_seconds=10,
        record_fps=1,
        checker=checker,
    )

    assert summary["format"] == "recording_readiness_wait_v1"
    assert summary["ready"] is False
    assert summary["status"] == "timeout"
    assert summary["final_phase"] == "window_missing"
    assert summary["operator_next_action"] == "open_dota2_window_and_enter_local_game"
    assert summary["attempt_count"] >= 1
    assert (tmp_path / "recording_readiness.json").is_file()
    lines = (tmp_path / "history.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(lines) == summary["attempt_count"]
    assert json.loads(lines[0])["status"] == "waiting_for_dota_window"
    assert json.loads(lines[0])["phase"] == "window_missing"


def test_wait_for_readiness_returns_next_command_without_execution(tmp_path: Path) -> None:
    def checker(*_args, **_kwargs) -> dict:
        return readiness(True)

    summary = wait_for_readiness(
        config_path=Path("config.local.json"),
        out_path=tmp_path / "recording_readiness.json",
        history_path=tmp_path / "history.jsonl",
        debug_dir=None,
        timeout_seconds=5,
        poll_interval=0.1,
        frames=3,
        sample_interval=0.0,
        record_seconds=10,
        record_fps=1,
        checker=checker,
    )

    assert summary["ready"] is True
    assert summary["status"] == "ready"
    assert summary["final_phase"] == "in_game_hud"
    assert summary["operator_next_action"] == "record_observations"
    assert summary["next_command"].startswith("python record_observations.py")
    assert summary["recording"] is None


def test_wait_for_readiness_executes_safe_recording_command(tmp_path: Path, monkeypatch) -> None:
    runs: list[tuple[str, Path]] = []

    def checker(*_args, **_kwargs) -> dict:
        return readiness(True)

    def fake_run_command(command: str, cwd: Path) -> dict:
        runs.append((command, cwd))
        return {"exit_code": 0, "duration_seconds": 0.01, "stdout_tail": "recorded", "stderr_tail": ""}

    monkeypatch.setattr("tools.wait_for_recording_readiness.run_command", fake_run_command)

    summary = wait_for_readiness(
        config_path=Path("config.local.json"),
        out_path=tmp_path / "recording_readiness.json",
        history_path=tmp_path / "history.jsonl",
        debug_dir=None,
        timeout_seconds=5,
        poll_interval=0.1,
        frames=3,
        sample_interval=0.0,
        record_seconds=10,
        record_fps=1,
        execute_recording=True,
        checker=checker,
    )

    assert summary["ready"] is True
    assert summary["status"] == "ready"
    assert summary["recording"]["status"] == "passed"
    assert summary["recording"]["safe_to_execute"] is True
    assert runs == [
        ("python record_observations.py --config config.local.json --out observations --seconds 10 --fps 1", ROOT)
    ]
