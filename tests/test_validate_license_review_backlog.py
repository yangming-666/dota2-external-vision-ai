from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.export_license_review_backlog import export_license_review_backlog, render_markdown  # noqa: E402
from tools.validate_license_review_backlog import validate_license_review_backlog  # noqa: E402


def write_json(path: Path, data: dict) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path


def generated_backlog() -> dict:
    return export_license_review_backlog(Path("dependency_decisions.json"))


def test_validate_repo_license_review_backlog() -> None:
    summary = validate_license_review_backlog(
        backlog_path=ROOT / "docs" / "license_review_backlog.json",
        markdown_path=ROOT / "docs" / "license_review_backlog.md",
        dependency_decisions_path=ROOT / "dependency_decisions.json",
    )

    assert summary["format"] == "license_review_backlog_validation_v1"
    assert summary["valid"] is True
    assert summary["error_count"] == 0


def test_validate_license_review_backlog_accepts_matching_generated_files(tmp_path: Path) -> None:
    backlog = generated_backlog()
    backlog_path = write_json(tmp_path / "license_review_backlog.json", backlog)
    markdown_path = tmp_path / "license_review_backlog.md"
    markdown_path.write_text(render_markdown(backlog), encoding="utf-8")

    summary = validate_license_review_backlog(
        backlog_path=backlog_path,
        markdown_path=markdown_path,
        dependency_decisions_path=ROOT / "dependency_decisions.json",
    )

    assert summary["valid"] is True


def test_validate_license_review_backlog_rejects_runtime_blocking_license_entry(tmp_path: Path) -> None:
    backlog = generated_backlog()
    backlog["entries"][0]["blocks_runtime_adoption"] = True
    backlog_path = write_json(tmp_path / "license_review_backlog.json", backlog)
    markdown_path = tmp_path / "license_review_backlog.md"
    markdown_path.write_text(render_markdown(generated_backlog()), encoding="utf-8")

    summary = validate_license_review_backlog(
        backlog_path=backlog_path,
        markdown_path=markdown_path,
        dependency_decisions_path=ROOT / "dependency_decisions.json",
    )

    assert summary["valid"] is False
    assert any(issue["code"] == "license_review_entries_mismatch" for issue in summary["issues"])
    assert any(issue["code"] == "license_review_blocks_runtime" for issue in summary["issues"])


def test_validate_license_review_backlog_rejects_stale_markdown(tmp_path: Path) -> None:
    backlog = generated_backlog()
    backlog_path = write_json(tmp_path / "license_review_backlog.json", backlog)
    markdown_path = tmp_path / "license_review_backlog.md"
    markdown_path.write_text("stale\n", encoding="utf-8")

    summary = validate_license_review_backlog(
        backlog_path=backlog_path,
        markdown_path=markdown_path,
        dependency_decisions_path=ROOT / "dependency_decisions.json",
    )

    assert summary["valid"] is False
    assert any(issue["code"] == "license_review_markdown_mismatch" for issue in summary["issues"])
