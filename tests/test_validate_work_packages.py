from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.validate_work_packages import validate_work_packages


def write_json(path: Path, data: dict) -> Path:
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def minimal_package(package_id: str = "A1") -> dict:
    return {
        "id": package_id,
        "name": "Capture/HUD",
        "status": "in_progress",
        "scope": "Window capture and HUD layout ownership.",
        "owned_paths": ["vision_ai/screen_capture.py"],
        "not_responsible_for": ["policy"],
        "open_source_stack": ["mss"],
        "deliverables": ["HUD layout schema"],
        "acceptance_commands": ["python -m pytest tests/test_hud_layout.py"],
        "safety_boundary": ["screen_capture_only"],
    }


def valid_manifest() -> dict:
    return {
        "format": "agent_work_packages_v1",
        "safety_boundary": [
            "no_process_memory_read",
            "no_packet_or_realtime_game_data",
            "no_dll_injection",
            "no_hooks",
            "no_anti_cheat_bypass",
            "no_network_match_automation",
            "dry_run_by_default",
        ],
        "packages": [minimal_package()],
    }


def test_validate_repo_work_packages() -> None:
    summary = validate_work_packages(ROOT / "work_packages.json")

    assert summary["valid"] is True
    assert summary["package_count"] == 10
    assert summary["error_count"] == 0


def test_pipeline_infra_package_tracks_live_status_refresh_entrypoint() -> None:
    data = json.loads((ROOT / "work_packages.json").read_text(encoding="utf-8"))
    package = next(item for item in data["packages"] if item["id"] == "A8")

    assert "tools/ensure_dota2_window.py" in package["owned_paths"]
    assert "tools/run_live_readiness.py" in package["owned_paths"]
    assert "tools/validate_live_readiness_run.py" in package["owned_paths"]
    assert "tools/refresh_live_status.py" in package["owned_paths"]
    assert "tools/export_remaining_input_gaps.py" in package["owned_paths"]
    assert "tools/validate_remaining_input_gaps.py" in package["owned_paths"]
    assert "dota2_window_ensure_v1" in package["deliverables"]
    assert "live_readiness_run_v1" in package["deliverables"]
    assert "live_readiness_run_validation_v1" in package["deliverables"]
    assert "live_status_refresh_v1" in package["deliverables"]
    assert "remaining_input_gaps_v1" in package["deliverables"]
    assert "tests/test_ensure_dota2_window.py" in package["acceptance_commands"][0]
    assert "tests/test_run_live_readiness.py" in package["acceptance_commands"][0]
    assert "tests/test_validate_live_readiness_run.py" in package["acceptance_commands"][0]
    assert "tests/test_refresh_live_status.py" in package["acceptance_commands"][0]
    assert "tests/test_validate_remaining_input_gaps.py" in package["acceptance_commands"][0]


def test_validate_work_packages_accepts_valid_manifest(tmp_path: Path) -> None:
    path = write_json(tmp_path / "work_packages.json", valid_manifest())

    summary = validate_work_packages(path)

    assert summary["valid"] is True
    assert summary["package_count"] == 1


def test_validate_work_packages_reports_duplicate_and_missing_fields(tmp_path: Path) -> None:
    data = valid_manifest()
    duplicate = minimal_package("A1")
    del duplicate["acceptance_commands"]
    data["packages"].append(duplicate)
    path = write_json(tmp_path / "work_packages.json", data)

    summary = validate_work_packages(path)
    codes = {item["code"] for item in summary["issues"]}

    assert summary["valid"] is False
    assert "duplicate_id" in codes
    assert "missing_field" in codes


def test_validate_work_packages_requires_global_safety_boundary(tmp_path: Path) -> None:
    data = valid_manifest()
    data["safety_boundary"] = []
    path = write_json(tmp_path / "work_packages.json", data)

    summary = validate_work_packages(path)

    assert summary["valid"] is False
    assert any(item["code"] == "missing_global_safety_boundary" for item in summary["issues"])
