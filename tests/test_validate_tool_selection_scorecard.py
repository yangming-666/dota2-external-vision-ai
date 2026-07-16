from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.validate_tool_selection_scorecard import validate_tool_selection_scorecard  # noqa: E402


def write_json(path: Path, data: dict) -> Path:
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def candidate(tool: str, score: int) -> dict:
    return {
        "tool": tool,
        "source": "recommended",
        "role": "test_role",
        "why": f"Why {tool} is being considered.",
        "verification": ["accuracy", "latency"],
        "scores": {
            "technical_fit": score,
            "availability": score,
            "project_timing": score,
            "risk_fit": score,
            "source_fit": score,
        },
        "final_score": score,
        "recommendation_status": "adopt_or_keep",
    }


def scorecard(*candidates: dict, selected_tool: str = "A", selected_score: int = 90) -> dict:
    return {
        "format": "tool_selection_scorecard_v1",
        "valid": True,
        "subsystem_count": 1,
        "entries": [
            {
                "subsystem_id": "capture",
                "owner": "A1",
                "selected_tool": selected_tool,
                "selected_score": selected_score,
                "candidates": list(candidates),
            }
        ],
    }


def test_validate_repo_tool_selection_scorecard() -> None:
    summary = validate_tool_selection_scorecard(ROOT / "docs" / "tool_selection_scorecard.json")

    assert summary["format"] == "tool_selection_scorecard_validation_v1"
    assert summary["valid"] is True
    assert summary["entry_count"] == 12
    assert summary["error_count"] == 0


def test_validate_tool_selection_scorecard_rejects_single_candidate(tmp_path: Path) -> None:
    path = write_json(tmp_path / "scorecard.json", scorecard(candidate("A", 90)))

    summary = validate_tool_selection_scorecard(path)

    assert summary["valid"] is False
    assert any(issue["code"] == "entry_needs_candidate_comparison" for issue in summary["issues"])


def test_validate_tool_selection_scorecard_rejects_non_top_selected_tool(tmp_path: Path) -> None:
    path = write_json(
        tmp_path / "scorecard.json",
        scorecard(candidate("A", 80), candidate("B", 90), selected_tool="A", selected_score=80),
    )

    summary = validate_tool_selection_scorecard(path)

    assert summary["valid"] is False
    assert any(issue["code"] == "selected_tool_not_top_ranked" for issue in summary["issues"])


def test_validate_tool_selection_scorecard_rejects_incomplete_scores(tmp_path: Path) -> None:
    broken = candidate("A", 90)
    broken["scores"].pop("risk_fit")
    path = write_json(tmp_path / "scorecard.json", scorecard(broken, candidate("B", 80)))

    summary = validate_tool_selection_scorecard(path)

    assert summary["valid"] is False
    assert any(issue["code"] == "candidate_missing_score_keys" for issue in summary["issues"])
