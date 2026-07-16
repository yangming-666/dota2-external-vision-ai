from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.export_dependency_install_plan import (
    export_dependency_install_plan,
    export_dependency_install_plan_from_matrix,
    install_command,
)


def write_matrix(path: Path) -> None:
    path.write_text(
        json.dumps(
            {
                "format": "dependency_capability_matrix_v1",
                "entries": [
                    {
                        "subsystem_id": "hud_ocr",
                        "owner": "A10",
                        "state": "blocked_by_missing_python_modules",
                        "license_review": "verified_permissive",
                        "risk_level": "low",
                        "recommended": [
                            {"tool": "RapidOCR", "kind": "python_module", "module": "rapidocr", "available": False}
                        ],
                        "missing_python_modules": ["rapidocr", "paddleocr"],
                        "blocked_until": ["labels"],
                    },
                    {
                        "subsystem_id": "world_detection",
                        "owner": "A3",
                        "state": "blocked_by_project_inputs",
                        "license_review": "needs_review",
                        "risk_level": "medium",
                        "recommended": [
                            {"tool": "MMDetection", "kind": "python_module", "module": "mmdet", "available": False}
                        ],
                        "missing_python_modules": ["mmdet"],
                        "blocked_until": ["labeled samples"],
                    },
                    {
                        "subsystem_id": "state_fusion",
                        "owner": "A9",
                        "state": "ready",
                        "license_review": "stdlib_or_internal",
                        "risk_level": "low",
                        "recommended": [],
                        "missing_python_modules": [],
                        "blocked_until": [],
                    },
                ],
            }
        ),
        encoding="utf-8",
    )


def test_install_command_prefers_project_extra_when_available() -> None:
    assert install_command(["rapidocr"]) == "pip install -e .[rapidocr]"
    assert install_command(["ruff"]) == "pip install -e .[dev]"
    assert install_command(["dxcam"]) == "pip install -e .[capture-fast]"
    assert install_command(["supervision"]) == "pip install -e .[annotation-utils]"
    assert install_command(["paddleocr"]) == "pip install paddleocr"


def test_export_dependency_install_plan_recommends_only_allowed_installs(tmp_path: Path) -> None:
    matrix = tmp_path / "dependency_matrix.json"
    write_matrix(matrix)

    plan = export_dependency_install_plan(matrix)
    by_id = {entry["subsystem_id"]: entry for entry in plan["entries"]}

    assert plan["format"] == "dependency_install_plan_v1"
    assert by_id["hud_ocr"]["action"] == "install_python_modules"
    assert by_id["hud_ocr"]["command"] == "pip install -e .[rapidocr]"
    assert by_id["world_detection"]["action"] == "satisfy_project_inputs"
    assert by_id["world_detection"]["command"] is None
    assert by_id["state_fusion"]["action"] == "none"


def test_export_dependency_install_plan_filters_by_agent(tmp_path: Path) -> None:
    matrix = tmp_path / "dependency_matrix.json"
    write_matrix(matrix)

    plan = export_dependency_install_plan(matrix, ["A10"])

    assert plan["agent_filter"] == ["A10"]
    assert plan["entry_count"] == 1
    assert plan["entries"][0]["subsystem_id"] == "hud_ocr"


def test_export_dependency_install_plan_rejects_unknown_agent(tmp_path: Path) -> None:
    matrix = tmp_path / "dependency_matrix.json"
    write_matrix(matrix)

    with pytest.raises(ValueError, match="unknown agent"):
        export_dependency_install_plan(matrix, ["A99"])


def test_export_dependency_install_plan_requires_matrix_format(tmp_path: Path) -> None:
    matrix = tmp_path / "dependency_matrix.json"
    matrix.write_text(json.dumps({"format": "wrong"}), encoding="utf-8")

    with pytest.raises(ValueError, match="dependency_capability_matrix_v1"):
        export_dependency_install_plan(matrix)


def test_export_dependency_install_plan_from_matrix_uses_source_label(tmp_path: Path) -> None:
    matrix_path = tmp_path / "dependency_matrix.json"
    write_matrix(matrix_path)
    matrix = json.loads(matrix_path.read_text(encoding="utf-8"))

    plan = export_dependency_install_plan_from_matrix(matrix, "generated")

    assert plan["source_dependency_matrix"] == "generated"
    assert plan["entry_count"] == 3
