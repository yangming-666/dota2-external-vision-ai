from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.export_tool_selection_decisions import export_tool_selection_decisions, render_markdown
from tools.validate_tool_selection_decisions import validate_tool_selection_decisions


def write_json(path: Path, data: dict) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path


def test_validate_tool_selection_decisions_accepts_matching_files(tmp_path: Path) -> None:
    summary = export_tool_selection_decisions(ROOT / "docs" / "tool_selection_scorecard.json")
    decisions_path = write_json(tmp_path / "tool_selection_decisions.json", summary)
    markdown_path = tmp_path / "tool_selection_decisions.md"
    markdown_path.write_text(render_markdown(summary), encoding="utf-8")

    validation = validate_tool_selection_decisions(
        decisions_path=decisions_path,
        markdown_path=markdown_path,
        scorecard_path=ROOT / "docs" / "tool_selection_scorecard.json",
    )

    assert validation["format"] == "tool_selection_decisions_validation_v1"
    assert validation["valid"] is True
    assert validation["error_count"] == 0


def test_validate_tool_selection_decisions_rejects_stale_selected_tool(tmp_path: Path) -> None:
    summary = export_tool_selection_decisions(ROOT / "docs" / "tool_selection_scorecard.json")
    summary["entries"][0]["selected_tool"] = "stale"
    decisions_path = write_json(tmp_path / "tool_selection_decisions.json", summary)
    markdown_path = tmp_path / "tool_selection_decisions.md"
    markdown_path.write_text(render_markdown(summary), encoding="utf-8")

    validation = validate_tool_selection_decisions(
        decisions_path=decisions_path,
        markdown_path=markdown_path,
        scorecard_path=ROOT / "docs" / "tool_selection_scorecard.json",
    )

    assert validation["valid"] is False
    assert any(issue["code"] == "entry_selected_tool_mismatch" for issue in validation["issues"])


def test_validate_tool_selection_decisions_rejects_license_influence(tmp_path: Path) -> None:
    summary = export_tool_selection_decisions(ROOT / "docs" / "tool_selection_scorecard.json")
    summary["entries"][0]["license_influence"] = "ranking_blocker"
    decisions_path = write_json(tmp_path / "tool_selection_decisions.json", summary)
    markdown_path = tmp_path / "tool_selection_decisions.md"
    markdown_path.write_text(render_markdown(summary), encoding="utf-8")

    validation = validate_tool_selection_decisions(
        decisions_path=decisions_path,
        markdown_path=markdown_path,
        scorecard_path=ROOT / "docs" / "tool_selection_scorecard.json",
    )

    assert validation["valid"] is False
    assert any(issue["code"] == "entry_license_influence_mismatch" for issue in validation["issues"])


def test_validate_tool_selection_decisions_rejects_stale_markdown(tmp_path: Path) -> None:
    summary = export_tool_selection_decisions(ROOT / "docs" / "tool_selection_scorecard.json")
    decisions_path = write_json(tmp_path / "tool_selection_decisions.json", summary)
    markdown_path = tmp_path / "tool_selection_decisions.md"
    markdown_path.write_text("stale markdown\n", encoding="utf-8")

    validation = validate_tool_selection_decisions(
        decisions_path=decisions_path,
        markdown_path=markdown_path,
        scorecard_path=ROOT / "docs" / "tool_selection_scorecard.json",
    )

    assert validation["valid"] is False
    assert any(issue["code"] == "tool_selection_decisions_markdown_mismatch" for issue in validation["issues"])


def test_validate_repo_tool_selection_decisions() -> None:
    validation = validate_tool_selection_decisions(
        decisions_path=ROOT / "docs" / "tool_selection_decisions.json",
        markdown_path=ROOT / "docs" / "tool_selection_decisions.md",
        scorecard_path=ROOT / "docs" / "tool_selection_scorecard.json",
    )

    assert validation["valid"] is True
