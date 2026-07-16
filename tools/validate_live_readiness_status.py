from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.export_live_readiness_status import STATUS_FORMAT, export_live_readiness_status

LIVE_READINESS_STATUS_VALIDATION_FORMAT = "live_readiness_status_validation_v1"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Validate live_readiness_status_v1 without waiting for Dota 2.")
    parser.add_argument("--status", type=Path, default=Path("live_readiness_status.json"))
    parser.add_argument("--readiness", type=Path, default=Path("recording_readiness.json"))
    parser.add_argument("--auto-configure", type=Path, default=Path("readiness_auto_configure.json"))
    parser.add_argument("--history", type=Path, default=Path("recording_readiness_history.jsonl"))
    parser.add_argument("--screen-phase", type=Path, default=Path("dota_screen_phase.json"))
    parser.add_argument("--window-diagnostics", type=Path, default=Path("live_window_diagnostics.json"))
    parser.add_argument("--project-input-plan", type=Path, default=Path("docs/project_input_plan.json"))
    parser.add_argument("--execution-queue", type=Path, default=Path("docs/agent_execution_queue.json"))
    parser.add_argument("--out", type=Path, default=None)
    return parser.parse_args()


def load_json(path: Path) -> dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path} must contain a JSON object.")
    return data


def issue(code: str, message: str, expected: Any = None, actual: Any = None) -> dict[str, Any]:
    item: dict[str, Any] = {"severity": "error", "code": code, "message": message}
    if expected is not None:
        item["expected"] = expected
    if actual is not None:
        item["actual"] = actual
    return item


def comparable_path(path: Path) -> Path:
    try:
        return path.resolve().relative_to(Path.cwd().resolve())
    except ValueError:
        return path


def validate_live_readiness_status(
    *,
    status_path: Path = Path("live_readiness_status.json"),
    readiness_path: Path = Path("recording_readiness.json"),
    auto_configure_path: Path = Path("readiness_auto_configure.json"),
    history_path: Path = Path("recording_readiness_history.jsonl"),
    screen_phase_path: Path = Path("dota_screen_phase.json"),
    window_diagnostics_path: Path = Path("live_window_diagnostics.json"),
    project_input_plan_path: Path = Path("docs/project_input_plan.json"),
    execution_queue_path: Path = Path("docs/agent_execution_queue.json"),
) -> dict[str, Any]:
    issues: list[dict[str, Any]] = []
    if not status_path.exists():
        issues.append(issue("missing_live_readiness_status", f"{status_path} does not exist."))
        actual: dict[str, Any] = {}
    else:
        actual = load_json(status_path)

    expected = export_live_readiness_status(
        readiness_path=comparable_path(readiness_path),
        auto_configure_path=comparable_path(auto_configure_path),
        history_path=comparable_path(history_path),
        screen_phase_path=comparable_path(screen_phase_path),
        window_diagnostics_path=comparable_path(window_diagnostics_path),
        project_input_plan_path=comparable_path(project_input_plan_path),
        execution_queue_path=comparable_path(execution_queue_path),
    )
    if actual.get("format") != STATUS_FORMAT:
        issues.append(issue("invalid_format", f"live readiness status format must be {STATUS_FORMAT}."))
    for field in (
        "ready",
        "status",
        "phase",
        "screen_phase",
        "reason",
        "operator_next_action",
        "wait_summary",
        "recommended_command",
        "recommended_command_waits_forever",
        "live_queue_command",
        "project_input_command",
        "project_input_command_waits_forever",
        "next_input",
        "window_found",
        "display",
        "hud",
        "auto_configure",
        "history_tail_count",
        "history_tail",
        "sources",
    ):
        if actual.get(field) != expected.get(field):
            issues.append(
                issue(
                    f"live_readiness_status_{field}_mismatch",
                    f"live readiness status {field} does not match current generated status.",
                    expected.get(field),
                    actual.get(field),
                )
            )

    display = actual.get("display")
    if isinstance(display, dict):
        monitor_count = display.get("monitor_count")
        if not isinstance(monitor_count, int) or monitor_count < 0:
            issues.append(issue("live_readiness_invalid_monitor_count", "display.monitor_count must be a non-negative integer."))
        monitors = display.get("monitors")
        if isinstance(monitors, list) and isinstance(monitor_count, int) and len(monitors) != monitor_count:
            issues.append(
                issue(
                    "live_readiness_monitor_count_mismatch",
                    "display.monitor_count must match display.monitors length.",
                    len(monitors),
                    monitor_count,
                )
            )

    hud = actual.get("hud")
    if isinstance(hud, dict):
        if not isinstance(hud.get("detected"), bool):
            issues.append(issue("live_readiness_hud_detected_not_bool", "hud.detected must be a boolean."))
        if hud.get("detected") is False and actual.get("ready") is True:
            issues.append(issue("live_readiness_ready_without_hud", "ready status requires detected HUD."))

    if actual.get("ready") is not True and not isinstance(actual.get("operator_next_action"), str):
        issues.append(
            issue("live_readiness_missing_operator_next_action", "not-ready status must include operator_next_action.")
        )

    error_count = len(issues)
    return {
        "format": LIVE_READINESS_STATUS_VALIDATION_FORMAT,
        "valid": error_count == 0,
        "source_live_readiness_status": status_path.as_posix(),
        "error_count": error_count,
        "warning_count": 0,
        "issues": issues,
    }


def main() -> None:
    args = parse_args()
    summary = validate_live_readiness_status(
        status_path=args.status,
        readiness_path=args.readiness,
        auto_configure_path=args.auto_configure,
        history_path=args.history,
        screen_phase_path=args.screen_phase,
        window_diagnostics_path=args.window_diagnostics,
        project_input_plan_path=args.project_input_plan,
        execution_queue_path=args.execution_queue,
    )
    text = json.dumps(summary, ensure_ascii=False, indent=2)
    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text + "\n", encoding="utf-8")
        print(f"wrote {args.out}")
    else:
        print(text)
    raise SystemExit(0 if summary["valid"] else 1)


if __name__ == "__main__":
    main()
