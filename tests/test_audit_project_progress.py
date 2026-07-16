from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tests.test_plan_offline_pipeline import touch  # noqa: E402
from tools.audit_project_progress import audit_project_progress, render_markdown  # noqa: E402
from tools.plan_offline_pipeline import PipelinePaths  # noqa: E402


def test_audit_project_progress_reports_agents_subsystems_and_pipeline(tmp_path: Path) -> None:
    paths = PipelinePaths(
        config=tmp_path / "config.local.json",
        environment_check=tmp_path / "environment_check.json",
        recording_readiness=tmp_path / "recording_readiness.json",
        readiness_auto_configure=tmp_path / "readiness_auto_configure.json",
        observations_dir=tmp_path / "observations",
        dataset_dir=tmp_path / "dataset",
    )
    touch(paths.config)

    summary = audit_project_progress(
        ROOT / "work_packages.json",
        ROOT / "open_source_stack.json",
        ROOT / "dependency_decisions.json",
        paths,
    )

    assert summary["format"] == "project_progress_audit_v1"
    assert summary["valid"] is True
    assert summary["agent_count"] == 10
    assert summary["subsystem_count"] == 12
    assert "auto_configure_readiness" in summary["next_ready"]
    by_id = {agent["id"]: agent for agent in summary["agents"]}
    assert by_id["A8"]["ready_steps"]
    assert by_id["A2"]["blocked_steps"]
    assert by_id["A3"]["dependency_blockers"]

    markdown = render_markdown(summary)
    assert "# Project Progress Audit" in markdown
    assert "| Agent | Subsystems | Deliverables | Ready Steps | Blocked Steps | Dependency Blockers |" in markdown
    assert "A8 Pipeline/Infra" in markdown


def test_audit_project_progress_rejects_unknown_subsystem_owner(tmp_path: Path) -> None:
    work = tmp_path / "work_packages.json"
    stack = tmp_path / "open_source_stack.json"
    decisions = tmp_path / "dependency_decisions.json"
    work.write_text(
        json.dumps(
            {
                "format": "agent_work_packages_v1",
                "packages": [
                    {
                        "id": "A1",
                        "name": "Agent",
                        "status": "in_progress",
                        "scope": "scope",
                        "owned_paths": ["x.py"],
                        "not_responsible_for": ["none"],
                        "open_source_stack": ["tool"],
                        "deliverables": ["deliverable"],
                        "acceptance_commands": ["python -m pytest tests/test_config.py"],
                        "safety_boundary": ["dry_run_by_default"],
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    stack.write_text(
        json.dumps(
            {
                "format": "open_source_stack_v1",
                "subsystems": [
                    {
                        "id": "capture",
                        "owner": "A99",
                        "name": "Capture",
                        "primary_tools": ["mss"],
                        "do_not_build": ["custom capture"],
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    decisions.write_text(json.dumps({"format": "dependency_decisions_v1", "decisions": []}), encoding="utf-8")

    summary = audit_project_progress(work, stack, decisions, PipelinePaths(config=tmp_path / "config.local.json"))

    assert summary["valid"] is False
    assert any(issue["code"] == "subsystem_unknown_owner" for issue in summary["issues"])
