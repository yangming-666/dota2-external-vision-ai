from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.export_agent_status_report import export_agent_status_report, render_markdown  # noqa: E402
from tools.validate_agent_status_report import validate_agent_status_report  # noqa: E402


def write_json(path: Path, data: dict) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path


def generated_report() -> dict:
    return export_agent_status_report(
        Path("docs/agent_dispatch.json"),
        Path("docs/agent_briefings/manifest.json"),
        Path("docs/agent_handoffs/manifest.json"),
    )


def test_validate_repo_agent_status_report() -> None:
    summary = validate_agent_status_report(
        report_path=ROOT / "docs" / "agent_status_report.json",
        markdown_path=ROOT / "docs" / "agent_status_report.md",
        dispatch_path=ROOT / "docs" / "agent_dispatch.json",
        briefings_path=ROOT / "docs" / "agent_briefings" / "manifest.json",
        handoffs_path=ROOT / "docs" / "agent_handoffs" / "manifest.json",
    )

    assert summary["format"] == "agent_status_report_validation_v1"
    assert summary["valid"] is True
    assert summary["error_count"] == 0


def test_validate_agent_status_report_accepts_matching_generated_files(tmp_path: Path) -> None:
    report = generated_report()
    report_path = write_json(tmp_path / "agent_status_report.json", report)
    markdown_path = tmp_path / "agent_status_report.md"
    markdown_path.write_text(render_markdown(report), encoding="utf-8")

    summary = validate_agent_status_report(
        report_path=report_path,
        markdown_path=markdown_path,
        dispatch_path=ROOT / "docs" / "agent_dispatch.json",
        briefings_path=ROOT / "docs" / "agent_briefings" / "manifest.json",
        handoffs_path=ROOT / "docs" / "agent_handoffs" / "manifest.json",
    )

    assert summary["valid"] is True


def test_validate_agent_status_report_rejects_stale_ready_agents(tmp_path: Path) -> None:
    report = generated_report()
    report["next_ready_agents"] = []
    report_path = write_json(tmp_path / "agent_status_report.json", report)
    markdown_path = tmp_path / "agent_status_report.md"
    markdown_path.write_text(render_markdown(generated_report()), encoding="utf-8")

    summary = validate_agent_status_report(
        report_path=report_path,
        markdown_path=markdown_path,
        dispatch_path=ROOT / "docs" / "agent_dispatch.json",
        briefings_path=ROOT / "docs" / "agent_briefings" / "manifest.json",
        handoffs_path=ROOT / "docs" / "agent_handoffs" / "manifest.json",
    )

    assert summary["valid"] is False
    assert any(issue["code"] == "status_report_next_ready_agents_mismatch" for issue in summary["issues"])


def test_validate_agent_status_report_rejects_stale_markdown(tmp_path: Path) -> None:
    report = generated_report()
    report_path = write_json(tmp_path / "agent_status_report.json", report)
    markdown_path = tmp_path / "agent_status_report.md"
    markdown_path.write_text("stale\n", encoding="utf-8")

    summary = validate_agent_status_report(
        report_path=report_path,
        markdown_path=markdown_path,
        dispatch_path=ROOT / "docs" / "agent_dispatch.json",
        briefings_path=ROOT / "docs" / "agent_briefings" / "manifest.json",
        handoffs_path=ROOT / "docs" / "agent_handoffs" / "manifest.json",
    )

    assert summary["valid"] is False
    assert any(issue["code"] == "agent_status_report_markdown_mismatch" for issue in summary["issues"])
