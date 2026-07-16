from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.export_agent_briefings import export_agent_briefings
from tools.plan_offline_pipeline import PipelinePaths


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def test_export_repo_agent_briefings(tmp_path: Path) -> None:
    out = tmp_path / "briefings"

    manifest = export_agent_briefings(ROOT / "work_packages.json", ROOT / "open_source_stack.json", out)

    assert manifest["format"] == "agent_briefings_manifest_v1"
    assert manifest["briefing_count"] == 10
    assert (out / "A1_briefing.json").is_file()
    assert (out / "A10_briefing.json").is_file()
    assert (out / "manifest.json").is_file()


def test_agent_briefing_merges_work_package_stack_and_pipeline(tmp_path: Path) -> None:
    out = tmp_path / "briefings"
    export_agent_briefings(ROOT / "work_packages.json", ROOT / "open_source_stack.json", out)

    briefing = load_json(out / "A10_briefing.json")
    subsystem_ids = {item["id"] for item in briefing["open_source_subsystems"]}
    capability_ids = {item["subsystem_id"] for item in briefing["dependency_capabilities"]}
    install_action_ids = {item["subsystem_id"] for item in briefing["dependency_install_actions"]}
    step_ids = {item["id"] for item in briefing["pipeline_steps"]}

    assert briefing["format"] == "agent_briefing_v1"
    assert briefing["agent"]["id"] == "A10"
    assert "hud_ocr" in subsystem_ids
    assert "hud_ocr" in capability_ids
    assert "hud_ocr" in install_action_ids
    assert briefing["dependency_install_action_counts"]["satisfy_project_inputs"] == 1
    assert set(briefing["dependency_state_counts"]) & {"blocked_by_project_inputs", "blocked_by_missing_python_modules"}
    assert "seed_ocr_annotations" in step_ids
    assert "build_ocr_samples" in step_ids
    assert "tools/seed_ocr_annotations.py" in briefing["owned_paths"]
    assert any("memory reads" in rule for rule in briefing["handoff_rules"])


def test_a8_briefing_includes_infra_subsystems_and_acceptance(tmp_path: Path) -> None:
    out = tmp_path / "briefings"
    export_agent_briefings(ROOT / "work_packages.json", ROOT / "open_source_stack.json", out)

    briefing = load_json(out / "A8_briefing.json")
    subsystem_ids = {item["id"] for item in briefing["open_source_subsystems"]}
    capability_ids = {item["subsystem_id"] for item in briefing["dependency_capabilities"]}
    step_ids = {item["id"] for item in briefing["pipeline_steps"]}

    assert {"pipeline_infra", "event_bus"} <= subsystem_ids
    assert {"pipeline_infra", "event_bus"} <= capability_ids
    assert "environment_check" in step_ids
    assert any("test_run_agent_acceptance.py" in command for command in briefing["acceptance_commands"])


def test_manifest_records_dependency_matrix_source(tmp_path: Path) -> None:
    out = tmp_path / "briefings"

    manifest = export_agent_briefings(ROOT / "work_packages.json", ROOT / "open_source_stack.json", out)

    assert manifest["source_dependency_decisions"].endswith("dependency_decisions.json")
    assert manifest["source_dependency_matrix"].endswith("dependency_matrix.json")
    assert manifest["source_dependency_install_plan"].endswith("dependency_install_plan.json")
    a7_entry = next(entry for entry in manifest["briefings"] if entry["id"] == "A7")
    assert a7_entry["dependency_capability_count"] >= 1
    assert "dependency_install_action_count" in a7_entry


def test_agent_briefing_uses_technical_dependency_actions(tmp_path: Path) -> None:
    out = tmp_path / "briefings"
    export_agent_briefings(
        ROOT / "work_packages.json",
        ROOT / "open_source_stack.json",
        out,
        dependency_matrix_path=None,
        dependency_install_plan_path=None,
    )

    briefing = load_json(out / "A3_briefing.json")
    actions = {item["subsystem_id"]: item["action"] for item in briefing["dependency_install_actions"]}

    assert actions["world_detection"] in {
        "install_python_modules",
        "manual_dependency_mapping_required",
        "satisfy_project_inputs",
    }
    assert actions["tracking"] in {
        "install_python_modules",
        "manual_dependency_mapping_required",
        "satisfy_project_inputs",
    }
    assert "license_review" not in set(actions.values())


def test_agent_briefing_includes_tool_selection_scorecards(tmp_path: Path) -> None:
    out = tmp_path / "briefings"
    export_agent_briefings(ROOT / "work_packages.json", ROOT / "open_source_stack.json", out)

    briefing = load_json(out / "A3_briefing.json")
    scorecards = {item["subsystem_id"]: item for item in briefing["tool_selection_scorecards"]}

    assert scorecards["world_detection"]["selected_tool"] == "RF-DETR"
    assert scorecards["tracking"]["selected_tool"] == "Norfair"
    assert scorecards["world_detection"]["selected_status"] == "wait_for_project_inputs"


def test_agent_briefing_includes_final_tool_selection_decisions(tmp_path: Path) -> None:
    out = tmp_path / "briefings"
    manifest = export_agent_briefings(ROOT / "work_packages.json", ROOT / "open_source_stack.json", out)

    briefing = load_json(out / "A3_briefing.json")
    decisions = {item["subsystem_id"]: item for item in briefing["tool_selection_decisions"]}
    manifest_entry = next(item for item in manifest["briefings"] if item["id"] == "A3")

    assert manifest["source_tool_selection_decisions"] == "generated"
    assert manifest_entry["tool_selection_decision_count"] >= 2
    assert decisions["world_detection"]["selected_tool"] == "RF-DETR"
    assert decisions["world_detection"]["license_influence"] == "none_advisory_only"
    assert decisions["world_detection"]["adoption_gate"]["status"] == "wait_for_project_inputs"
    assert decisions["tracking"]["selected_tool"] == "Norfair"


def test_agent_briefing_includes_agent_execution_units(tmp_path: Path) -> None:
    out = tmp_path / "briefings"
    export_agent_briefings(ROOT / "work_packages.json", ROOT / "open_source_stack.json", out)

    a2 = load_json(out / "A2_briefing.json")
    a3 = load_json(out / "A3_briefing.json")
    a2_units = {item["input_id"]: item for item in a2["agent_execution_units"]}
    a3_units = {item["input_id"]: item for item in a3["agent_execution_units"]}

    assert a2_units["recording_readiness"]["wave"] == 1
    assert a2_units["observations"]["wave"] == 2
    assert a2_units["detection_manifest"]["manual_required"] is True
    assert a3_units["detection_predictions"]["wave"] > a2_units["detection_manifest"]["wave"]


def test_export_agent_briefings_uses_custom_pipeline_paths(tmp_path: Path) -> None:
    config = tmp_path / "custom_config.json"
    config.write_text("{}", encoding="utf-8")
    out = tmp_path / "briefings"

    export_agent_briefings(
        ROOT / "work_packages.json",
        ROOT / "open_source_stack.json",
        out,
        PipelinePaths(
            config=config,
            recording_readiness=tmp_path / "recording_readiness.json",
            suggested_config=tmp_path / "config.suggested.json",
            config_suggestion=tmp_path / "config_suggestion.json",
            config_backup=tmp_path / "config.local.json.bak",
            config_apply_summary=tmp_path / "config_apply_summary.json",
            readiness_auto_configure=tmp_path / "readiness_auto_configure.json",
            observations_dir=tmp_path / "observations",
            dataset_dir=tmp_path / "dataset",
        ),
    )
    briefing = load_json(out / "A8_briefing.json")
    environment_step = next(step for step in briefing["pipeline_steps"] if step["id"] == "environment_check")

    assert str(config.as_posix()) in environment_step["command"]
