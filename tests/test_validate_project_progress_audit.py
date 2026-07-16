from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.audit_project_progress import audit_project_progress, render_markdown  # noqa: E402
from tools.plan_offline_pipeline import PipelinePaths  # noqa: E402
from tools.validate_project_progress_audit import validate_project_progress_audit  # noqa: E402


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


def generated_audit() -> dict:
    return audit_project_progress(
        Path("work_packages.json"),
        Path("open_source_stack.json"),
        Path("dependency_decisions.json"),
        repo_paths(),
    )


def test_validate_repo_project_progress_audit() -> None:
    summary = validate_project_progress_audit(
        audit_path=ROOT / "docs" / "project_progress_audit.json",
        markdown_path=ROOT / "docs" / "project_progress_audit.md",
        work_packages_path=ROOT / "work_packages.json",
        open_source_stack_path=ROOT / "open_source_stack.json",
        dependency_decisions_path=ROOT / "dependency_decisions.json",
        pipeline_paths=repo_paths(),
    )

    assert summary["format"] == "project_progress_audit_validation_v1"
    assert summary["valid"] is True
    assert summary["error_count"] == 0


def test_validate_project_progress_audit_accepts_matching_generated_files(tmp_path: Path) -> None:
    audit = generated_audit()
    audit_path = write_json(tmp_path / "project_progress_audit.json", audit)
    markdown_path = tmp_path / "project_progress_audit.md"
    markdown_path.write_text(render_markdown(audit), encoding="utf-8")

    summary = validate_project_progress_audit(
        audit_path=audit_path,
        markdown_path=markdown_path,
        work_packages_path=ROOT / "work_packages.json",
        open_source_stack_path=ROOT / "open_source_stack.json",
        dependency_decisions_path=ROOT / "dependency_decisions.json",
        pipeline_paths=repo_paths(),
    )

    assert summary["valid"] is True


def test_validate_project_progress_audit_rejects_stale_next_ready(tmp_path: Path) -> None:
    audit = generated_audit()
    audit["next_ready"] = []
    audit_path = write_json(tmp_path / "project_progress_audit.json", audit)
    markdown_path = tmp_path / "project_progress_audit.md"
    markdown_path.write_text(render_markdown(generated_audit()), encoding="utf-8")

    summary = validate_project_progress_audit(
        audit_path=audit_path,
        markdown_path=markdown_path,
        work_packages_path=ROOT / "work_packages.json",
        open_source_stack_path=ROOT / "open_source_stack.json",
        dependency_decisions_path=ROOT / "dependency_decisions.json",
        pipeline_paths=repo_paths(),
    )

    assert summary["valid"] is False
    assert any(issue["code"] == "project_progress_next_ready_mismatch" for issue in summary["issues"])


def test_validate_project_progress_audit_rejects_stale_markdown(tmp_path: Path) -> None:
    audit = generated_audit()
    audit_path = write_json(tmp_path / "project_progress_audit.json", audit)
    markdown_path = tmp_path / "project_progress_audit.md"
    markdown_path.write_text("stale\n", encoding="utf-8")

    summary = validate_project_progress_audit(
        audit_path=audit_path,
        markdown_path=markdown_path,
        work_packages_path=ROOT / "work_packages.json",
        open_source_stack_path=ROOT / "open_source_stack.json",
        dependency_decisions_path=ROOT / "dependency_decisions.json",
        pipeline_paths=repo_paths(),
    )

    assert summary["valid"] is False
    assert any(issue["code"] == "project_progress_audit_markdown_mismatch" for issue in summary["issues"])
