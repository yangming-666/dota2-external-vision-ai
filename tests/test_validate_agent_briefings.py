from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.validate_agent_briefings import validate_agent_briefings  # noqa: E402


def write_json(path: Path, data: dict) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path


def valid_briefing(agent_id: str = "A1") -> dict:
    return {
        "format": "agent_briefing_v1",
        "agent": {"id": agent_id, "name": "Capture/HUD"},
        "tool_selection_scorecards": [{"subsystem_id": "capture", "selected_tool": "mss"}],
        "tool_selection_decisions": [
            {
                "subsystem_id": "capture",
                "selected_tool": "mss",
                "license_influence": "none_advisory_only",
                "adoption_gate": {"status": "adopt_or_keep"},
                "verification": ["window crop correctness"],
                "fallback_triggers": ["selected tool fails verification criteria"],
            }
        ],
    }


def valid_manifest(tmp_path: Path, agent_id: str = "A1") -> Path:
    briefing_path = tmp_path / "docs" / "agent_briefings" / f"{agent_id}_briefing.json"
    write_json(briefing_path, valid_briefing(agent_id))
    return write_json(
        tmp_path / "docs" / "agent_briefings" / "manifest.json",
        {
            "format": "agent_briefings_manifest_v1",
            "source_tool_selection_decisions": "generated",
            "briefing_count": 1,
            "briefings": [
                {
                    "id": agent_id,
                    "name": "Capture/HUD",
                    "path": f"docs/agent_briefings/{agent_id}_briefing.json",
                    "tool_selection_scorecard_count": 1,
                    "tool_selection_decision_count": 1,
                }
            ],
        },
    )


def test_validate_repo_agent_briefings() -> None:
    summary = validate_agent_briefings(ROOT / "docs" / "agent_briefings" / "manifest.json")

    assert summary["format"] == "agent_briefings_validation_v1"
    assert summary["valid"] is True
    assert summary["briefing_count"] == 10
    assert summary["error_count"] == 0


def test_validate_agent_briefings_accepts_valid_manifest(tmp_path: Path) -> None:
    manifest = valid_manifest(tmp_path)

    summary = validate_agent_briefings(manifest)

    assert summary["valid"] is True


def test_validate_agent_briefings_rejects_stale_decision_count(tmp_path: Path) -> None:
    manifest = valid_manifest(tmp_path)
    data = json.loads(manifest.read_text(encoding="utf-8"))
    data["briefings"][0]["tool_selection_decision_count"] = 2
    write_json(manifest, data)

    summary = validate_agent_briefings(manifest)
    codes = {item["code"] for item in summary["issues"]}

    assert summary["valid"] is False
    assert "briefing_tool_selection_decision_count_mismatch" in codes


def test_validate_agent_briefings_rejects_license_influence_blocker(tmp_path: Path) -> None:
    manifest = valid_manifest(tmp_path)
    briefing = tmp_path / "docs" / "agent_briefings" / "A1_briefing.json"
    data = json.loads(briefing.read_text(encoding="utf-8"))
    data["tool_selection_decisions"][0]["license_influence"] = "ranking_blocker"
    write_json(briefing, data)

    summary = validate_agent_briefings(manifest)
    codes = {item["code"] for item in summary["issues"]}

    assert summary["valid"] is False
    assert "tool_decision_license_influence_not_advisory" in codes
