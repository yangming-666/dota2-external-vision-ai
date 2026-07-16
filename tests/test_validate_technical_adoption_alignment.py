from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.validate_technical_adoption_alignment import validate_technical_adoption_alignment  # noqa: E402


def write_json(path: Path, data: dict) -> Path:
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def scorecard(tool: str = "RapidOCR") -> dict:
    return {
        "format": "tool_selection_scorecard_v1",
        "entries": [
            {
                "subsystem_id": "hud_ocr",
                "selected_tool": tool,
                "selected_status": "wait_for_project_inputs",
                "candidates": [{"tool": tool, "role": "primary_ocr_engine"}],
            },
            {
                "subsystem_id": "event_bus",
                "selected_tool": "asyncio",
                "selected_status": "defer",
                "candidates": [{"tool": "asyncio", "role": "stdlib_event_loop_baseline"}],
            },
        ],
    }


def technical_selection(tool: str = "RapidOCR") -> dict:
    return {
        "format": "technical_selection_backlog_v1",
        "entries": [
            {
                "subsystem_id": "hud_ocr",
                "recommended_first_tool": tool,
            },
            {
                "subsystem_id": "event_bus",
                "recommended_first_tool": "NATS JetStream",
            },
        ],
    }


def technical_adoption(tool: str = "RapidOCR") -> dict:
    return {
        "format": "agent_technical_adoption_plan_v1",
        "actions": [
            {
                "subsystem_id": "hud_ocr",
                "recommended_first_tool": tool,
                "status": "waiting_for_project_inputs",
                "verification_commands": ["python tools/export_ocr_predictions.py --allow-missing-engine"],
            },
            {
                "subsystem_id": "event_bus",
                "recommended_first_tool": "NATS JetStream",
                "status": "deferred",
                "verification_commands": [],
            },
        ],
    }


def test_validate_repo_technical_adoption_alignment() -> None:
    summary = validate_technical_adoption_alignment(
        ROOT / "docs" / "tool_selection_scorecard.json",
        ROOT / "docs" / "technical_selection_backlog.json",
        ROOT / "docs" / "agent_technical_adoption_plan.json",
    )

    assert summary["format"] == "technical_adoption_alignment_validation_v1"
    assert summary["valid"] is True
    assert summary["error_count"] == 0


def test_validate_technical_adoption_alignment_rejects_fallback_as_primary(tmp_path: Path) -> None:
    summary = validate_technical_adoption_alignment(
        write_json(tmp_path / "scorecard.json", scorecard("RapidOCR")),
        write_json(tmp_path / "technical_selection.json", technical_selection("RapidOCR")),
        write_json(tmp_path / "technical_adoption.json", technical_adoption("PaddleOCR")),
    )

    assert summary["valid"] is False
    assert summary["issues"][0]["code"] == "technical_adoption_tool_mismatch"
    assert summary["issues"][0]["subsystem_id"] == "hud_ocr"


def test_validate_technical_adoption_alignment_rejects_unprofiled_selected_tool(tmp_path: Path) -> None:
    raw_scorecard = scorecard("RapidOCR")
    raw_scorecard["entries"][0]["candidates"][0]["role"] = "unprofiled_candidate"

    summary = validate_technical_adoption_alignment(
        write_json(tmp_path / "scorecard.json", raw_scorecard),
        write_json(tmp_path / "technical_selection.json", technical_selection("RapidOCR")),
        write_json(tmp_path / "technical_adoption.json", technical_adoption("RapidOCR")),
    )

    assert summary["valid"] is False
    assert any(issue["code"] == "selected_tool_unprofiled" for issue in summary["issues"])


def test_validate_technical_adoption_alignment_rejects_important_unprofiled_candidate(tmp_path: Path) -> None:
    raw_scorecard = scorecard("RapidOCR")
    raw_scorecard["entries"][0]["candidates"].append(
        {
            "tool": "PaddleOCR",
            "source": "recommended",
            "role": "unprofiled_candidate",
            "recommendation_status": "wait_for_project_inputs",
        }
    )

    summary = validate_technical_adoption_alignment(
        write_json(tmp_path / "scorecard.json", raw_scorecard),
        write_json(tmp_path / "technical_selection.json", technical_selection("RapidOCR")),
        write_json(tmp_path / "technical_adoption.json", technical_adoption("RapidOCR")),
    )

    assert summary["valid"] is False
    assert any(issue["code"] == "important_candidate_unprofiled" for issue in summary["issues"])


def test_validate_technical_adoption_alignment_ignores_deferred_scorecard_entries(tmp_path: Path) -> None:
    summary = validate_technical_adoption_alignment(
        write_json(tmp_path / "scorecard.json", scorecard()),
        write_json(tmp_path / "technical_selection.json", technical_selection()),
        write_json(tmp_path / "technical_adoption.json", technical_adoption()),
    )

    assert summary["valid"] is True


def test_validate_technical_adoption_alignment_rejects_missing_verification_command(tmp_path: Path) -> None:
    raw_adoption = technical_adoption("RapidOCR")
    raw_adoption["actions"][0]["verification_commands"] = []

    summary = validate_technical_adoption_alignment(
        write_json(tmp_path / "scorecard.json", scorecard("RapidOCR")),
        write_json(tmp_path / "technical_selection.json", technical_selection("RapidOCR")),
        write_json(tmp_path / "technical_adoption.json", raw_adoption),
    )

    assert summary["valid"] is False
    assert any(issue["code"] == "technical_adoption_missing_verification_command" for issue in summary["issues"])
