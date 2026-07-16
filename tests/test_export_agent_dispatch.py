from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.export_agent_dispatch import export_agent_dispatch
from tools.plan_offline_pipeline import PipelinePaths


def write_file(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("{}", encoding="utf-8")


def isolated_pipeline_paths(tmp_path: Path) -> PipelinePaths:
    return PipelinePaths(
        config=tmp_path / "config.local.json",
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
        ocr_image=tmp_path / "calibration_screenshot.png",
    )


def test_export_repo_agent_dispatch_board(tmp_path: Path) -> None:
    out = tmp_path / "agent_dispatch.json"

    board = export_agent_dispatch(ROOT / "work_packages.json", ROOT / "docs" / "agent_briefings" / "manifest.json", out)

    assert board["format"] == "agent_dispatch_board_v1"
    assert board["agent_count"] == 10
    assert "A8" in {agent["id"] for agent in board["agents"]}
    assert out.is_file()


def test_dispatch_marks_agents_with_ready_pipeline_steps(tmp_path: Path) -> None:
    out = tmp_path / "agent_dispatch.json"
    pipeline_paths = isolated_pipeline_paths(tmp_path)
    write_file(pipeline_paths.config)
    write_file(pipeline_paths.ocr_image)

    board = export_agent_dispatch(
        ROOT / "work_packages.json",
        ROOT / "docs" / "agent_briefings" / "manifest.json",
        out,
        pipeline_paths,
    )
    by_id = {agent["id"]: agent for agent in board["agents"]}

    assert by_id["A8"]["dispatch_status"] == "ready"
    assert by_id["A10"]["dispatch_status"] == "ready"
    assert "A8" in board["next_ready_agents"]
    assert any(step["id"] == "environment_check" for step in by_id["A8"]["ready_pipeline_steps"])
    assert any(step["id"] == "seed_ocr_annotations" for step in by_id["A10"]["ready_pipeline_steps"])


def test_dispatch_includes_briefing_and_acceptance_metadata(tmp_path: Path) -> None:
    out = tmp_path / "agent_dispatch.json"

    board = export_agent_dispatch(ROOT / "work_packages.json", ROOT / "docs" / "agent_briefings" / "manifest.json", out)
    a10 = next(agent for agent in board["agents"] if agent["id"] == "A10")

    assert a10["briefing_path"].endswith("A10_briefing.json")
    assert a10["acceptance"]["command_count"] == 1
    assert a10["acceptance"]["safe_command_count"] == 1
    assert "test_seed_ocr_annotations.py" in a10["acceptance"]["commands"][0]["command"]


def test_dispatch_respects_custom_pipeline_paths(tmp_path: Path) -> None:
    config = tmp_path / "config.local.json"
    write_file(config)
    out = tmp_path / "agent_dispatch.json"

    board = export_agent_dispatch(
        ROOT / "work_packages.json",
        ROOT / "docs" / "agent_briefings" / "manifest.json",
        out,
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
            ocr_image=tmp_path / "calibration_screenshot.png",
        ),
    )
    a8 = next(agent for agent in board["agents"] if agent["id"] == "A8")
    environment_step = next(step for step in a8["ready_pipeline_steps"] if step["id"] == "environment_check")

    assert str(config.as_posix()) in environment_step["command"]
