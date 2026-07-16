from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.export_tool_selection_decisions import export_tool_selection_decisions, render_markdown


def test_export_tool_selection_decisions_summarizes_selected_tools() -> None:
    summary = export_tool_selection_decisions(ROOT / "docs" / "tool_selection_scorecard.json")
    by_id = {entry["subsystem_id"]: entry for entry in summary["entries"]}

    assert summary["format"] == "tool_selection_decisions_v1"
    assert summary["valid"] is True
    assert summary["policy"]["license_metadata_advisory_only"] is True
    assert by_id["world_detection"]["selected_tool"] == "RF-DETR"
    assert by_id["world_detection"]["license_influence"] == "none_advisory_only"
    assert by_id["world_detection"]["adoption_gate"]["status"] == "wait_for_project_inputs"
    assert by_id["capture"]["score_margin"] >= 0
    assert by_id["capture"]["top_alternatives"][0]["tool"] == "Pillow ImageGrab"


def test_tool_selection_decisions_markdown_contains_agent_table() -> None:
    text = render_markdown(export_tool_selection_decisions(ROOT / "docs" / "tool_selection_scorecard.json"))

    assert "# Tool Selection Decisions" in text
    assert "| Owner | Subsystem | Selected Tool | Score | Margin | Gate | Top Alternatives |" in text
    assert "none_advisory_only" in text


def test_export_tool_selection_decisions_requires_scorecard_format(tmp_path: Path) -> None:
    path = tmp_path / "scorecard.json"
    path.write_text(json.dumps({"format": "wrong"}), encoding="utf-8")

    with pytest.raises(ValueError, match="tool_selection_scorecard_v1"):
        export_tool_selection_decisions(path)
