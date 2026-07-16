from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.export_live_readiness_status import export_live_readiness_status
from tools.export_live_window_diagnostics import export_live_window_diagnostics

LIVE_STATUS_REFRESH_FORMAT = "live_status_refresh_v1"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Refresh live Dota 2 window diagnostics and readiness status.")
    parser.add_argument("--config", type=Path, default=Path("config.local.json"))
    parser.add_argument("--title", type=str, default=None)
    parser.add_argument("--readiness", type=Path, default=Path("recording_readiness.json"))
    parser.add_argument("--auto-configure", type=Path, default=Path("readiness_auto_configure.json"))
    parser.add_argument("--history", type=Path, default=Path("recording_readiness_history.jsonl"))
    parser.add_argument("--screen-phase", type=Path, default=Path("dota_screen_phase.json"))
    parser.add_argument("--window-diagnostics", type=Path, default=Path("live_window_diagnostics.json"))
    parser.add_argument("--project-input-plan", type=Path, default=Path("docs/project_input_plan.json"))
    parser.add_argument("--execution-queue", type=Path, default=Path("docs/agent_execution_queue.json"))
    parser.add_argument("--status-out", type=Path, default=Path("live_readiness_status.json"))
    parser.add_argument("--out", type=Path, default=Path("live_status_refresh.json"))
    parser.add_argument("--json-only", action="store_true", help="Only print JSON, not the one-line human summary.")
    return parser.parse_args()


def write_json(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def one_line(status: dict[str, Any]) -> str:
    wait = status.get("wait_summary") if isinstance(status.get("wait_summary"), dict) else {}
    stage = wait.get("stage") or "unknown"
    phase = wait.get("phase") or "unknown"
    progress = wait.get("stability_progress") or "n/a"
    action = wait.get("operator_next_action") or status.get("operator_next_action") or "unknown"
    ready = status.get("ready")
    return f"ready={ready} stage={stage} phase={phase} stable={progress} action={action}"


def refresh_live_status(
    *,
    config_path: Path,
    title: str | None = None,
    readiness_path: Path = Path("recording_readiness.json"),
    auto_configure_path: Path = Path("readiness_auto_configure.json"),
    history_path: Path = Path("recording_readiness_history.jsonl"),
    screen_phase_path: Path = Path("dota_screen_phase.json"),
    window_diagnostics_path: Path = Path("live_window_diagnostics.json"),
    project_input_plan_path: Path = Path("docs/project_input_plan.json"),
    execution_queue_path: Path = Path("docs/agent_execution_queue.json"),
    status_out_path: Path = Path("live_readiness_status.json"),
) -> dict[str, Any]:
    diagnostics = export_live_window_diagnostics(config_path=config_path, title=title)
    write_json(window_diagnostics_path, diagnostics)
    status = export_live_readiness_status(
        readiness_path=readiness_path,
        auto_configure_path=auto_configure_path,
        history_path=history_path,
        screen_phase_path=screen_phase_path,
        window_diagnostics_path=window_diagnostics_path,
        project_input_plan_path=project_input_plan_path,
        execution_queue_path=execution_queue_path,
    )
    write_json(status_out_path, status)
    summary = {
        "format": LIVE_STATUS_REFRESH_FORMAT,
        "valid": True,
        "line": one_line(status),
        "ready": status.get("ready"),
        "wait_summary": status.get("wait_summary"),
        "window_diagnostics": status.get("window_diagnostics"),
        "outputs": {
            "window_diagnostics": window_diagnostics_path.as_posix(),
            "live_readiness_status": status_out_path.as_posix(),
        },
    }
    return summary


def main() -> None:
    args = parse_args()
    summary = refresh_live_status(
        config_path=args.config,
        title=args.title,
        readiness_path=args.readiness,
        auto_configure_path=args.auto_configure,
        history_path=args.history,
        screen_phase_path=args.screen_phase,
        window_diagnostics_path=args.window_diagnostics,
        project_input_plan_path=args.project_input_plan,
        execution_queue_path=args.execution_queue,
        status_out_path=args.status_out,
    )
    write_json(args.out, summary)
    if args.json_only:
        print(json.dumps(summary, ensure_ascii=False))
    else:
        print(summary["line"])


if __name__ == "__main__":
    main()
