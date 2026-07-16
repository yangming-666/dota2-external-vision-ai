from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.validate_live_readiness_probe_run import validate_live_readiness_probe_run


def write_json(path: Path, data: dict) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path


def probe_run() -> dict:
    return {
        "format": "agent_execution_queue_run_v1",
        "valid": True,
        "execute": True,
        "refresh": True,
        "group": "live_readiness",
        "live_timeout_override_seconds": 5.0,
        "live_probe": True,
        "selected_count": 1,
        "results": [
            {
                "agent_id": "A8",
                "action_kind": "run_pipeline_step",
                "target": "check_recording_readiness",
                "status": "waiting",
                "valid": True,
                "result": {
                    "format": "direct_queue_command_run_v1",
                    "valid": True,
                    "command": (
                        "python tools/auto_configure_readiness.py --config config.local.json "
                        "--out readiness_auto_configure.json --timeout 5 --max-reconfigurations 1"
                    ),
                    "safe_to_execute": True,
                    "status": "waiting",
                    "exit_code": 2,
                    "diagnostic_result": True,
                },
            }
        ],
    }


def live_status(ready: bool = False) -> dict:
    return {"format": "live_readiness_status_v1", "valid": True, "ready": ready}


def test_validate_repo_live_readiness_probe_run() -> None:
    summary = validate_live_readiness_probe_run(
        run_path=ROOT / "live_readiness_probe_run.json",
        live_readiness_status_path=ROOT / "live_readiness_status.json",
    )

    assert summary["format"] == "live_readiness_probe_run_validation_v1"
    assert summary["valid"] is True
    assert summary["error_count"] == 0


def test_validate_live_readiness_probe_run_accepts_waiting_diagnostic(tmp_path: Path) -> None:
    summary = validate_live_readiness_probe_run(
        run_path=write_json(tmp_path / "live_readiness_probe_run.json", probe_run()),
        live_readiness_status_path=write_json(tmp_path / "live_readiness_status.json", live_status()),
    )

    assert summary["valid"] is True


def test_validate_live_readiness_probe_run_rejects_recording_command(tmp_path: Path) -> None:
    run = probe_run()
    run["results"][0]["result"]["command"] += " --execute-recording"

    summary = validate_live_readiness_probe_run(
        run_path=write_json(tmp_path / "live_readiness_probe_run.json", run),
        live_readiness_status_path=write_json(tmp_path / "live_readiness_status.json", live_status()),
    )

    assert summary["valid"] is False
    assert any(issue["code"] == "probe_command_records_observations" for issue in summary["issues"])


def test_validate_live_readiness_probe_run_rejects_non_diagnostic_timeout(tmp_path: Path) -> None:
    run = probe_run()
    run["results"][0]["result"]["diagnostic_result"] = False
    run["results"][0]["result"]["status"] = "failed"

    summary = validate_live_readiness_probe_run(
        run_path=write_json(tmp_path / "live_readiness_probe_run.json", run),
        live_readiness_status_path=write_json(tmp_path / "live_readiness_status.json", live_status()),
    )

    assert summary["valid"] is False
    assert any(issue["code"] == "probe_not_ready_not_diagnostic" for issue in summary["issues"])
