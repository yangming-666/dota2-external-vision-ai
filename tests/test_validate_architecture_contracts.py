from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.validate_architecture_contracts import validate_architecture_contracts


def write_json(path: Path, data: dict) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def minimal_work_packages() -> dict:
    return {
        "format": "agent_work_packages_v1",
        "safety_boundary": [
            "no_process_memory_read",
            "no_anti_cheat_bypass",
            "no_network_match_automation",
        ],
        "packages": [
            {
                "id": "A1",
                "name": "Capture/HUD",
                "open_source_stack": ["mss"],
            }
        ],
    }


def minimal_open_source_stack(owner: str = "A1") -> dict:
    return {
        "format": "open_source_stack_v1",
        "policy": {
            "safety_boundary": [
                "screen_and_offline_files_only",
                "no_process_memory_read",
                "no_anti_cheat_bypass",
                "no_network_match_automation",
            ],
        },
        "subsystems": [
            {
                "id": "capture",
                "owner": owner,
            }
        ],
    }


def minimal_task_cards(cards: list[dict] | None = None) -> dict:
    return {
        "format": "agent_task_cards_v1",
        "source": "work_packages.json",
        "output_dir": "docs/agent_tasks",
        "card_count": len(cards) if cards is not None else 1,
        "cards": cards
        if cards is not None
        else [{"id": "A1", "name": "Capture/HUD", "path": "docs/agent_tasks/A1_capture_hud.md"}],
    }


def minimal_agent_briefings(briefings: list[dict] | None = None) -> dict:
    return {
        "format": "agent_briefings_manifest_v1",
        "source_work_packages": "work_packages.json",
        "source_open_source_stack": "open_source_stack.json",
        "source_dependency_matrix": "dependency_matrix.json",
        "source_dependency_install_plan": "dependency_install_plan.json",
        "source_tool_selection_scorecard": "generated",
        "source_tool_selection_decisions": "generated",
        "source_project_input_plan": "project_input_plan_v1",
        "briefing_count": len(briefings) if briefings is not None else 1,
        "briefings": briefings
        if briefings is not None
        else [
            {
                "id": "A1",
                "name": "Capture/HUD",
                "path": "docs/agent_briefings/A1_briefing.json",
                "dependency_capability_count": 1,
                "dependency_install_action_count": 1,
                "tool_selection_scorecard_count": 1,
                "tool_selection_decision_count": 1,
                "agent_execution_unit_count": 1,
            }
        ],
    }


def minimal_agent_handoffs(handoffs: list[dict] | None = None) -> dict:
    return {
        "format": "agent_handoffs_manifest_v1",
        "source_task_cards": "docs/agent_tasks/manifest.json",
        "source_briefings": "docs/agent_briefings/manifest.json",
        "handoff_count": len(handoffs) if handoffs is not None else 1,
        "handoffs": handoffs
        if handoffs is not None
        else [{"id": "A1", "name": "Capture/HUD", "path": "docs/agent_handoffs/A1_handoff.json"}],
    }


def minimal_dependency_decisions(decisions: list[dict] | None = None) -> dict:
    return {
        "format": "dependency_decisions_v1",
        "decisions": decisions
        if decisions is not None
        else [
            {
                "subsystem_id": "capture",
                "owner": "A1",
            }
        ],
    }


def test_validate_repo_architecture_contracts() -> None:
    summary = validate_architecture_contracts(
        ROOT / "work_packages.json",
        ROOT / "open_source_stack.json",
        ROOT / "docs" / "agent_tasks" / "manifest.json",
        ROOT / "docs" / "agent_briefings" / "manifest.json",
        ROOT / "docs" / "agent_handoffs" / "manifest.json",
        ROOT / "dependency_decisions.json",
    )

    assert summary["valid"] is True
    assert summary["work_package_count"] == 10
    assert summary["task_card_count"] == 10
    assert summary["agent_briefing_count"] == 10
    assert summary["agent_handoff_count"] == 10
    assert summary["dependency_decision_count"] >= 12
    assert summary["error_count"] == 0


def test_rejects_unknown_subsystem_owner(tmp_path: Path) -> None:
    work_packages = write_json(tmp_path / "work_packages.json", minimal_work_packages())
    open_source_stack = write_json(tmp_path / "open_source_stack.json", minimal_open_source_stack(owner="A99"))
    task_cards = write_json(tmp_path / "docs" / "agent_tasks" / "manifest.json", minimal_task_cards())

    summary = validate_architecture_contracts(work_packages, open_source_stack, task_cards)
    codes = {item["code"] for item in summary["issues"]}

    assert summary["valid"] is False
    assert "unknown_subsystem_owner" in codes


def test_rejects_missing_and_unknown_task_cards(tmp_path: Path) -> None:
    data = minimal_work_packages()
    data["packages"].append({"id": "A2", "name": "Dataset", "open_source_stack": ["CVAT"]})
    work_packages = write_json(tmp_path / "work_packages.json", data)
    open_source_stack = write_json(tmp_path / "open_source_stack.json", minimal_open_source_stack())
    task_cards = write_json(
        tmp_path / "docs" / "agent_tasks" / "manifest.json",
        minimal_task_cards(
            cards=[{"id": "A1", "name": "Capture/HUD", "path": "A1.md"}, {"id": "A3", "name": "Extra", "path": "A3.md"}]
        ),
    )

    summary = validate_architecture_contracts(work_packages, open_source_stack, task_cards)
    codes = {item["code"] for item in summary["issues"]}

    assert summary["valid"] is False
    assert "missing_task_card" in codes
    assert "unknown_task_card" in codes


def test_missing_task_cards_manifest_is_warning_only(tmp_path: Path) -> None:
    work_packages = write_json(tmp_path / "work_packages.json", minimal_work_packages())
    open_source_stack = write_json(tmp_path / "open_source_stack.json", minimal_open_source_stack())

    summary = validate_architecture_contracts(work_packages, open_source_stack, tmp_path / "missing.json")

    assert summary["valid"] is True
    assert summary["warning_count"] == 1
    assert summary["issues"][0]["code"] == "missing_task_cards_manifest"


def test_rejects_missing_and_unknown_agent_briefings(tmp_path: Path) -> None:
    data = minimal_work_packages()
    data["packages"].append({"id": "A2", "name": "Dataset", "open_source_stack": ["CVAT"]})
    work_packages = write_json(tmp_path / "work_packages.json", data)
    open_source_stack = write_json(tmp_path / "open_source_stack.json", minimal_open_source_stack())
    task_cards = write_json(
        tmp_path / "docs" / "agent_tasks" / "manifest.json",
        minimal_task_cards(
            cards=[
                {"id": "A1", "name": "Capture/HUD", "path": "A1.md"},
                {"id": "A2", "name": "Dataset", "path": "A2.md"},
            ]
        ),
    )
    briefings = write_json(
        tmp_path / "docs" / "agent_briefings" / "manifest.json",
        minimal_agent_briefings(
            briefings=[
                {
                    "id": "A1",
                    "name": "Capture/HUD",
                    "path": "A1.json",
                    "dependency_capability_count": 1,
                    "dependency_install_action_count": 1,
                    "tool_selection_scorecard_count": 1,
                    "tool_selection_decision_count": 1,
                    "agent_execution_unit_count": 1,
                },
                {
                    "id": "A3",
                    "name": "Extra",
                    "path": "A3.json",
                    "dependency_capability_count": 1,
                    "dependency_install_action_count": 1,
                    "tool_selection_scorecard_count": 1,
                    "tool_selection_decision_count": 1,
                    "agent_execution_unit_count": 1,
                },
            ]
        ),
    )

    summary = validate_architecture_contracts(work_packages, open_source_stack, task_cards, briefings)
    codes = {item["code"] for item in summary["issues"]}

    assert summary["valid"] is False
    assert "missing_agent_briefing" in codes
    assert "unknown_agent_briefing" in codes


def test_missing_agent_briefings_manifest_is_warning_only(tmp_path: Path) -> None:
    work_packages = write_json(tmp_path / "work_packages.json", minimal_work_packages())
    open_source_stack = write_json(tmp_path / "open_source_stack.json", minimal_open_source_stack())
    task_cards = write_json(tmp_path / "docs" / "agent_tasks" / "manifest.json", minimal_task_cards())

    summary = validate_architecture_contracts(work_packages, open_source_stack, task_cards, tmp_path / "missing.json")

    assert summary["valid"] is True
    assert summary["warning_count"] == 1
    assert summary["issues"][0]["code"] == "missing_agent_briefings_manifest"


def test_rejects_agent_briefing_manifest_without_dependency_sources(tmp_path: Path) -> None:
    work_packages = write_json(tmp_path / "work_packages.json", minimal_work_packages())
    open_source_stack = write_json(tmp_path / "open_source_stack.json", minimal_open_source_stack())
    task_cards = write_json(tmp_path / "docs" / "agent_tasks" / "manifest.json", minimal_task_cards())
    briefings_data = minimal_agent_briefings()
    briefings_data.pop("source_dependency_matrix")
    briefings = write_json(tmp_path / "docs" / "agent_briefings" / "manifest.json", briefings_data)

    summary = validate_architecture_contracts(work_packages, open_source_stack, task_cards, briefings)
    codes = {item["code"] for item in summary["issues"]}

    assert summary["valid"] is False
    assert "agent_briefings_missing_dependency_source" in codes


def test_rejects_agent_briefing_without_execution_context_counts(tmp_path: Path) -> None:
    work_packages = write_json(tmp_path / "work_packages.json", minimal_work_packages())
    open_source_stack = write_json(tmp_path / "open_source_stack.json", minimal_open_source_stack())
    task_cards = write_json(tmp_path / "docs" / "agent_tasks" / "manifest.json", minimal_task_cards())
    briefing_entry = {
        "id": "A1",
        "name": "Capture/HUD",
        "path": "A1.json",
        "dependency_capability_count": 1,
        "dependency_install_action_count": 1,
    }
    briefings = write_json(
        tmp_path / "docs" / "agent_briefings" / "manifest.json",
        minimal_agent_briefings(briefings=[briefing_entry]),
    )

    summary = validate_architecture_contracts(work_packages, open_source_stack, task_cards, briefings)
    codes = {item["code"] for item in summary["issues"]}

    assert summary["valid"] is False
    assert "agent_briefing_missing_tool_selection_scorecard_count" in codes
    assert "agent_briefing_missing_tool_selection_decision_count" in codes
    assert "agent_briefing_missing_execution_unit_count" in codes


def test_rejects_missing_dependency_decision(tmp_path: Path) -> None:
    work_packages = write_json(tmp_path / "work_packages.json", minimal_work_packages())
    open_source_stack = write_json(tmp_path / "open_source_stack.json", minimal_open_source_stack())
    task_cards = write_json(tmp_path / "docs" / "agent_tasks" / "manifest.json", minimal_task_cards())
    briefings = write_json(tmp_path / "docs" / "agent_briefings" / "manifest.json", minimal_agent_briefings())
    handoffs = write_json(tmp_path / "docs" / "agent_handoffs" / "manifest.json", minimal_agent_handoffs())
    decisions = write_json(tmp_path / "dependency_decisions.json", minimal_dependency_decisions(decisions=[]))

    summary = validate_architecture_contracts(
        work_packages, open_source_stack, task_cards, briefings, handoffs, decisions
    )
    codes = {item["code"] for item in summary["issues"]}

    assert summary["valid"] is False
    assert "missing_dependency_decision" in codes


def test_rejects_missing_and_unknown_agent_handoffs(tmp_path: Path) -> None:
    data = minimal_work_packages()
    data["packages"].append({"id": "A2", "name": "Dataset", "open_source_stack": ["CVAT"]})
    work_packages = write_json(tmp_path / "work_packages.json", data)
    open_source_stack = write_json(tmp_path / "open_source_stack.json", minimal_open_source_stack())
    task_cards = write_json(
        tmp_path / "docs" / "agent_tasks" / "manifest.json",
        minimal_task_cards(
            cards=[
                {"id": "A1", "name": "Capture/HUD", "path": "A1.md"},
                {"id": "A2", "name": "Dataset", "path": "A2.md"},
            ]
        ),
    )
    briefings = write_json(
        tmp_path / "docs" / "agent_briefings" / "manifest.json",
        minimal_agent_briefings(
            briefings=[
                {
                    "id": "A1",
                    "name": "Capture/HUD",
                    "path": "A1.json",
                    "dependency_capability_count": 1,
                    "dependency_install_action_count": 1,
                    "tool_selection_scorecard_count": 1,
                    "tool_selection_decision_count": 1,
                    "agent_execution_unit_count": 1,
                },
                {
                    "id": "A2",
                    "name": "Dataset",
                    "path": "A2.json",
                    "dependency_capability_count": 1,
                    "dependency_install_action_count": 1,
                    "tool_selection_scorecard_count": 1,
                    "tool_selection_decision_count": 1,
                    "agent_execution_unit_count": 1,
                },
            ]
        ),
    )
    handoffs = write_json(
        tmp_path / "docs" / "agent_handoffs" / "manifest.json",
        minimal_agent_handoffs(
            handoffs=[
                {"id": "A1", "name": "Capture/HUD", "path": "A1.json"},
                {"id": "A3", "name": "Extra", "path": "A3.json"},
            ]
        ),
    )
    decisions = write_json(tmp_path / "dependency_decisions.json", minimal_dependency_decisions())

    summary = validate_architecture_contracts(
        work_packages, open_source_stack, task_cards, briefings, handoffs, decisions
    )
    codes = {item["code"] for item in summary["issues"]}

    assert summary["valid"] is False
    assert "missing_agent_handoff" in codes
    assert "unknown_agent_handoff" in codes
