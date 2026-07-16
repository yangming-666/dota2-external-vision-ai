from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.export_dependency_matrix import export_dependency_matrix


def write_json(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data), encoding="utf-8")


def test_export_dependency_matrix_summarizes_capability_states(tmp_path: Path) -> None:
    stack = tmp_path / "open_source_stack.json"
    decisions = tmp_path / "dependency_decisions.json"
    write_json(
        stack,
        {
            "format": "open_source_stack_v1",
            "subsystems": [
                {"id": "policy", "owner": "A4", "name": "Policy"},
                {"id": "pipeline_infra", "owner": "A8", "name": "Pipeline"},
                {"id": "detector", "owner": "A3", "name": "Detector"},
                {"id": "event_bus", "owner": "A8", "name": "Events"},
            ],
        },
    )
    write_json(
        decisions,
        {
            "format": "dependency_decisions_v1",
            "decisions": [
                {
                    "subsystem_id": "policy",
                    "phase": "integrated",
                    "recommended_tools": ["pure Python rule functions"],
                    "fallback_tools": [],
                    "license_review": "stdlib_or_internal",
                    "risk_level": "low",
                    "blocked_until": [],
                },
                {
                    "subsystem_id": "pipeline_infra",
                    "phase": "integrated",
                    "recommended_tools": ["pytest"],
                    "fallback_tools": [],
                    "license_review": "verified_permissive",
                    "risk_level": "low",
                    "blocked_until": [],
                },
                {
                    "subsystem_id": "detector",
                    "phase": "adapter_boundary",
                    "recommended_tools": ["MMDetection"],
                    "fallback_tools": [],
                    "license_review": "needs_review",
                    "risk_level": "medium",
                    "blocked_until": [],
                },
                {
                    "subsystem_id": "event_bus",
                    "phase": "defer",
                    "recommended_tools": ["asyncio"],
                    "fallback_tools": ["Prefect"],
                    "license_review": "needs_review",
                    "risk_level": "medium",
                    "blocked_until": ["measured need"],
                },
            ],
        },
    )

    matrix = export_dependency_matrix(stack, decisions)
    by_id = {entry["subsystem_id"]: entry for entry in matrix["entries"]}

    assert matrix["format"] == "dependency_capability_matrix_v1"
    assert by_id["policy"]["state"] == "ready"
    assert by_id["policy"]["recommended"][0]["kind"] == "internal_or_stdlib"
    assert by_id["pipeline_infra"]["recommended"][0]["module"] == "pytest"
    assert by_id["pipeline_infra"]["state"] == "ready"
    assert by_id["detector"]["state"] in {"ready", "blocked_by_missing_python_modules"}
    assert by_id["event_bus"]["state"] == "deferred"
    assert matrix["owner_counts"]["A8"]["ready"] == 1
    assert matrix["owner_counts"]["A8"]["deferred"] == 1


def test_export_dependency_matrix_reports_missing_python_modules(tmp_path: Path) -> None:
    stack = tmp_path / "open_source_stack.json"
    decisions = tmp_path / "dependency_decisions.json"
    write_json(stack, {"format": "open_source_stack_v1", "subsystems": [{"id": "ocr", "owner": "A10", "name": "OCR"}]})
    write_json(
        decisions,
        {
            "format": "dependency_decisions_v1",
            "decisions": [
                {
                    "subsystem_id": "ocr",
                    "phase": "integrated",
                    "recommended_tools": ["RapidOCR"],
                    "fallback_tools": ["Tesseract for fixed high-contrast numeric ROIs"],
                    "license_review": "verified_permissive",
                    "risk_level": "low",
                    "blocked_until": [],
                }
            ],
        },
    )

    matrix = export_dependency_matrix(stack, decisions)
    entry = matrix["entries"][0]

    assert entry["state"] in {"ready", "blocked_by_missing_python_modules"}
    assert "rapidocr" in {item["module"] for item in entry["recommended"] if item.get("module")}
    assert "missing_python_modules" in entry


def test_export_dependency_matrix_can_defer_heavy_installs_until_project_inputs(tmp_path: Path) -> None:
    stack = tmp_path / "open_source_stack.json"
    decisions = tmp_path / "dependency_decisions.json"
    write_json(
        stack,
        {"format": "open_source_stack_v1", "subsystems": [{"id": "detector", "owner": "A3", "name": "Detector"}]},
    )
    write_json(
        decisions,
        {
            "format": "dependency_decisions_v1",
            "decisions": [
                {
                    "subsystem_id": "detector",
                    "phase": "adapter_boundary",
                    "recommended_tools": ["RF-DETR"],
                    "fallback_tools": [],
                    "license_review": "needs_review",
                    "risk_level": "medium",
                    "install_after_project_inputs": True,
                    "blocked_until": ["labeled samples"],
                }
            ],
        },
    )

    entry = export_dependency_matrix(stack, decisions)["entries"][0]

    assert entry["install_after_project_inputs"] is True
    assert entry["state"] == "blocked_by_project_inputs"
    assert "rfdetr" in entry["missing_python_modules"]


def test_export_dependency_matrix_reports_numpy_constraint_conflicts(tmp_path: Path, monkeypatch) -> None:
    import tools.export_dependency_matrix as matrix_module

    monkeypatch.setattr(matrix_module, "module_available", lambda name: name in {"norfair", "numpy"})
    monkeypatch.setattr(matrix_module, "installed_version", lambda name: "2.5.1" if name == "numpy" else "2.3.0")

    stack = tmp_path / "open_source_stack.json"
    decisions = tmp_path / "dependency_decisions.json"
    write_json(
        stack,
        {"format": "open_source_stack_v1", "subsystems": [{"id": "tracking", "owner": "A3", "name": "Tracking"}]},
    )
    write_json(
        decisions,
        {
            "format": "dependency_decisions_v1",
            "decisions": [
                {
                    "subsystem_id": "tracking",
                    "phase": "integrated",
                    "recommended_tools": ["Norfair"],
                    "fallback_tools": [],
                    "license_review": "needs_review",
                    "risk_level": "medium",
                    "blocked_until": [],
                }
            ],
        },
    )

    matrix = export_dependency_matrix(stack, decisions)
    conflict = matrix["dependency_conflicts"][0]

    assert conflict["module"] == "norfair"
    assert conflict["constraint"] == "numpy<2"
    assert conflict["installed_numpy"] == "2.5.1"


def test_export_dependency_matrix_maps_capture_fallback_modules(tmp_path: Path) -> None:
    stack = tmp_path / "open_source_stack.json"
    decisions = tmp_path / "dependency_decisions.json"
    write_json(
        stack,
        {"format": "open_source_stack_v1", "subsystems": [{"id": "capture", "owner": "A1", "name": "Capture"}]},
    )
    write_json(
        decisions,
        {
            "format": "dependency_decisions_v1",
            "decisions": [
                {
                    "subsystem_id": "capture",
                    "phase": "integrated",
                    "recommended_tools": ["mss"],
                    "fallback_tools": ["DXcam", "windows-capture"],
                    "license_review": "needs_review",
                    "risk_level": "medium",
                    "blocked_until": [],
                }
            ],
        },
    )

    matrix = export_dependency_matrix(stack, decisions)
    fallback_modules = {item["tool"]: item.get("module") for item in matrix["entries"][0]["fallback"]}

    assert fallback_modules["DXcam"] == "dxcam"
    assert fallback_modules["windows-capture"] == "windows_capture"


def test_export_dependency_matrix_reports_unmapped_tools(tmp_path: Path) -> None:
    stack = tmp_path / "open_source_stack.json"
    decisions = tmp_path / "dependency_decisions.json"
    write_json(
        stack, {"format": "open_source_stack_v1", "subsystems": [{"id": "custom", "owner": "A7", "name": "Custom"}]}
    )
    write_json(
        decisions,
        {
            "format": "dependency_decisions_v1",
            "decisions": [
                {
                    "subsystem_id": "custom",
                    "phase": "integrated",
                    "recommended_tools": ["UnknownLib"],
                    "fallback_tools": [],
                    "license_review": "verified_permissive",
                    "risk_level": "low",
                    "blocked_until": [],
                }
            ],
        },
    )

    matrix = export_dependency_matrix(stack, decisions)

    assert matrix["entries"][0]["unmapped_tools"] == ["UnknownLib"]
