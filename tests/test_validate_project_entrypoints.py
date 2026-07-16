from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tests.test_next_project_action import paths  # noqa: E402
from tests.test_plan_offline_pipeline import touch  # noqa: E402
from tools.next_project_action import LIVE_READINESS_QUEUE_COMMAND  # noqa: E402
from tools.validate_project_entrypoints import validate_project_entrypoints  # noqa: E402


def write_json(path: Path, data: dict) -> Path:
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def test_validate_project_entrypoints_routes_live_readiness_to_queue(tmp_path: Path) -> None:
    pipeline_paths = paths(tmp_path)
    touch(pipeline_paths.config)

    summary = validate_project_entrypoints(ROOT / "work_packages.json", pipeline_paths)

    assert summary["format"] == "project_entrypoints_validation_v1"
    assert summary["valid"] is True
    assert summary["recommended"]["kind"] == "agent_execution_queue"
    assert summary["recommended"]["command"] == LIVE_READINESS_QUEUE_COMMAND
    assert summary["project_advance_checked"] is True
    assert summary["agent_execution_queue_checked"] is True


def test_validate_project_entrypoints_rejects_stale_project_advance(tmp_path: Path) -> None:
    pipeline_paths = paths(tmp_path)
    touch(pipeline_paths.config)
    stale_advance = write_json(
        tmp_path / "project_advance.json",
        {
            "format": "project_advance_v1",
            "recommended": {
                "kind": "pipeline_step",
                "id": "auto_configure_readiness",
                "command": "python tools/auto_configure_readiness.py --config config.local.json",
                "safe_to_execute": True,
            },
        },
    )

    summary = validate_project_entrypoints(
        ROOT / "work_packages.json",
        pipeline_paths,
        project_advance_path=stale_advance,
        agent_execution_queue_path=None,
    )

    assert summary["valid"] is False
    assert any(
        issue["code"] == "live_readiness_not_routed_to_queue" and issue["source"] == str(stale_advance)
        for issue in summary["issues"]
    )


def test_validate_project_entrypoints_rejects_stale_queue_default(tmp_path: Path) -> None:
    pipeline_paths = paths(tmp_path)
    touch(pipeline_paths.config)
    stale_queue = write_json(
        tmp_path / "agent_execution_queue.json",
        {
            "format": "agent_execution_queue_v1",
            "recommended_default_command": "python tools/auto_configure_readiness.py --config config.local.json",
        },
    )

    summary = validate_project_entrypoints(
        ROOT / "work_packages.json",
        pipeline_paths,
        project_advance_path=None,
        agent_execution_queue_path=stale_queue,
    )

    assert summary["valid"] is False
    assert any(issue["code"] == "queue_default_not_live_readiness_wrapper" for issue in summary["issues"])


def test_validate_repo_project_entrypoints() -> None:
    summary = validate_project_entrypoints(
        ROOT / "work_packages.json",
        paths(ROOT),
    )

    assert summary["valid"] is True
    assert summary["error_count"] == 0
