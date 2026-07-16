from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.validate_subsystem_tool_coverage import validate_subsystem_tool_coverage  # noqa: E402


def write_json(path: Path, data: dict) -> Path:
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def open_source_stack(primary: list[str], fallback: list[str] | None = None) -> dict:
    return {
        "format": "open_source_stack_v1",
        "subsystems": [
            {
                "id": "capture",
                "owner": "A1",
                "primary_tools": primary,
                "fallback_tools": fallback or [],
            }
        ],
    }


def scorecard(selected_tool: str = "mss", selected_status: str = "adopt_or_keep") -> dict:
    return {
        "format": "tool_selection_scorecard_v1",
        "entries": [
            {
                "subsystem_id": "capture",
                "owner": "A1",
                "selected_tool": selected_tool,
                "selected_status": selected_status,
            }
        ],
    }


def test_validate_repo_subsystem_tool_coverage() -> None:
    summary = validate_subsystem_tool_coverage(
        ROOT / "open_source_stack.json",
        ROOT / "docs" / "tool_selection_scorecard.json",
    )

    assert summary["valid"] is True
    assert summary["error_count"] == 0
    assert summary["checked_selected_tool_count"] >= 10


def test_validate_subsystem_tool_coverage_accepts_fallback_selected_tool(tmp_path: Path) -> None:
    summary = validate_subsystem_tool_coverage(
        write_json(tmp_path / "open_source_stack.json", open_source_stack(["Pillow ImageGrab"], ["mss"])),
        write_json(tmp_path / "scorecard.json", scorecard("mss")),
    )

    assert summary["valid"] is True


def test_validate_subsystem_tool_coverage_rejects_missing_selected_tool(tmp_path: Path) -> None:
    summary = validate_subsystem_tool_coverage(
        write_json(tmp_path / "open_source_stack.json", open_source_stack(["Pillow ImageGrab"])),
        write_json(tmp_path / "scorecard.json", scorecard("mss")),
    )

    assert summary["valid"] is False
    assert summary["issues"][0]["code"] == "selected_tool_not_in_subsystem_stack"


def test_validate_subsystem_tool_coverage_ignores_deferred_selected_tool(tmp_path: Path) -> None:
    summary = validate_subsystem_tool_coverage(
        write_json(tmp_path / "open_source_stack.json", open_source_stack([])),
        write_json(tmp_path / "scorecard.json", scorecard("asyncio", "defer")),
    )

    assert summary["valid"] is True
    assert summary["checked_selected_tool_count"] == 0
