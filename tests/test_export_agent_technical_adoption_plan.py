from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.export_agent_technical_adoption_plan import (  # noqa: E402
    export_agent_technical_adoption_plan,
    export_agent_technical_adoption_plan_from_artifacts,
    render_markdown,
)


def technical_selection_fixture() -> dict:
    return {
        "format": "technical_selection_backlog_v1",
        "valid": True,
        "entries": [
            {
                "subsystem_id": "hud_ocr",
                "owner": "A10",
                "state": "blocked_by_missing_python_modules",
                "priority": 105,
                "recommended_first_tool": "RapidOCR",
                "recommended_first_role": "primary_ocr_engine",
                "selection_reason": "Use an existing OCR engine.",
                "blocked_until": ["labels"],
                "verification": ["exact match", "latency"],
                "candidates": [
                    {
                        "tool": "RapidOCR",
                        "kind": "python_module",
                        "module": "rapidocr",
                        "available": False,
                    }
                ],
            },
            {
                "subsystem_id": "pipeline_infra",
                "owner": "A8",
                "state": "blocked_by_missing_python_modules",
                "priority": 100,
                "recommended_first_tool": "ruff",
                "recommended_first_role": "dev_quality_gate",
                "selection_reason": "Fast lint gate.",
                "blocked_until": [],
                "verification": ["repo lint command"],
                "candidates": [
                    {
                        "tool": "ruff",
                        "kind": "python_module",
                        "module": "ruff",
                        "available": False,
                    }
                ],
            },
            {
                "subsystem_id": "evaluation",
                "owner": "A6",
                "state": "blocked_by_missing_python_modules",
                "priority": 94,
                "recommended_first_tool": "future Polars",
                "recommended_first_role": "first_large_eval_dataframe",
                "selection_reason": "Fast dataframe scans.",
                "blocked_until": ["non-trivial observations.jsonl corpus"],
                "verification": ["scan speed"],
                "candidates": [
                    {
                        "tool": "future Polars",
                        "kind": "python_module",
                        "module": "polars",
                        "available": False,
                    }
                ],
            },
        ],
    }


def install_plan_fixture() -> dict:
    return {
        "format": "dependency_install_plan_v1",
        "entries": [
            {
                "subsystem_id": "hud_ocr",
                "owner": "A10",
                "action": "install_python_modules",
                "command": "pip install -e .[rapidocr]",
            },
            {
                "subsystem_id": "pipeline_infra",
                "owner": "A8",
                "action": "install_python_modules",
                "command": "pip install -e .[dev]",
            },
            {
                "subsystem_id": "evaluation",
                "owner": "A6",
                "action": "install_python_modules",
                "command": "pip install polars",
            },
        ],
    }


def test_export_agent_technical_adoption_plan_combines_selection_and_install_actions() -> None:
    plan = export_agent_technical_adoption_plan_from_artifacts(
        technical_selection_fixture(),
        install_plan_fixture(),
        source_technical_selection="selection",
        source_dependency_install_plan="install",
    )

    by_id = {entry["subsystem_id"]: entry for entry in plan["actions"]}

    assert plan["format"] == "agent_technical_adoption_plan_v1"
    assert plan["valid"] is True
    assert plan["action_count"] == 3
    assert by_id["pipeline_infra"]["status"] == "install_then_verify"
    assert by_id["pipeline_infra"]["install_command"] == "pip install -e .[dev]"
    assert by_id["hud_ocr"]["status"] == "install_then_verify_when_inputs_ready"
    assert by_id["hud_ocr"]["verification_commands"][0].startswith("python tools/export_ocr_predictions.py")


def test_export_agent_technical_adoption_plan_prefers_first_candidate_install_command() -> None:
    selection = technical_selection_fixture()
    selection["entries"].append(
        {
            "subsystem_id": "world_detection",
            "owner": "A3",
            "state": "blocked_by_missing_python_modules",
            "priority": 102,
            "recommended_first_tool": "RF-DETR",
            "recommended_first_role": "modern_detector_candidate",
            "selection_reason": "Evaluate one detector first.",
            "blocked_until": ["labeled detection_manifest_v1 samples"],
            "verification": ["offline mAP"],
            "candidates": [
                {"tool": "RF-DETR", "kind": "python_module", "module": "rfdetr", "available": False},
                {"tool": "MMDetection", "kind": "python_module", "module": "mmdet", "available": False},
                {"tool": "YOLOX", "kind": "python_module", "module": "yolox", "available": False},
            ],
        }
    )
    install = install_plan_fixture()
    install["entries"].append(
        {
            "subsystem_id": "world_detection",
            "owner": "A3",
            "action": "install_python_modules",
            "command": "pip install mmdet rfdetr yolox",
        }
    )

    plan = export_agent_technical_adoption_plan_from_artifacts(
        selection,
        install,
        source_technical_selection="selection",
        source_dependency_install_plan="install",
    )
    by_id = {entry["subsystem_id"]: entry for entry in plan["actions"]}

    assert by_id["world_detection"]["install_command"] == "pip install rfdetr"


def test_export_agent_technical_adoption_plan_suppresses_deferred_install_command() -> None:
    selection = {
        "format": "technical_selection_backlog_v1",
        "valid": True,
        "entries": [
            {
                "subsystem_id": "event_bus",
                "owner": "A8",
                "state": "deferred",
                "priority": 20,
                "recommended_first_tool": "NATS JetStream",
                "recommended_first_role": "event_bus_later",
                "selection_reason": "Defer service split.",
                "blocked_until": ["measured need for async decoupling"],
                "verification": ["topic schema fit"],
                "candidates": [
                    {"tool": "NATS JetStream", "kind": "python_module", "module": "nats", "available": False},
                ],
            }
        ],
    }
    install = {
        "format": "dependency_install_plan_v1",
        "entries": [
            {
                "subsystem_id": "event_bus",
                "owner": "A8",
                "action": "defer",
                "command": "pip install nats-py",
            }
        ],
    }

    plan = export_agent_technical_adoption_plan_from_artifacts(
        selection,
        install,
        source_technical_selection="selection",
        source_dependency_install_plan="install",
    )

    assert plan["actions"][0]["status"] == "deferred"
    assert plan["actions"][0]["install_command"] is None


def test_export_agent_technical_adoption_plan_defers_later_profiles() -> None:
    selection = {
        "format": "technical_selection_backlog_v1",
        "valid": True,
        "entries": [
            {
                "subsystem_id": "pipeline_infra",
                "owner": "A8",
                "state": "ready",
                "priority": 54,
                "recommended_first_tool": "structlog later for richer logging",
                "recommended_first_role": "structured_logging_later",
                "selection_reason": "Only useful if JSONL events outgrow current helper.",
                "blocked_until": [],
                "verification": ["event schema compatibility"],
                "candidates": [
                    {
                        "tool": "structlog later for richer logging",
                        "kind": "python_module",
                        "module": "structlog",
                        "available": False,
                    }
                ],
            }
        ],
    }
    install = {"format": "dependency_install_plan_v1", "entries": []}

    plan = export_agent_technical_adoption_plan_from_artifacts(
        selection,
        install,
        source_technical_selection="selection",
        source_dependency_install_plan="install",
    )

    assert plan["actions"][0]["status"] == "deferred"
    assert plan["actions"][0]["install_command"] is None


def test_export_agent_technical_adoption_plan_filters_by_agent() -> None:
    plan = export_agent_technical_adoption_plan_from_artifacts(
        technical_selection_fixture(),
        install_plan_fixture(),
        source_technical_selection="selection",
        source_dependency_install_plan="install",
        agent_ids=["A8"],
    )

    assert plan["agent_filter"] == ["A8"]
    assert plan["agent_count"] == 1
    assert [entry["owner"] for entry in plan["actions"]] == ["A8"]


def test_export_agent_technical_adoption_plan_rejects_unknown_agent() -> None:
    with pytest.raises(ValueError, match="unknown agent"):
        export_agent_technical_adoption_plan_from_artifacts(
            technical_selection_fixture(),
            install_plan_fixture(),
            source_technical_selection="selection",
            source_dependency_install_plan="install",
            agent_ids=["A99"],
        )


def test_export_agent_technical_adoption_plan_from_repo_matrix() -> None:
    plan = export_agent_technical_adoption_plan(ROOT / "dependency_matrix.json")

    assert plan["format"] == "agent_technical_adoption_plan_v1"
    assert plan["action_count"] > 0
    assert any(entry["owner"] == "A10" and entry["recommended_first_tool"] == "RapidOCR" for entry in plan["actions"])
    assert any(entry["owner"] == "A4" and entry["recommended_first_tool"] == "py_trees" for entry in plan["actions"])
    assert any(
        entry["owner"] == "A5" and entry["recommended_first_tool"] == "dry-run backend" for entry in plan["actions"]
    )
    input_safety = next(entry for entry in plan["actions"] if entry["subsystem_id"] == "input_safety")
    assert input_safety["verification_commands"] == ["python -m pytest tests/test_actions.py"]


def test_render_markdown_includes_install_and_verification() -> None:
    plan = export_agent_technical_adoption_plan_from_artifacts(
        technical_selection_fixture(),
        install_plan_fixture(),
        source_technical_selection="selection",
        source_dependency_install_plan="install",
    )
    markdown = render_markdown(plan)

    assert "# Agent Technical Adoption Plan" in markdown
    assert "pip install -e .[rapidocr]" in markdown
    assert "exact match" in markdown


def test_export_agent_technical_adoption_plan_requires_formats() -> None:
    with pytest.raises(ValueError, match="technical_selection_backlog_v1"):
        export_agent_technical_adoption_plan_from_artifacts(
            {"format": "wrong"},
            install_plan_fixture(),
            source_technical_selection="selection",
            source_dependency_install_plan="install",
        )
    with pytest.raises(ValueError, match="dependency_install_plan_v1"):
        export_agent_technical_adoption_plan_from_artifacts(
            technical_selection_fixture(),
            {"format": "wrong"},
            source_technical_selection="selection",
            source_dependency_install_plan="install",
        )
