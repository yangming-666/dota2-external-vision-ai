from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.validate_agent_acceptance_run import validate_agent_acceptance_run  # noqa: E402


def write_json(path: Path, data: dict) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return path


def work_packages(path: Path) -> Path:
    return write_json(
        path,
        {
            "format": "agent_work_packages_v1",
            "packages": [
                {
                    "id": "A1",
                    "name": "Capture/HUD",
                    "acceptance_commands": ["python -m pytest tests/test_a.py"],
                },
                {
                    "id": "A2",
                    "name": "Dataset/Annotation",
                    "acceptance_commands": [
                        "python -m pytest tests/test_b.py",
                        "python tools/validate_open_source_stack.py --input open_source_stack.json",
                    ],
                },
            ],
        },
    )


def acceptance_run(path: Path) -> Path:
    return write_json(
        path,
        {
            "format": "agent_execution_queue_run_v1",
            "valid": True,
            "execute": True,
            "group": "acceptance_validation",
            "selected_count": 2,
            "results": [
                {
                    "agent_id": "A1",
                    "valid": True,
                    "result": {
                        "format": "agent_acceptance_plan_v1",
                        "valid": True,
                        "command_count": 1,
                        "results": [
                            {
                                "command": "python -m pytest tests/test_a.py",
                                "safe_to_execute": True,
                                "status": "passed",
                                "exit_code": 0,
                            }
                        ],
                    },
                },
                {
                    "agent_id": "A2",
                    "valid": True,
                    "result": {
                        "format": "agent_acceptance_plan_v1",
                        "valid": True,
                        "command_count": 2,
                        "results": [
                            {
                                "command": "python -m pytest tests/test_b.py",
                                "safe_to_execute": True,
                                "status": "passed",
                                "exit_code": 0,
                            },
                            {
                                "command": "python tools/validate_open_source_stack.py --input open_source_stack.json",
                                "safe_to_execute": True,
                                "status": "passed",
                                "exit_code": 0,
                            },
                        ],
                    },
                },
            ],
        },
    )


def test_validate_agent_acceptance_run_accepts_matching_executed_result(tmp_path: Path) -> None:
    summary = validate_agent_acceptance_run(
        acceptance_run(tmp_path / "run.json"),
        work_packages(tmp_path / "work_packages.json"),
    )

    assert summary["format"] == "agent_acceptance_run_validation_v1"
    assert summary["valid"] is True
    assert summary["expected_agent_count"] == 2
    assert summary["covered_agent_count"] == 2
    assert summary["expected_command_count"] == 3
    assert summary["passed_command_count"] == 3
    assert summary["error_count"] == 0


def test_validate_agent_acceptance_run_rejects_missing_agent(tmp_path: Path) -> None:
    run = json.loads(acceptance_run(tmp_path / "run.json").read_text(encoding="utf-8"))
    run["results"] = run["results"][:1]
    run_path = write_json(tmp_path / "missing_agent.json", run)

    summary = validate_agent_acceptance_run(run_path, work_packages(tmp_path / "work_packages.json"))

    assert summary["valid"] is False
    assert any(issue["code"] == "missing_agent_result" and issue["agent_id"] == "A2" for issue in summary["issues"])


def test_validate_agent_acceptance_run_rejects_failed_command(tmp_path: Path) -> None:
    run = json.loads(acceptance_run(tmp_path / "run.json").read_text(encoding="utf-8"))
    run["results"][0]["result"]["results"][0]["status"] = "failed"
    run["results"][0]["result"]["results"][0]["exit_code"] = 1
    run_path = write_json(tmp_path / "failed_command.json", run)

    summary = validate_agent_acceptance_run(run_path, work_packages(tmp_path / "work_packages.json"))

    assert summary["valid"] is False
    codes = {issue["code"] for issue in summary["issues"]}
    assert "command_not_passed" in codes
    assert "command_nonzero_exit" in codes


def test_validate_repo_agent_acceptance_run() -> None:
    summary = validate_agent_acceptance_run(
        ROOT / "agent_acceptance_validation_run.json",
        ROOT / "work_packages.json",
    )

    assert summary["valid"] is True
    assert summary["expected_agent_count"] == 10
    assert summary["covered_agent_count"] == 10
    assert summary["passed_command_count"] == summary["expected_command_count"] == 12
