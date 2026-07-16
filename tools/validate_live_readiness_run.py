from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.run_live_readiness import RUN_LIVE_READINESS_FORMAT

VALIDATION_FORMAT = "live_readiness_run_validation_v1"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Validate live_readiness_run_v1 summary semantics.")
    parser.add_argument("--run", type=Path, default=Path("live_readiness_run.json"))
    parser.add_argument("--window-diagnostics", type=Path, default=Path("live_window_diagnostics.json"))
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


def validate_live_readiness_run(
    run_path: Path = Path("live_readiness_run.json"),
    window_diagnostics_path: Path = Path("live_window_diagnostics.json"),
) -> dict[str, Any]:
    issues: list[dict[str, Any]] = []
    if not run_path.exists():
        issues.append(issue("missing_live_readiness_run", f"{run_path} does not exist."))
        run: dict[str, Any] = {}
    else:
        run = load_json(run_path)

    if run.get("format") != RUN_LIVE_READINESS_FORMAT:
        issues.append(
            issue("invalid_live_readiness_run_format", "run format must be live_readiness_run_v1.")
        )
    status = run.get("status")
    if status not in {"ready", "waiting", "window_not_ready"}:
        issues.append(
            issue("invalid_live_readiness_run_status", "status must describe readiness state.", None, status)
        )
    expected_valid = status == "ready"
    if run.get("valid") is not expected_valid:
        issues.append(
            issue("live_readiness_run_valid_mismatch", "valid must be true only when status is ready.", expected_valid, run.get("valid"))
        )

    window = run.get("window")
    if not isinstance(window, dict):
        issues.append(issue("missing_window_summary", "run must include window ensure summary."))
        window = {}
    if window.get("format") != "dota2_window_ensure_v1":
        issues.append(issue("invalid_window_summary_format", "window summary must be dota2_window_ensure_v1."))
    if status == "window_not_ready":
        if window.get("final_window_found") is True:
            issues.append(
                issue(
                    "window_not_ready_requires_missing_window",
                    "window_not_ready requires final_window_found=false or absent.",
                )
            )
        if run.get("auto_configure") is not None:
            issues.append(issue("window_not_ready_must_not_auto_configure", "auto_configure must stay null until a Dota 2 window is ready."))
    elif status in {"ready", "waiting"}:
        if window.get("valid") is not True or window.get("final_window_found") is not True:
            issues.append(
                issue("hud_wait_requires_valid_window", "ready/waiting runs require a found Dota 2 window first.")
            )
        auto = run.get("auto_configure")
        if not isinstance(auto, dict):
            issues.append(issue("missing_auto_configure_summary", "ready/waiting runs must include auto_configure summary."))
            auto = {}
        if auto.get("format") != "recording_readiness_auto_configure_v1":
            issues.append(issue("invalid_auto_configure_format", "auto_configure must be recording_readiness_auto_configure_v1."))
        if status == "ready" and auto.get("status") != "ready":
            issues.append(issue("ready_status_requires_auto_ready", "ready run requires auto_configure.status=ready."))
        if status == "waiting" and auto.get("status") == "ready":
            issues.append(issue("waiting_status_contradicts_auto_ready", "waiting run cannot contain auto_configure.status=ready."))

    if window_diagnostics_path.exists():
        diagnostics = load_json(window_diagnostics_path)
        if diagnostics.get("format") != "live_window_diagnostics_v1":
            issues.append(issue("invalid_window_diagnostics_format", "window diagnostics must be live_window_diagnostics_v1."))
        if status == "window_not_ready" and diagnostics.get("window_found") is True:
            issues.append(issue("window_not_ready_diagnostics_contradiction", "window diagnostics report a found window."))

    return {
        "format": VALIDATION_FORMAT,
        "valid": not issues,
        "source_live_readiness_run": run_path.as_posix(),
        "source_window_diagnostics": window_diagnostics_path.as_posix(),
        "status": status,
        "error_count": len(issues),
        "warning_count": 0,
        "issues": issues,
    }


def main() -> None:
    args = parse_args()
    summary = validate_live_readiness_run(args.run, args.window_diagnostics)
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
