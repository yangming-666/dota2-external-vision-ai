from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.export_agent_dispatch import export_agent_dispatch
from tools.export_agent_handoffs import export_agent_handoffs
from tools.export_project_input_plan import wait_for_recording_readiness_command
from tools.plan_offline_pipeline import PipelinePaths


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def write_file(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("{}", encoding="utf-8")


def export_a10_ready_dispatch(tmp_path: Path) -> Path:
    config = tmp_path / "config.local.json"
    ocr_image = tmp_path / "calibration_screenshot.png"
    dispatch = tmp_path / "agent_dispatch.json"
    write_file(config)
    write_file(ocr_image)
    export_agent_dispatch(
        ROOT / "work_packages.json",
        ROOT / "docs" / "agent_briefings" / "manifest.json",
        dispatch,
        PipelinePaths(
            config=config,
            environment_check=tmp_path / "environment_check.json",
            recording_readiness=tmp_path / "recording_readiness.json",
            suggested_config=tmp_path / "config.suggested.json",
            config_suggestion=tmp_path / "config_suggestion.json",
            config_backup=tmp_path / "config.local.json.bak",
            config_apply_summary=tmp_path / "config_apply_summary.json",
            readiness_auto_configure=tmp_path / "readiness_auto_configure.json",
            observations_dir=tmp_path / "observations",
            dataset_dir=tmp_path / "dataset",
            ocr_annotations=tmp_path / "ocr_annotations.json",
            ocr_image=ocr_image,
        ),
    )
    return dispatch


def test_export_single_agent_handoff(tmp_path: Path) -> None:
    out = tmp_path / "handoffs"

    manifest = export_agent_handoffs(
        ROOT / "docs" / "agent_tasks" / "manifest.json",
        ROOT / "docs" / "agent_briefings" / "manifest.json",
        ROOT / "docs" / "agent_dispatch.json",
        ROOT / "dependency_decisions.json",
        out,
        ["A10"],
    )

    assert manifest["format"] == "agent_handoffs_manifest_v1"
    assert manifest["handoff_count"] == 1
    assert (out / "A10_handoff.json").is_file()


def test_handoff_merges_task_card_briefing_dispatch_and_decisions(tmp_path: Path) -> None:
    out = tmp_path / "handoffs"
    dispatch = export_a10_ready_dispatch(tmp_path)
    export_agent_handoffs(
        ROOT / "docs" / "agent_tasks" / "manifest.json",
        ROOT / "docs" / "agent_briefings" / "manifest.json",
        dispatch,
        ROOT / "dependency_decisions.json",
        out,
        ["A10"],
    )

    handoff = load_json(out / "A10_handoff.json")
    decision_ids = {decision["subsystem_id"] for decision in handoff["dependency_decisions"]}

    assert handoff["format"] == "agent_handoff_v1"
    assert handoff["agent"]["id"] == "A10"
    assert "# A10: HUD OCR" in handoff["task_card"]["markdown"]
    assert "tools/seed_ocr_annotations.py" in handoff["briefing"]["owned_paths"]
    assert handoff["dispatch"]["dispatch_status"] == "ready"
    assert handoff["recommended_next_action"]["id"] == "seed_ocr_annotations"
    assert handoff["recommended_next_action"]["command"].startswith("python tools/seed_ocr_annotations.py")
    assert "hud_ocr" in decision_ids
    assert handoff["briefing"]["tool_selection_scorecards"][0]["selected_tool"] == "RapidOCR"
    assert isinstance(handoff["briefing"]["agent_execution_units"], list)


def test_export_all_handoffs(tmp_path: Path) -> None:
    out = tmp_path / "handoffs"

    manifest = export_agent_handoffs(
        ROOT / "docs" / "agent_tasks" / "manifest.json",
        ROOT / "docs" / "agent_briefings" / "manifest.json",
        ROOT / "docs" / "agent_dispatch.json",
        ROOT / "dependency_decisions.json",
        out,
    )

    assert manifest["handoff_count"] == 10
    assert (out / "A1_handoff.json").is_file()
    assert (out / "A8_handoff.json").is_file()
    a8 = load_json(out / "A8_handoff.json")
    assert a8["recommended_next_action"]["id"] == "check_recording_readiness"
    assert a8["recommended_next_action"]["command"] == wait_for_recording_readiness_command()
    assert "--execute-recording" in a8["recommended_next_action"]["command"]


def test_export_handoffs_rejects_unknown_agent(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="unknown agent"):
        export_agent_handoffs(
            ROOT / "docs" / "agent_tasks" / "manifest.json",
            ROOT / "docs" / "agent_briefings" / "manifest.json",
            ROOT / "docs" / "agent_dispatch.json",
            ROOT / "dependency_decisions.json",
            tmp_path / "handoffs",
            ["A99"],
        )
