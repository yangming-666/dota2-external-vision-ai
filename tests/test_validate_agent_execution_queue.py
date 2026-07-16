from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.export_project_input_plan import wait_for_recording_readiness_command
from tools.next_project_action import LIVE_READINESS_QUEUE_COMMAND
from tools.validate_agent_execution_queue import validate_agent_execution_queue


def write_json(path: Path, data: dict) -> Path:
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def valid_queue() -> dict:
    ready = {
        "agent_id": "A8",
        "agent_name": "Pipeline/Infra",
        "dispatch_status": "ready",
        "action_kind": "run_pipeline_step",
        "action_status": "ready",
        "priority": 10,
        "target": "check_recording_readiness",
        "command": wait_for_recording_readiness_command(),
        "safe_to_run_with_runner": True,
        "live_required": True,
        "manual_required": False,
    }
    dependency = {
        "agent_id": "A10",
        "agent_name": "HUD OCR",
        "dispatch_status": "waiting",
        "action_kind": "prepare_dependencies",
        "action_status": "ready",
        "priority": 20,
        "target": "A10",
        "command": "python tools/run_ready_agent.py --agent A10 --execute --refresh",
        "safe_to_run_with_runner": True,
        "live_required": False,
        "manual_required": False,
    }
    waiting = {
        "agent_id": "A2",
        "agent_name": "Dataset/Annotation",
        "dispatch_status": "waiting",
        "action_kind": "wait_for_or_prepare_input",
        "action_status": "waiting",
        "priority": 80,
        "target": "observations",
        "command": "python record_observations.py --config config.local.json --out observations --seconds 300 --fps 1",
        "safe_to_run_with_runner": False,
        "live_required": True,
        "manual_required": False,
    }
    return {
        "format": "agent_execution_queue_v1",
        "valid": True,
        "agent_count": 3,
        "ready_count": 2,
        "waiting_count": 1,
        "immediate": [ready, dependency],
        "parallel_groups": [
            {"id": "dependency_prepare", "agent_count": 1, "agents": [dependency]},
            {"id": "local_non_live", "agent_count": 1, "agents": [dependency]},
            {"id": "live_readiness", "agent_count": 1, "agents": [ready]},
        ],
        "waiting": [waiting],
        "recommended_default_command": LIVE_READINESS_QUEUE_COMMAND,
    }


def test_validate_repo_agent_execution_queue() -> None:
    summary = validate_agent_execution_queue(ROOT / "docs" / "agent_execution_queue.json")

    assert summary["format"] == "agent_execution_queue_validation_v1"
    assert summary["valid"] is True
    assert summary["error_count"] == 0


def test_validate_agent_execution_queue_accepts_valid_fixture(tmp_path: Path) -> None:
    summary = validate_agent_execution_queue(write_json(tmp_path / "queue.json", valid_queue()))

    assert summary["valid"] is True
    assert summary["agent_count"] == 3


def test_validate_agent_execution_queue_rejects_default_command_mismatch(tmp_path: Path) -> None:
    data = valid_queue()
    data["recommended_default_command"] = "python wrong.py"

    summary = validate_agent_execution_queue(write_json(tmp_path / "queue.json", data))

    assert summary["valid"] is False
    assert any(issue["code"] == "default_command_mismatch" for issue in summary["issues"])


def test_validate_agent_execution_queue_rejects_live_dependency_group_entry(tmp_path: Path) -> None:
    data = valid_queue()
    data["parallel_groups"][0]["agents"][0]["live_required"] = True

    summary = validate_agent_execution_queue(write_json(tmp_path / "queue.json", data))

    assert summary["valid"] is False
    assert any(issue["code"] == "dependency_group_live_action" for issue in summary["issues"])


def test_validate_agent_execution_queue_rejects_live_readiness_without_auto_configure(tmp_path: Path) -> None:
    data = valid_queue()
    data["immediate"][0]["command"] = "python tools/run_ready_agent.py --agent A8 --execute --refresh"
    data["parallel_groups"][2]["agents"][0]["command"] = data["immediate"][0]["command"]
    data["recommended_default_command"] = LIVE_READINESS_QUEUE_COMMAND

    summary = validate_agent_execution_queue(write_json(tmp_path / "queue.json", data))

    assert summary["valid"] is False
    assert any(issue["code"] == "live_readiness_missing_auto_configure" for issue in summary["issues"])
