from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.export_tool_selection_scorecard import export_tool_selection_scorecard, render_markdown  # noqa: E402


def test_tool_selection_scorecard_ranks_known_primary_tools() -> None:
    summary = export_tool_selection_scorecard(ROOT / "dependency_matrix.json")
    by_id = {entry["subsystem_id"]: entry for entry in summary["entries"]}

    assert summary["format"] == "tool_selection_scorecard_v1"
    assert summary["valid"] is True
    assert by_id["hud_ocr"]["selected_tool"] == "RapidOCR"
    assert by_id["world_detection"]["selected_tool"] == "RF-DETR"
    assert by_id["tracking"]["selected_tool"] == "Norfair"
    assert by_id["capture"]["selected_tool"] == "mss"
    assert by_id["annotation_dataset"]["selected_tool"] == "CVAT"
    assert by_id["hud_ocr"]["selected_status"] == "wait_for_project_inputs"


def test_tool_selection_scorecard_scores_available_infra_tools() -> None:
    summary = export_tool_selection_scorecard(ROOT / "dependency_matrix.json")
    by_id = {entry["subsystem_id"]: entry for entry in summary["entries"]}
    pipeline = by_id["pipeline_infra"]

    assert pipeline["selected_tool"] == "ruff"
    assert pipeline["selected_status"] == "adopt_or_keep"
    assert pipeline["selected_score"] >= 80


def selected_candidate(entry: dict) -> dict:
    selected_tool = entry["selected_tool"]
    return next(candidate for candidate in entry["candidates"] if candidate["tool"] == selected_tool)


def test_tool_selection_scorecard_profiles_all_selected_tools() -> None:
    summary = export_tool_selection_scorecard(ROOT / "dependency_matrix.json")
    by_id = {entry["subsystem_id"]: entry for entry in summary["entries"]}

    unprofiled = [
        entry["subsystem_id"]
        for entry in summary["entries"]
        if selected_candidate(entry)["role"] == "unprofiled_candidate"
    ]

    assert unprofiled == []
    assert selected_candidate(by_id["capture"])["role"] == "primary_window_capture_backend"
    assert selected_candidate(by_id["annotation_dataset"])["role"] == "primary_annotation_platform"
    assert selected_candidate(by_id["event_bus"])["role"] == "stdlib_event_loop_baseline"
    assert selected_candidate(by_id["state_fusion"])["role"] == "state_schema_baseline"


def test_tool_selection_scorecard_profiles_important_candidates() -> None:
    summary = export_tool_selection_scorecard(ROOT / "dependency_matrix.json")

    unprofiled = [
        (entry["subsystem_id"], candidate["tool"])
        for entry in summary["entries"]
        for candidate in entry["candidates"]
        if candidate["role"] == "unprofiled_candidate"
        and (candidate["source"] == "recommended" or candidate["recommendation_status"] == "adopt_or_keep")
    ]

    assert unprofiled == []


def test_tool_selection_scorecard_markdown_contains_table() -> None:
    markdown = render_markdown(export_tool_selection_scorecard(ROOT / "dependency_matrix.json"))

    assert "# Tool Selection Scorecard" in markdown
    assert "| Owner | Subsystem | Selected Tool | Score | Status | Top Alternatives |" in markdown
    assert "RF-DETR" in markdown


def test_tool_selection_scorecard_requires_dependency_matrix_format(tmp_path: Path) -> None:
    path = tmp_path / "dependency_matrix.json"
    path.write_text(json.dumps({"format": "wrong"}), encoding="utf-8")

    with pytest.raises(ValueError, match="dependency_capability_matrix_v1"):
        export_tool_selection_scorecard(path)
