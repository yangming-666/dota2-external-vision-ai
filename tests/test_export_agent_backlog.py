from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tests.test_plan_offline_pipeline import touch  # noqa: E402
from tools.export_agent_backlog import export_agent_backlog, render_markdown  # noqa: E402
from tools.plan_offline_pipeline import PipelinePaths  # noqa: E402


def paths(tmp_path: Path) -> PipelinePaths:
    return PipelinePaths(
        config=tmp_path / "config.local.json",
        environment_check=tmp_path / "environment_check.json",
        recording_readiness=tmp_path / "recording_readiness.json",
        readiness_auto_configure=tmp_path / "readiness_auto_configure.json",
        observations_dir=tmp_path / "observations",
        dataset_dir=tmp_path / "dataset",
    )


def test_export_agent_backlog_groups_ready_blocked_and_dependency_tasks(tmp_path: Path) -> None:
    pipeline_paths = paths(tmp_path)
    touch(pipeline_paths.config)

    backlog = export_agent_backlog(
        ROOT / "work_packages.json",
        ROOT / "open_source_stack.json",
        ROOT / "dependency_decisions.json",
        pipeline_paths,
    )

    assert backlog["format"] == "agent_backlog_v1"
    assert backlog["valid"] is True
    assert backlog["agent_count"] == 10
    assert backlog["ready_task_count"] >= 1
    by_id = {agent["id"]: agent for agent in backlog["agents"]}
    assert any(task["title"] == "auto_configure_readiness" for task in by_id["A8"]["tasks"])
    assert any(task["kind"] == "blocked_pipeline_step" for task in by_id["A2"]["tasks"])
    assert any(task["kind"] == "dependency_blocker" for task in by_id["A3"]["tasks"])


def test_agent_backlog_markdown_contains_task_table(tmp_path: Path) -> None:
    pipeline_paths = paths(tmp_path)
    touch(pipeline_paths.config)
    backlog = export_agent_backlog(
        ROOT / "work_packages.json",
        ROOT / "open_source_stack.json",
        ROOT / "dependency_decisions.json",
        pipeline_paths,
    )

    markdown = render_markdown(backlog)

    assert "# Agent Backlog" in markdown
    assert "| Agent | Kind | Task | Priority | Detail |" in markdown
    assert "auto_configure_readiness" in markdown
