from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.export_technical_selection_backlog import (  # noqa: E402
    export_technical_selection_backlog,
    export_technical_selection_backlog_from_matrix,
    render_markdown,
)


def test_export_technical_selection_backlog_from_repo_matrix() -> None:
    backlog = export_technical_selection_backlog(ROOT / "dependency_matrix.json")
    by_id = {entry["subsystem_id"]: entry for entry in backlog["entries"]}

    assert backlog["format"] == "technical_selection_backlog_v1"
    assert backlog["valid"] is True
    assert backlog["entry_count"] >= 6
    assert by_id["hud_ocr"]["recommended_first_tool"] == "RapidOCR"
    assert by_id["tracking"]["recommended_first_tool"] == "Norfair"
    assert by_id["world_detection"]["recommended_first_tool"] == "RF-DETR"
    assert "pipeline_infra" not in by_id
    assert by_id["policy"]["recommended_first_tool"] == "py_trees"
    assert by_id["evaluation"]["recommended_first_tool"] == "Polars"
    assert by_id["input_safety"]["recommended_first_tool"] == "dry-run backend"
    assert by_id["input_safety"]["recommended_first_role"] == "default_input_safety_backend"
    assert by_id["hud_ocr"]["verification"]


def test_export_technical_selection_backlog_ranks_missing_dependencies() -> None:
    matrix = {
        "format": "dependency_capability_matrix_v1",
        "entries": [
            {
                "subsystem_id": "hud_ocr",
                "owner": "A10",
                "name": "HUD OCR",
                "phase": "adapter_boundary",
                "state": "blocked_by_missing_python_modules",
                "recommended": [
                    {"tool": "PaddleOCR", "kind": "python_module", "module": "paddleocr", "available": False},
                    {"tool": "RapidOCR", "kind": "python_module", "module": "rapidocr", "available": False},
                ],
                "fallback": [],
                "blocked_until": ["labels"],
                "missing_python_modules": ["paddleocr", "rapidocr"],
                "unmapped_tools": [],
            }
        ],
    }

    backlog = export_technical_selection_backlog_from_matrix(matrix, "fixture")
    entry = backlog["entries"][0]

    assert entry["recommended_first_tool"] == "RapidOCR"
    assert entry["recommended_first_role"] == "primary_ocr_engine"
    assert entry["priority"] == 105
    assert entry["candidates"][0]["tool"] == "RapidOCR"


def test_render_markdown_contains_selection_table() -> None:
    backlog = export_technical_selection_backlog(ROOT / "dependency_matrix.json")
    text = render_markdown(backlog)

    assert "# Technical Selection Backlog" in text
    assert "| Priority | Owner | Subsystem | First Tool | State | Verification |" in text
    assert "RF-DETR" in text


def test_export_technical_selection_backlog_requires_matrix_format(tmp_path: Path) -> None:
    path = tmp_path / "dependency_matrix.json"
    path.write_text(json.dumps({"format": "wrong"}), encoding="utf-8")

    with pytest.raises(ValueError, match="dependency_capability_matrix_v1"):
        export_technical_selection_backlog(path)
