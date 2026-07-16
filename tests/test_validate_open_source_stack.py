from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.validate_open_source_stack import validate_open_source_stack


def write_json(path: Path, data: dict) -> Path:
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def minimal_stack() -> dict:
    return {
        "format": "open_source_stack_v1",
        "policy": {
            "prefer_existing_tools": True,
            "thin_adapters_only": True,
            "safety_boundary": [
                "screen_and_offline_files_only",
                "no_process_memory_read",
                "no_injection_or_hooks",
                "no_anti_cheat_bypass",
                "no_network_match_automation",
            ],
        },
        "subsystems": [
            {
                "id": "capture",
                "owner": "A1",
                "name": "Capture",
                "status": "integrated_baseline",
                "primary_tools": ["mss"],
                "fallback_tools": ["DXcam"],
                "integration_boundary": "ScreenCapture adapter.",
                "project_code_responsibility": "Window selection.",
                "do_not_build": ["custom capture backend"],
                "references": ["OPEN_SOURCE_STACK_zh_CN.md"],
            }
        ],
    }


def test_validate_repo_open_source_stack() -> None:
    summary = validate_open_source_stack(ROOT / "open_source_stack.json")

    assert summary["valid"] is True
    assert summary["subsystem_count"] >= 8
    assert summary["error_count"] == 0


def test_validate_open_source_stack_accepts_valid_manifest(tmp_path: Path) -> None:
    path = write_json(tmp_path / "open_source_stack.json", minimal_stack())

    summary = validate_open_source_stack(path)

    assert summary["valid"] is True


def test_validate_open_source_stack_rejects_missing_safety_and_duplicate_id(tmp_path: Path) -> None:
    data = minimal_stack()
    data["policy"]["safety_boundary"] = []
    data["subsystems"].append(dict(data["subsystems"][0]))
    path = write_json(tmp_path / "open_source_stack.json", data)

    summary = validate_open_source_stack(path)
    codes = {item["code"] for item in summary["issues"]}

    assert summary["valid"] is False
    assert "missing_safety_boundary" in codes
    assert "duplicate_id" in codes
