from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.export_goal_completion_audit import export_goal_completion_audit, render_markdown
from tools.validate_goal_completion_audit import validate_goal_completion_audit


def write_json(path: Path, data: dict) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path


def repo_audit() -> dict:
    return export_goal_completion_audit(
        architecture_map_path=Path("docs/architecture_execution_map.json"),
        tool_scorecard_path=Path("docs/tool_selection_scorecard.json"),
        work_packages_path=Path("work_packages.json"),
        execution_queue_path=Path("docs/agent_execution_queue.json"),
        project_input_plan_path=Path("docs/project_input_plan.json"),
        project_contracts_path=Path("project_contracts_validation.json"),
    )


def validate_tmp(audit_path: Path, markdown_path: Path) -> dict:
    return validate_goal_completion_audit(
        audit_path=audit_path,
        markdown_path=markdown_path,
        architecture_map_path=ROOT / "docs" / "architecture_execution_map.json",
        tool_scorecard_path=ROOT / "docs" / "tool_selection_scorecard.json",
        work_packages_path=ROOT / "work_packages.json",
        execution_queue_path=ROOT / "docs" / "agent_execution_queue.json",
        project_input_plan_path=ROOT / "docs" / "project_input_plan.json",
        project_contracts_path=ROOT / "project_contracts_validation.json",
    )


def test_validate_goal_completion_audit_accepts_matching_generated_files(tmp_path: Path) -> None:
    audit = repo_audit()
    audit_path = write_json(tmp_path / "goal_completion_audit.json", audit)
    markdown_path = tmp_path / "goal_completion_audit.md"
    markdown_path.write_text(render_markdown(audit), encoding="utf-8")

    summary = validate_tmp(audit_path, markdown_path)

    assert summary["format"] == "goal_completion_audit_validation_v1"
    assert summary["valid"] is True
    assert summary["error_count"] == 0


def test_validate_goal_completion_audit_rejects_stale_top_level_status(tmp_path: Path) -> None:
    audit = repo_audit()
    audit["goal_complete"] = True
    audit_path = write_json(tmp_path / "goal_completion_audit.json", audit)
    markdown_path = tmp_path / "goal_completion_audit.md"
    markdown_path.write_text(render_markdown(audit), encoding="utf-8")

    summary = validate_tmp(audit_path, markdown_path)

    assert summary["valid"] is False
    assert any(issue["code"] == "top_level_goal_complete_mismatch" for issue in summary["issues"])


def test_validate_goal_completion_audit_rejects_stale_requirement_evidence(tmp_path: Path) -> None:
    audit = repo_audit()
    audit["requirements"][0]["evidence"] = ["stale"]
    audit_path = write_json(tmp_path / "goal_completion_audit.json", audit)
    markdown_path = tmp_path / "goal_completion_audit.md"
    markdown_path.write_text(render_markdown(audit), encoding="utf-8")

    summary = validate_tmp(audit_path, markdown_path)

    assert summary["valid"] is False
    assert any(issue["code"] == "requirement_evidence_mismatch" for issue in summary["issues"])


def test_validate_goal_completion_audit_rejects_stale_markdown(tmp_path: Path) -> None:
    audit = repo_audit()
    audit_path = write_json(tmp_path / "goal_completion_audit.json", audit)
    markdown_path = tmp_path / "goal_completion_audit.md"
    markdown_path.write_text("stale markdown\n", encoding="utf-8")

    summary = validate_tmp(audit_path, markdown_path)

    assert summary["valid"] is False
    assert any(issue["code"] == "goal_completion_audit_markdown_mismatch" for issue in summary["issues"])


def test_validate_repo_goal_completion_audit() -> None:
    summary = validate_goal_completion_audit(
        audit_path=ROOT / "docs" / "goal_completion_audit.json",
        markdown_path=ROOT / "docs" / "goal_completion_audit.md",
        architecture_map_path=ROOT / "docs" / "architecture_execution_map.json",
        tool_scorecard_path=ROOT / "docs" / "tool_selection_scorecard.json",
        work_packages_path=ROOT / "work_packages.json",
        execution_queue_path=ROOT / "docs" / "agent_execution_queue.json",
        project_input_plan_path=ROOT / "docs" / "project_input_plan.json",
        project_contracts_path=ROOT / "project_contracts_validation.json",
    )

    assert summary["valid"] is True
