from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.validate_agent_handoffs import validate_agent_handoffs


def write_json(path: Path, data: dict) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def valid_handoff(agent_id: str = "A1") -> dict:
    return {
        "format": "agent_handoff_v1",
        "agent": {"id": agent_id, "name": "Capture/HUD"},
        "task_card": {"path": "docs/agent_tasks/A1.md", "markdown": "# A1"},
        "briefing": {
            "format": "agent_briefing_v1",
            "owned_paths": ["vision_ai/screen_capture.py"],
            "global_safety_boundary": [
                "no_process_memory_read",
                "no_packet_or_realtime_game_data",
                "no_dll_injection",
                "no_hooks",
                "no_anti_cheat_bypass",
                "no_network_match_automation",
                "dry_run_by_default",
            ],
            "dependency_capabilities": [{"subsystem_id": "capture", "state": "ready"}],
            "dependency_state_counts": {"ready": 1},
            "dependency_install_actions": [{"subsystem_id": "capture", "action": "none", "command": None}],
            "dependency_install_action_counts": {"none": 1},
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
            "agent_execution_units": [{"input_id": "recording_readiness", "wave": 1}],
        },
        "dispatch": {
            "dispatch_status": "waiting",
            "ready_pipeline_steps": [],
            "acceptance": {"command_count": 1, "safe_command_count": 1},
        },
        "dependency_decisions": [{"subsystem_id": "capture"}],
        "recommended_next_action": {"kind": "acceptance", "command": "python -m pytest tests/test_hud_layout.py"},
        "handoff_checklist": [
            "Do not add memory reads, hooks, injection, anti-cheat bypass, or network match automation."
        ],
    }


def write_manifest(tmp_path: Path, handoff: dict, agent_id: str = "A1") -> Path:
    out_dir = tmp_path / "docs" / "agent_handoffs"
    handoff_path = out_dir / f"{agent_id}_handoff.json"
    write_json(handoff_path, handoff)
    return write_json(
        out_dir / "manifest.json",
        {
            "format": "agent_handoffs_manifest_v1",
            "handoff_count": 1,
            "handoffs": [{"id": agent_id, "name": "Agent", "path": f"docs/agent_handoffs/{agent_id}_handoff.json"}],
        },
    )


def test_validate_repo_agent_handoffs() -> None:
    summary = validate_agent_handoffs(ROOT / "docs" / "agent_handoffs" / "manifest.json")

    assert summary["valid"] is True
    assert summary["handoff_count"] == 10
    assert summary["error_count"] == 0


def test_validate_agent_handoffs_accepts_valid_minimal_handoff(tmp_path: Path) -> None:
    manifest = write_manifest(tmp_path, valid_handoff())

    summary = validate_agent_handoffs(manifest)

    assert summary["valid"] is True


def test_validate_agent_handoffs_rejects_missing_task_card_markdown(tmp_path: Path) -> None:
    handoff = valid_handoff()
    handoff["task_card"]["markdown"] = ""
    manifest = write_manifest(tmp_path, handoff)

    summary = validate_agent_handoffs(manifest)
    codes = {item["code"] for item in summary["issues"]}

    assert summary["valid"] is False
    assert "missing_task_card_markdown" in codes


def test_validate_agent_handoffs_rejects_ready_without_step(tmp_path: Path) -> None:
    handoff = valid_handoff()
    handoff["dispatch"]["dispatch_status"] = "ready"
    handoff["dispatch"]["ready_pipeline_steps"] = []
    manifest = write_manifest(tmp_path, handoff)

    summary = validate_agent_handoffs(manifest)
    codes = {item["code"] for item in summary["issues"]}

    assert summary["valid"] is False
    assert "ready_without_pipeline_step" in codes


def test_validate_agent_handoffs_rejects_unsafe_acceptance_count(tmp_path: Path) -> None:
    handoff = valid_handoff()
    handoff["dispatch"]["acceptance"] = {"command_count": 2, "safe_command_count": 1}
    manifest = write_manifest(tmp_path, handoff)

    summary = validate_agent_handoffs(manifest)
    codes = {item["code"] for item in summary["issues"]}

    assert summary["valid"] is False
    assert "unsafe_acceptance_command" in codes


def test_validate_agent_handoffs_rejects_missing_dependency_install_actions(tmp_path: Path) -> None:
    handoff = valid_handoff()
    handoff["briefing"].pop("dependency_install_actions")
    manifest = write_manifest(tmp_path, handoff)

    summary = validate_agent_handoffs(manifest)
    codes = {item["code"] for item in summary["issues"]}

    assert summary["valid"] is False
    assert "missing_dependency_install_actions" in codes


def test_validate_agent_handoffs_rejects_missing_tool_selection_scorecards(tmp_path: Path) -> None:
    handoff = valid_handoff()
    handoff["briefing"].pop("tool_selection_scorecards")
    manifest = write_manifest(tmp_path, handoff)

    summary = validate_agent_handoffs(manifest)
    codes = {item["code"] for item in summary["issues"]}

    assert summary["valid"] is False
    assert "missing_tool_selection_scorecards" in codes


def test_validate_agent_handoffs_rejects_missing_tool_selection_decisions(tmp_path: Path) -> None:
    handoff = valid_handoff()
    handoff["briefing"].pop("tool_selection_decisions")
    manifest = write_manifest(tmp_path, handoff)

    summary = validate_agent_handoffs(manifest)
    codes = {item["code"] for item in summary["issues"]}

    assert summary["valid"] is False
    assert "missing_tool_selection_decisions" in codes


def test_validate_agent_handoffs_rejects_tool_decision_without_selected_tool(tmp_path: Path) -> None:
    handoff = valid_handoff()
    handoff["briefing"]["tool_selection_decisions"][0].pop("selected_tool")
    manifest = write_manifest(tmp_path, handoff)

    summary = validate_agent_handoffs(manifest)
    codes = {item["code"] for item in summary["issues"]}

    assert summary["valid"] is False
    assert "tool_decision_without_selected_tool" in codes


def test_validate_agent_handoffs_rejects_tool_decision_license_blocker(tmp_path: Path) -> None:
    handoff = valid_handoff()
    handoff["briefing"]["tool_selection_decisions"][0]["license_influence"] = "ranking_blocker"
    manifest = write_manifest(tmp_path, handoff)

    summary = validate_agent_handoffs(manifest)
    codes = {item["code"] for item in summary["issues"]}

    assert summary["valid"] is False
    assert "tool_decision_license_influence_not_advisory" in codes


def test_validate_agent_handoffs_rejects_missing_agent_execution_units(tmp_path: Path) -> None:
    handoff = valid_handoff()
    handoff["briefing"].pop("agent_execution_units")
    manifest = write_manifest(tmp_path, handoff)

    summary = validate_agent_handoffs(manifest)
    codes = {item["code"] for item in summary["issues"]}

    assert summary["valid"] is False
    assert "missing_agent_execution_units" in codes


def test_validate_agent_handoffs_rejects_readiness_action_without_auto_configure(tmp_path: Path) -> None:
    handoff = valid_handoff("A8")
    handoff["recommended_next_action"] = {
        "kind": "pipeline_step",
        "id": "check_recording_readiness",
        "command": "python tools/check_recording_readiness.py --config config.local.json --out recording_readiness.json",
    }
    manifest = write_manifest(tmp_path, handoff, "A8")

    summary = validate_agent_handoffs(manifest)
    codes = {item["code"] for item in summary["issues"]}

    assert summary["valid"] is False
    assert "handoff_readiness_missing_auto_configure" in codes


def test_validate_agent_handoffs_rejects_license_review_with_install_command(tmp_path: Path) -> None:
    handoff = valid_handoff()
    handoff["briefing"]["dependency_install_actions"] = [
        {"subsystem_id": "world_detection", "action": "license_review", "command": "pip install mmdet"}
    ]
    manifest = write_manifest(tmp_path, handoff)

    summary = validate_agent_handoffs(manifest)
    codes = {item["code"] for item in summary["issues"]}

    assert summary["valid"] is False
    assert "non_install_action_has_command" in codes


def test_validate_agent_handoffs_accepts_install_python_modules_action(tmp_path: Path) -> None:
    handoff = valid_handoff()
    handoff["briefing"]["dependency_install_actions"] = [
        {"subsystem_id": "hud_ocr", "action": "install_python_modules", "command": "pip install -e .[rapidocr]"}
    ]
    manifest = write_manifest(tmp_path, handoff)

    summary = validate_agent_handoffs(manifest)

    assert summary["valid"] is True
