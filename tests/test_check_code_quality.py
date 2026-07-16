from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools import check_code_quality as quality  # noqa: E402


def test_check_code_quality_skips_when_ruff_missing(monkeypatch) -> None:
    monkeypatch.setattr(quality, "ruff_available", lambda: False)

    summary = quality.check_code_quality(ROOT)

    assert summary["format"] == "code_quality_check_v1"
    assert summary["valid"] is True
    assert summary["status"] == "skipped_missing_tool"
    assert summary["install_command"] == "pip install -e .[dev]"


def test_check_code_quality_can_fail_when_ruff_missing(monkeypatch) -> None:
    monkeypatch.setattr(quality, "ruff_available", lambda: False)

    summary = quality.check_code_quality(ROOT, fail_if_missing=True)

    assert summary["valid"] is False
    assert summary["status"] == "missing_tool"


def test_check_code_quality_runs_ruff_commands(monkeypatch, tmp_path: Path) -> None:
    calls: list[list[str]] = []

    def fake_run(command, cwd, text, capture_output, check):
        calls.append(command)
        return subprocess.CompletedProcess(command, 0, stdout="ok", stderr="")

    monkeypatch.setattr(quality, "ruff_available", lambda: True)
    monkeypatch.setattr(quality.subprocess, "run", fake_run)

    summary = quality.check_code_quality(tmp_path)

    assert summary["valid"] is True
    assert summary["status"] == "passed"
    assert calls == [["ruff", "check", "."], ["ruff", "format", "--check", "."]]


def test_check_code_quality_reports_failed_ruff_command(monkeypatch, tmp_path: Path) -> None:
    def fake_run(command, cwd, text, capture_output, check):
        code = 1 if command[:2] == ["ruff", "check"] else 0
        return subprocess.CompletedProcess(command, code, stdout="lint issue", stderr="")

    monkeypatch.setattr(quality, "ruff_available", lambda: True)
    monkeypatch.setattr(quality.subprocess, "run", fake_run)

    summary = quality.check_code_quality(tmp_path)

    assert summary["valid"] is False
    assert summary["status"] == "failed"
    assert summary["results"][0]["status"] == "failed"
