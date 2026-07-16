from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.validate_agent_dispatch import validate_agent_dispatch  # noqa: E402


def write_json(path: Path, data: dict) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path


def valid_dispatch() -> dict:
    return {
        "format": "agent_dispatch_board_v1",
        "agent_count": 1,
        "status_counts": {"ready": 1},
        "next_ready_agents": ["A8"],
        "agents": [
            {
                "id": "A8",
                "name": "Pipeline/Infra",
                "package_status": "in_progress",
                "dispatch_status": "ready",
                "briefing_path": "docs/agent_briefings/A8_briefing.json",
                "pipeline_counts": {"done": 0, "ready": 1, "blocked": 0},
                "ready_pipeline_steps": [
                    {
                        "id": "environment_check",
                        "description": "Check local environment.",
                        "command": "python tools/check_environment.py",
                    }
                ],
                "acceptance": {
                    "command_count": 1,
                    "safe_command_count": 1,
                    "commands": [
                        {
                            "command": "python -m pytest tests/test_config.py",
                            "safe_to_execute": True,
                            "status": "planned",
                        }
                    ],
                },
            }
        ],
    }


def test_validate_repo_agent_dispatch() -> None:
    summary = validate_agent_dispatch(ROOT / "docs" / "agent_dispatch.json")

    assert summary["format"] == "agent_dispatch_validation_v1"
    assert summary["valid"] is True
    assert summary["agent_count"] == 10
    assert summary["error_count"] == 0


def test_validate_agent_dispatch_accepts_valid_manifest(tmp_path: Path) -> None:
    path = write_json(tmp_path / "agent_dispatch.json", valid_dispatch())

    summary = validate_agent_dispatch(path)

    assert summary["valid"] is True


def test_validate_agent_dispatch_rejects_ready_agent_without_steps(tmp_path: Path) -> None:
    data = valid_dispatch()
    data["agents"][0]["ready_pipeline_steps"] = []
    path = write_json(tmp_path / "agent_dispatch.json", data)

    summary = validate_agent_dispatch(path)
    codes = {item["code"] for item in summary["issues"]}

    assert summary["valid"] is False
    assert "dispatch_ready_without_steps" in codes


def test_validate_agent_dispatch_rejects_stale_acceptance_safe_count(tmp_path: Path) -> None:
    data = valid_dispatch()
    data["agents"][0]["acceptance"]["safe_command_count"] = 0
    path = write_json(tmp_path / "agent_dispatch.json", data)

    summary = validate_agent_dispatch(path)
    codes = {item["code"] for item in summary["issues"]}

    assert summary["valid"] is False
    assert "dispatch_acceptance_safe_count_mismatch" in codes
