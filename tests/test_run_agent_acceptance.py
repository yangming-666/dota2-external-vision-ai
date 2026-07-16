from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.run_agent_acceptance import build_agent_acceptance, is_safe_acceptance_command


def write_manifest(path: Path, commands: list[str]) -> Path:
    path.write_text(
        json.dumps(
            {
                "format": "agent_work_packages_v1",
                "packages": [
                    {
                        "id": "A1",
                        "name": "Capture/HUD",
                        "acceptance_commands": commands,
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    return path


def test_build_repo_agent_acceptance_plan_without_execution() -> None:
    summary = build_agent_acceptance(ROOT / "work_packages.json")

    assert summary["format"] == "agent_acceptance_plan_v1"
    assert summary["execute"] is False
    assert summary["agent_count"] == 10
    assert summary["command_count"] >= 10
    assert summary["valid"] is True
    assert {item["status"] for item in summary["results"]} == {"planned"}


def test_build_agent_acceptance_filters_single_agent() -> None:
    summary = build_agent_acceptance(ROOT / "work_packages.json", agent_ids=["A10"])

    assert summary["agent_count"] == 1
    assert summary["command_count"] == 1
    assert summary["results"][0]["agent_id"] == "A10"
    assert "test_seed_ocr_annotations.py" in summary["results"][0]["command"]


def test_build_agent_acceptance_rejects_unknown_agent() -> None:
    with pytest.raises(ValueError, match="unknown agent"):
        build_agent_acceptance(ROOT / "work_packages.json", agent_ids=["A99"])


def test_safe_acceptance_command_rules() -> None:
    assert is_safe_acceptance_command("python -m pytest tests/test_config.py") is True
    assert is_safe_acceptance_command("pytest tests/test_config.py") is True
    assert (
        is_safe_acceptance_command(
            "python record_observations.py --config config.local.json --out observations --seconds 300 --fps 1"
        )
        is True
    )
    assert (
        is_safe_acceptance_command("python tools/validate_open_source_stack.py --input open_source_stack.json") is True
    )
    assert is_safe_acceptance_command("python -m pytest tests/test_config.py && echo done") is False
    assert is_safe_acceptance_command("python -c \"print('unsafe')\"") is False
    assert is_safe_acceptance_command("powershell Remove-Item file") is False


def test_execute_marks_unsafe_command_without_running(tmp_path: Path) -> None:
    path = write_manifest(tmp_path / "work_packages.json", ["python -m pytest tests/test_config.py && echo unsafe"])

    summary = build_agent_acceptance(path, execute=True)

    assert summary["valid"] is False
    assert summary["results"][0]["status"] == "unsafe"
    assert summary["results"][0]["exit_code"] is None
