from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.export_license_review_backlog import (  # noqa: E402
    export_license_review_backlog,
    export_license_review_backlog_from_decisions,
    render_markdown,
)


def test_export_license_review_backlog_from_repo_decisions() -> None:
    backlog = export_license_review_backlog(ROOT / "dependency_decisions.json")
    by_id = {entry["subsystem_id"]: entry for entry in backlog["entries"]}

    assert backlog["format"] == "license_review_backlog_v1"
    assert backlog["valid"] is True
    assert backlog["review_count"] >= 1
    assert by_id["world_detection"]["review_action"] == "review_license"
    assert by_id["world_detection"]["advisory_only"] is True
    assert by_id["world_detection"]["blocks_runtime_adoption"] is False
    assert by_id["world_detection"]["runtime_adoption_allowed"] is True
    assert by_id["world_detection_ultralytics_fallback"]["review_action"] == "advisory_restrictive_review"
    assert by_id["world_detection_ultralytics_fallback"]["priority"] == 100


def test_export_license_review_backlog_tracks_counts_and_steps() -> None:
    decisions = {
        "format": "dependency_decisions_v1",
        "decisions": [
            {
                "subsystem_id": "safe",
                "owner": "A1",
                "phase": "integrated",
                "recommended_tools": ["internal"],
                "fallback_tools": [],
                "license_review": "stdlib_or_internal",
                "risk_level": "low",
                "evidence_urls": [],
                "blocked_until": [],
            },
            {
                "subsystem_id": "restricted",
                "owner": "A7",
                "phase": "fallback_only",
                "recommended_tools": [],
                "fallback_tools": ["tool"],
                "license_review": "restrictive_requires_approval",
                "risk_level": "high",
                "evidence_urls": ["https://example.invalid/license"],
                "blocked_until": ["approval"],
            },
        ],
    }

    backlog = export_license_review_backlog_from_decisions(decisions, "fixture")
    entry = backlog["entries"][0]

    assert backlog["review_count"] == 1
    assert backlog["owner_counts"] == {"A7": 1}
    assert backlog["review_action_counts"] == {"advisory_restrictive_review": 1}
    assert backlog["risk_counts"] == {"high": 1}
    assert entry["advisory_only"] is True
    assert entry["blocks_runtime_adoption"] is False
    assert "technical fit" in entry["recommended_next_steps"][1]


def test_render_markdown_contains_review_table() -> None:
    backlog = export_license_review_backlog(ROOT / "dependency_decisions.json")
    text = render_markdown(backlog)

    assert "# License Review Backlog" in text
    assert "| Priority | Owner | Subsystem | Action | Risk | Blocked Until |" in text
    assert "world_detection_ultralytics_fallback" in text


def test_export_license_review_backlog_requires_decision_format(tmp_path: Path) -> None:
    path = tmp_path / "dependency_decisions.json"
    path.write_text(json.dumps({"format": "wrong"}), encoding="utf-8")

    with pytest.raises(ValueError, match="dependency_decisions_v1"):
        export_license_review_backlog(path)
