from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.export_agent_backlog import export_agent_backlog, render_markdown  # noqa: E402
from tools.plan_offline_pipeline import PipelinePaths  # noqa: E402
from tools.validate_agent_backlog import validate_agent_backlog  # noqa: E402


def write_json(path: Path, data: dict) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path


def repo_paths(root: Path | None = None) -> PipelinePaths:
    if root is None:
        return PipelinePaths(
            config=Path("config.local.json"),
            observations_dir=Path("observations"),
            dataset_dir=Path("dataset"),
        )
    return PipelinePaths(
        config=root / "config.local.json",
        observations_dir=root / "observations",
        dataset_dir=root / "dataset",
    )


def generated_backlog() -> dict:
    return export_agent_backlog(
        ROOT / "work_packages.json",
        ROOT / "open_source_stack.json",
        ROOT / "dependency_decisions.json",
        repo_paths(),
    )


def test_validate_repo_agent_backlog() -> None:
    summary = validate_agent_backlog(
        backlog_path=ROOT / "docs" / "agent_backlog.json",
        markdown_path=ROOT / "docs" / "agent_backlog.md",
        work_packages_path=ROOT / "work_packages.json",
        open_source_stack_path=ROOT / "open_source_stack.json",
        dependency_decisions_path=ROOT / "dependency_decisions.json",
        pipeline_paths=repo_paths(),
    )

    assert summary["format"] == "agent_backlog_validation_v1"
    assert summary["valid"] is True
    assert summary["error_count"] == 0


def test_validate_agent_backlog_accepts_matching_generated_files(tmp_path: Path) -> None:
    backlog = generated_backlog()
    backlog_path = write_json(tmp_path / "agent_backlog.json", backlog)
    markdown_path = tmp_path / "agent_backlog.md"
    markdown_path.write_text(render_markdown(backlog), encoding="utf-8")

    summary = validate_agent_backlog(
        backlog_path=backlog_path,
        markdown_path=markdown_path,
        work_packages_path=ROOT / "work_packages.json",
        open_source_stack_path=ROOT / "open_source_stack.json",
        dependency_decisions_path=ROOT / "dependency_decisions.json",
        pipeline_paths=repo_paths(),
    )

    assert summary["valid"] is True


def test_validate_agent_backlog_rejects_stale_task_count(tmp_path: Path) -> None:
    backlog = generated_backlog()
    backlog["task_count"] = 0
    backlog_path = write_json(tmp_path / "agent_backlog.json", backlog)
    markdown_path = tmp_path / "agent_backlog.md"
    markdown_path.write_text(render_markdown(generated_backlog()), encoding="utf-8")

    summary = validate_agent_backlog(
        backlog_path=backlog_path,
        markdown_path=markdown_path,
        work_packages_path=ROOT / "work_packages.json",
        open_source_stack_path=ROOT / "open_source_stack.json",
        dependency_decisions_path=ROOT / "dependency_decisions.json",
        pipeline_paths=repo_paths(),
    )

    assert summary["valid"] is False
    assert any(issue["code"] == "backlog_task_count_mismatch" for issue in summary["issues"])


def test_validate_agent_backlog_rejects_stale_markdown(tmp_path: Path) -> None:
    backlog = generated_backlog()
    backlog_path = write_json(tmp_path / "agent_backlog.json", backlog)
    markdown_path = tmp_path / "agent_backlog.md"
    markdown_path.write_text("stale\n", encoding="utf-8")

    summary = validate_agent_backlog(
        backlog_path=backlog_path,
        markdown_path=markdown_path,
        work_packages_path=ROOT / "work_packages.json",
        open_source_stack_path=ROOT / "open_source_stack.json",
        dependency_decisions_path=ROOT / "dependency_decisions.json",
        pipeline_paths=repo_paths(),
    )

    assert summary["valid"] is False
    assert any(issue["code"] == "agent_backlog_markdown_mismatch" for issue in summary["issues"])
