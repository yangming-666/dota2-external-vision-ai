from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.export_dependency_install_plan import export_dependency_install_plan
from tools.validate_dependency_install_plan import validate_dependency_install_plan


def write_json(path: Path, data: dict) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path


def generated_plan() -> dict:
    return export_dependency_install_plan(Path("dependency_matrix.json"))


def test_validate_repo_dependency_install_plan() -> None:
    summary = validate_dependency_install_plan(
        plan_path=ROOT / "dependency_install_plan.json",
        matrix_path=ROOT / "dependency_matrix.json",
    )

    assert summary["format"] == "dependency_install_plan_validation_v1"
    assert summary["valid"] is True
    assert summary["error_count"] == 0


def test_validate_dependency_install_plan_accepts_matching_generated_file(tmp_path: Path) -> None:
    plan_path = write_json(tmp_path / "dependency_install_plan.json", generated_plan())

    summary = validate_dependency_install_plan(plan_path=plan_path, matrix_path=ROOT / "dependency_matrix.json")

    assert summary["valid"] is True


def test_validate_dependency_install_plan_rejects_stale_entry_count(tmp_path: Path) -> None:
    plan = generated_plan()
    plan["entry_count"] += 1
    plan_path = write_json(tmp_path / "dependency_install_plan.json", plan)

    summary = validate_dependency_install_plan(plan_path=plan_path, matrix_path=ROOT / "dependency_matrix.json")

    assert summary["valid"] is False
    assert any(issue["code"] == "dependency_install_plan_entry_count_mismatch" for issue in summary["issues"])


def test_validate_dependency_install_plan_rejects_install_without_command(tmp_path: Path) -> None:
    plan = generated_plan()
    plan["entries"][0]["action"] = "install_python_modules"
    plan["entries"][0]["command"] = None
    plan["entries"][0]["recommended_missing_python_modules"] = ["rapidocr"]
    plan_path = write_json(tmp_path / "dependency_install_plan.json", plan)

    summary = validate_dependency_install_plan(plan_path=plan_path, matrix_path=ROOT / "dependency_matrix.json")

    assert summary["valid"] is False
    assert any(issue["code"] == "dependency_install_plan_entries_mismatch" for issue in summary["issues"])
    assert any(issue["code"] == "dependency_install_plan_missing_install_command" for issue in summary["issues"])
