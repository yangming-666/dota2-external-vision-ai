from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.export_goal_completion_audit import export_goal_completion_audit, render_markdown
from tools.next_project_action import LIVE_READINESS_PROBE_COMMAND, LIVE_READINESS_QUEUE_COMMAND


def load_audit() -> dict:
    return export_goal_completion_audit(
        architecture_map_path=ROOT / "docs" / "architecture_execution_map.json",
        tool_scorecard_path=ROOT / "docs" / "tool_selection_scorecard.json",
        work_packages_path=ROOT / "work_packages.json",
        execution_queue_path=ROOT / "docs" / "agent_execution_queue.json",
        project_input_plan_path=ROOT / "docs" / "project_input_plan.json",
        project_contracts_path=ROOT / "project_contracts_validation.json",
    )


def test_goal_completion_audit_maps_requirements_to_evidence() -> None:
    audit = load_audit()
    by_id = {item["id"]: item for item in audit["requirements"]}

    assert audit["format"] == "goal_completion_audit_v1"
    assert audit["valid"] is True
    assert audit["goal_complete"] is False
    assert by_id["subfunction_decomposition"]["status"] == "proven"
    assert any(
        evidence.endswith("project_contracts_validation.json: open_source_stack_valid=True")
        for evidence in by_id["subfunction_decomposition"]["evidence"]
    )
    assert "dependency_decisions_valid=True" in by_id["subfunction_decomposition"]["evidence"]
    assert "architecture_contracts_valid=True" in by_id["subfunction_decomposition"]["evidence"]
    assert "subsystem_tool_coverage_valid=True" in by_id["subfunction_decomposition"]["evidence"]
    assert "dependency_decision_tool_coverage_valid=True" in by_id["subfunction_decomposition"]["evidence"]
    assert by_id["open_source_tool_selection"]["status"] == "proven"
    assert any(
        evidence.endswith("project_contracts_validation.json: tool_selection_scorecard_valid=True")
        for evidence in by_id["open_source_tool_selection"]["evidence"]
    )
    assert "tool_selection_scorecard_errors=0" in by_id["open_source_tool_selection"]["evidence"]
    assert "tool_selection_decisions_valid=True" in by_id["open_source_tool_selection"]["evidence"]
    assert by_id["multi_agent_split"]["status"] == "proven"
    assert any(
        evidence.endswith("project_contracts_validation.json: work_packages_valid=True")
        for evidence in by_id["multi_agent_split"]["evidence"]
    )
    assert "agent_briefings_valid=True" in by_id["multi_agent_split"]["evidence"]
    assert "agent_dispatch_valid=True" in by_id["multi_agent_split"]["evidence"]
    assert "agent_handoffs_valid=True" in by_id["multi_agent_split"]["evidence"]
    assert "agent_runbook_valid=True" in by_id["multi_agent_split"]["evidence"]
    assert "architecture_contracts_valid=True" in by_id["multi_agent_split"]["evidence"]
    assert by_id["execution_queue"]["status"] == "proven"
    assert any(
        evidence.endswith("project_contracts_validation.json: agent_execution_queue_valid=True")
        for evidence in by_id["execution_queue"]["evidence"]
    )
    assert "agent_acceptance_run_valid=True" in by_id["execution_queue"]["evidence"]
    assert "project_next_action_valid=True" in by_id["execution_queue"]["evidence"]
    assert "project_entrypoints_valid=True" in by_id["execution_queue"]["evidence"]
    assert by_id["project_contracts"]["status"] == "proven"
    project_contract_evidence = "\n".join(by_id["project_contracts"]["evidence"])
    assert "required_contract_checks_valid=True" in by_id["project_contracts"]["evidence"]
    assert "tool_selection_scorecard" in project_contract_evidence
    assert "license_review_backlog" in project_contract_evidence
    assert "technical_selection_backlog" in project_contract_evidence
    assert "dependency_install_plan" in project_contract_evidence
    assert "agent_acceptance_run" in project_contract_evidence
    assert "project_next_action" in project_contract_evidence
    assert "quality_gates" in project_contract_evidence
    assert "project_input_prepare" in project_contract_evidence
    assert "detection_annotation_input_prep" in project_contract_evidence
    assert "ocr_annotation_input_prep" in project_contract_evidence
    assert "project_entrypoints" in project_contract_evidence
    assert "project_progress_audit" in project_contract_evidence
    assert "live_readiness_status" in project_contract_evidence
    assert "live_readiness_probe_run" in project_contract_evidence
    assert "agent_execution_queue" in project_contract_evidence
    assert "agent_briefings" in project_contract_evidence
    assert "agent_dispatch" in project_contract_evidence
    assert "agent_backlog" in project_contract_evidence
    assert "agent_status_report" in project_contract_evidence
    assert "tool_selection_decisions" in project_contract_evidence
    assert by_id["safety_boundaries"]["status"] == "proven"
    assert any(
        evidence.endswith("project_contracts_validation.json: open_source_stack_valid=True")
        for evidence in by_id["safety_boundaries"]["evidence"]
    )
    assert "work_packages_valid=True" in by_id["safety_boundaries"]["evidence"]
    assert "architecture_contracts_valid=True" in by_id["safety_boundaries"]["evidence"]
    assert "agent_acceptance_safety_valid=True" in by_id["safety_boundaries"]["evidence"]
    assert by_id["live_project_inputs"]["status"] == "incomplete"
    assert by_id["offline_quality_gates"]["status"] == "incomplete"


def test_goal_completion_audit_next_actions_prioritize_waiting_for_live_readiness() -> None:
    audit = load_audit()
    live_project_inputs = {item["id"]: item for item in audit["requirements"]}["live_project_inputs"]

    assert audit["next_recommended_actions"][0] == LIVE_READINESS_QUEUE_COMMAND
    assert audit["next_recommended_actions"][1] == LIVE_READINESS_PROBE_COMMAND
    assert live_project_inputs["next_actions"][0] == LIVE_READINESS_QUEUE_COMMAND
    assert live_project_inputs["next_actions"][1] == LIVE_READINESS_PROBE_COMMAND
    assert "--max-reconfigurations 1" in live_project_inputs["next_actions"][2]
    assert "--execute-recording" in live_project_inputs["next_actions"][2]
    assert (
        "python tools/prepare_project_inputs.py --execute --all-ready --out project_input_prepare.json"
        in audit["next_recommended_actions"]
    )
    assert (
        "python tools/run_agent_execution_queue.py --group dependency_prepare --execute --refresh"
        not in audit["next_recommended_actions"]
    )


def test_goal_completion_audit_markdown_is_readable() -> None:
    markdown = render_markdown(load_audit())

    assert "# Goal Completion Audit" in markdown
    assert "Goal complete" in markdown
    assert "## Next Recommended Actions" in markdown
    assert "prepare_project_inputs.py" in markdown
    assert "真实 Dota2 HUD readiness" in markdown
