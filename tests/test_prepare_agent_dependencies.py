from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.prepare_agent_dependencies import is_safe_install_command, prepare_agent_dependencies


def write_plan(path: Path) -> Path:
    path.write_text(
        json.dumps(
            {
                "format": "dependency_install_plan_v1",
                "source_dependency_matrix": "dependency_matrix.json",
                "agent_filter": [],
                "entry_count": 3,
                "entries": [
                    {
                        "subsystem_id": "hud_ocr",
                        "owner": "A10",
                        "action": "install_python_modules",
                        "command": "pip install -e .[rapidocr]",
                        "reason": "Recommended Python modules are missing.",
                    },
                    {
                        "subsystem_id": "world_detection",
                        "owner": "A3",
                        "action": "install_python_modules",
                        "command": "pip install mmdet rfdetr yolox",
                        "reason": "Recommended Python modules are missing.",
                    },
                    {
                        "subsystem_id": "input_safety",
                        "owner": "A5",
                        "action": "satisfy_project_inputs",
                        "command": None,
                        "reason": "Project inputs or quality gates must be completed.",
                    },
                ],
            }
        ),
        encoding="utf-8",
    )
    return path


def test_is_safe_install_command_accepts_only_pip_install_shapes() -> None:
    assert is_safe_install_command("pip install -e .[rapidocr]") is True
    assert is_safe_install_command("python -m pip install norfair") is True
    assert is_safe_install_command("py -m pip install norfair") is True
    assert is_safe_install_command("pip uninstall norfair") is False
    assert is_safe_install_command("pip install norfair && echo bad") is False
    assert is_safe_install_command("powershell pip install norfair") is False


def test_prepare_agent_dependencies_plans_safe_installs_without_execution(tmp_path: Path) -> None:
    summary = prepare_agent_dependencies(
        plan_path=write_plan(tmp_path / "dependency_install_plan.json"),
        matrix_path=tmp_path / "dependency_matrix.json",
    )

    assert summary["format"] == "agent_dependency_prepare_v1"
    assert summary["execute"] is False
    assert summary["valid"] is True
    assert summary["installable_count"] == 2
    assert summary["planned_install_count"] == 2
    assert [item["status"] for item in summary["results"]] == ["planned", "planned", "skipped"]


def test_prepare_agent_dependencies_filters_by_agent(tmp_path: Path) -> None:
    summary = prepare_agent_dependencies(
        plan_path=write_plan(tmp_path / "dependency_install_plan.json"),
        matrix_path=tmp_path / "dependency_matrix.json",
        agent_ids=["A10"],
    )

    assert summary["agent_filter"] == ["A10"]
    assert summary["entry_count"] == 1
    assert summary["results"][0]["subsystem_id"] == "hud_ocr"


def test_prepare_agent_dependencies_executes_with_injected_runner(tmp_path: Path) -> None:
    calls: list[tuple[str, Path]] = []

    def runner(command: str, cwd: Path) -> dict:
        calls.append((command, cwd))
        return {"exit_code": 0, "duration_seconds": 0.01, "stdout_tail": "ok", "stderr_tail": ""}

    summary = prepare_agent_dependencies(
        plan_path=write_plan(tmp_path / "dependency_install_plan.json"),
        matrix_path=tmp_path / "dependency_matrix.json",
        agent_ids=["A10"],
        execute=True,
        command_runner=runner,
        cwd=tmp_path,
    )

    assert summary["valid"] is True
    assert summary["results"][0]["status"] == "passed"
    assert calls == [("pip install -e .[rapidocr]", tmp_path)]


def test_prepare_agent_dependencies_marks_unsafe_install_command(tmp_path: Path) -> None:
    plan = write_plan(tmp_path / "dependency_install_plan.json")
    data = json.loads(plan.read_text(encoding="utf-8"))
    data["entries"][0]["command"] = "pip install rapidocr && echo bad"
    plan.write_text(json.dumps(data), encoding="utf-8")

    summary = prepare_agent_dependencies(
        plan_path=plan,
        matrix_path=tmp_path / "dependency_matrix.json",
        agent_ids=["A10"],
        execute=True,
    )

    assert summary["valid"] is False
    assert summary["results"][0]["status"] == "unsafe"


def test_prepare_agent_dependencies_cli_writes_plan(tmp_path: Path) -> None:
    plan = write_plan(tmp_path / "dependency_install_plan.json")
    out = tmp_path / "dependency_prepare.json"

    completed = subprocess.run(
        [
            sys.executable,
            str(ROOT / "tools" / "prepare_agent_dependencies.py"),
            "--plan",
            str(plan),
            "--matrix",
            str(tmp_path / "dependency_matrix.json"),
            "--agent",
            "A10",
            "--out",
            str(out),
        ],
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=False,
    )

    assert completed.returncode == 0
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["format"] == "agent_dependency_prepare_v1"
    assert data["entry_count"] == 1
