from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

STATUS_FORMAT = "live_readiness_status_v1"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Export a non-blocking status report for live Dota 2 readiness.")
    parser.add_argument("--readiness", type=Path, default=Path("recording_readiness.json"))
    parser.add_argument("--auto-configure", type=Path, default=Path("readiness_auto_configure.json"))
    parser.add_argument("--history", type=Path, default=Path("recording_readiness_history.jsonl"))
    parser.add_argument("--screen-phase", type=Path, default=Path("dota_screen_phase.json"))
    parser.add_argument("--window-diagnostics", type=Path, default=Path("live_window_diagnostics.json"))
    parser.add_argument("--project-input-plan", type=Path, default=Path("docs/project_input_plan.json"))
    parser.add_argument("--execution-queue", type=Path, default=Path("docs/agent_execution_queue.json"))
    parser.add_argument("--out", type=Path, default=Path("live_readiness_status.json"))
    return parser.parse_args()


def load_optional_json(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path} must contain a JSON object.")
    return data


def read_history_tail(path: Path, limit: int = 5) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    records: list[dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8").splitlines()[-limit:]:
        if not line.strip():
            continue
        value = json.loads(line)
        if isinstance(value, dict):
            records.append(value)
    return records


def command_waits_forever(command: str | None) -> bool:
    return isinstance(command, str) and "--timeout 0" in command


def first_command(entry: dict[str, Any] | None) -> str | None:
    if not isinstance(entry, dict):
        return None
    commands = entry.get("commands")
    if not isinstance(commands, list):
        return None
    for command in commands:
        if isinstance(command, dict) and isinstance(command.get("command"), str):
            return str(command["command"])
    return None


def live_queue_command(queue: dict[str, Any] | None) -> str | None:
    if not isinstance(queue, dict):
        return None
    command = queue.get("recommended_default_command")
    return str(command) if isinstance(command, str) else None


def phase_next_action(phase: str | None) -> str:
    if phase == "window_missing":
        return "open_dota2_window_and_enter_local_or_bot_game"
    if phase in {"hud_not_detected", "non_game_hud_screen", "hud_color_threshold_mismatch"}:
        return "wait_until_in_game_hud_is_visible"
    if phase == "roi_mismatch_recalibration_available":
        return "allow_auto_configure_or_review_config_suggestion"
    if phase == "ready":
        return "record_observations"
    return "run_live_readiness_queue"


def screen_phase_summary(screen_phase: dict[str, Any] | None, source_path: Path) -> dict[str, Any] | None:
    if not isinstance(screen_phase, dict) or screen_phase.get("valid") is not True:
        return None
    classification = screen_phase.get("classification")
    if not isinstance(classification, dict):
        return None
    phase = classification.get("phase")
    if not isinstance(phase, str):
        return None
    reasons = classification.get("reasons")
    return {
        "phase": phase,
        "confidence": classification.get("confidence"),
        "operator_next_action": classification.get("operator_next_action"),
        "reasons": reasons if isinstance(reasons, list) else [],
        "source": source_path.as_posix(),
    }


def window_diagnostics_summary(diagnostics: dict[str, Any] | None, source_path: Path) -> dict[str, Any] | None:
    if not isinstance(diagnostics, dict) or diagnostics.get("valid") is not True:
        return None
    if diagnostics.get("format") != "live_window_diagnostics_v1":
        return None
    processes = diagnostics.get("processes")
    found_window = diagnostics.get("found_window")
    return {
        "source": source_path.as_posix(),
        "target_title": diagnostics.get("target_title"),
        "window_found": diagnostics.get("window_found") is True,
        "monitor_count": diagnostics.get("monitor_count"),
        "operator_next_action": diagnostics.get("operator_next_action"),
        "dota_process_running": processes.get("dota_process_running") if isinstance(processes, dict) else None,
        "steam_process_running": processes.get("steam_process_running") if isinstance(processes, dict) else None,
        "process_window_candidate_count": diagnostics.get("process_window_candidate_count"),
        "matching_window_count": diagnostics.get("matching_window_count"),
        "found_window_title": found_window.get("title") if isinstance(found_window, dict) else None,
    }


def wait_stage(ready: bool, window_found: bool, phase: str | None, hud: dict[str, Any] | None) -> str:
    if ready:
        return "ready"
    if not window_found:
        return "waiting_for_dota_window"
    if phase in {"roi_out_of_frame", "roi_mismatch_recalibration_available", "hud_color_threshold_mismatch"}:
        return "waiting_for_hud_configuration"
    if isinstance(hud, dict) and hud.get("detected") is not True:
        return "waiting_for_in_game_hud"
    return "waiting_for_stability"


def wait_summary(
    *,
    ready: bool,
    phase: str | None,
    window_found: bool,
    hud: dict[str, Any] | None,
    operator_next_action: str,
) -> dict[str, Any]:
    hud_data = hud if isinstance(hud, dict) else {}
    stable_frames = hud_data.get("stable_frames")
    required_frames = hud_data.get("stable_frames_required")
    return {
        "stage": wait_stage(ready, window_found, phase, hud),
        "phase": phase,
        "window_found": window_found,
        "hud_detected": hud_data.get("detected"),
        "stable_frames": stable_frames,
        "stable_frames_required": required_frames,
        "stability_progress": f"{stable_frames}/{required_frames}"
        if stable_frames is not None and required_frames is not None
        else None,
        "operator_next_action": operator_next_action,
    }


def export_live_readiness_status(
    *,
    readiness_path: Path,
    auto_configure_path: Path,
    history_path: Path,
    screen_phase_path: Path = Path("dota_screen_phase.json"),
    window_diagnostics_path: Path = Path("live_window_diagnostics.json"),
    project_input_plan_path: Path = Path("docs/project_input_plan.json"),
    execution_queue_path: Path = Path("docs/agent_execution_queue.json"),
) -> dict[str, Any]:
    readiness = load_optional_json(readiness_path)
    auto_configure = load_optional_json(auto_configure_path)
    screen_phase = load_optional_json(screen_phase_path)
    screen_phase_status = screen_phase_summary(screen_phase, screen_phase_path)
    window_diagnostics = window_diagnostics_summary(load_optional_json(window_diagnostics_path), window_diagnostics_path)
    project_input_plan = load_optional_json(project_input_plan_path)
    execution_queue = load_optional_json(execution_queue_path)
    history_tail = read_history_tail(history_path)

    phase = None
    if isinstance(readiness, dict) and isinstance(readiness.get("phase_hint"), dict):
        phase = readiness["phase_hint"].get("phase")
    if phase is None and isinstance(auto_configure, dict):
        phase = auto_configure.get("final_phase")

    next_input = project_input_plan.get("next_action") if isinstance(project_input_plan, dict) else None
    input_command = first_command(next_input if isinstance(next_input, dict) else None)
    queue_command = live_queue_command(execution_queue)
    recommended_command = queue_command or input_command
    ready = bool(readiness and readiness.get("ready") is True)
    window = readiness.get("window") if isinstance(readiness, dict) else None
    window_found = isinstance(window, dict)
    display = readiness.get("display") if isinstance(readiness, dict) else None
    hud = readiness.get("hud") if isinstance(readiness, dict) else None
    operator_next_action = "record_observations" if ready else phase_next_action(str(phase) if phase else None)
    if (
        not ready
        and not window_found
        and isinstance(window_diagnostics, dict)
        and isinstance(window_diagnostics.get("operator_next_action"), str)
    ):
        operator_next_action = str(window_diagnostics["operator_next_action"])
    if (
        window_found
        and not ready
        and screen_phase_status
        and isinstance(screen_phase_status.get("operator_next_action"), str)
    ):
        operator_next_action = str(screen_phase_status["operator_next_action"])

    return {
        "format": STATUS_FORMAT,
        "valid": True,
        "ready": ready,
        "status": readiness.get("status") if isinstance(readiness, dict) else "missing_readiness_report",
        "phase": phase,
        "screen_phase": screen_phase_status if window_found else None,
        "reason": readiness.get("reason") if isinstance(readiness, dict) else None,
        "operator_next_action": operator_next_action,
        "wait_summary": wait_summary(
            ready=ready,
            phase=str(phase) if phase else None,
            window_found=window_found,
            hud=hud if isinstance(hud, dict) else None,
            operator_next_action=operator_next_action,
        ),
        "window_diagnostics": window_diagnostics,
        "recommended_command": recommended_command,
        "recommended_command_waits_forever": command_waits_forever(recommended_command),
        "live_queue_command": queue_command,
        "project_input_command": input_command,
        "project_input_command_waits_forever": command_waits_forever(input_command),
        "next_input": {
            "id": next_input.get("id"),
            "owner": next_input.get("owner"),
            "live_required": next_input.get("live_required"),
            "manual_required": next_input.get("manual_required"),
        }
        if isinstance(next_input, dict)
        else None,
        "window_found": window_found,
        "display": display,
        "hud": hud,
        "auto_configure": {
            "status": auto_configure.get("status"),
            "ready": auto_configure.get("ready"),
            "attempt_count": auto_configure.get("attempt_count"),
            "reconfiguration_count": auto_configure.get("reconfiguration_count"),
            "final_phase": auto_configure.get("final_phase"),
        }
        if isinstance(auto_configure, dict)
        else None,
        "history_tail_count": len(history_tail),
        "history_tail": history_tail,
        "sources": {
            "readiness": readiness_path.as_posix(),
            "auto_configure": auto_configure_path.as_posix(),
            "history": history_path.as_posix(),
            "screen_phase": screen_phase_path.as_posix(),
            "window_diagnostics": window_diagnostics_path.as_posix(),
            "project_input_plan": project_input_plan_path.as_posix(),
            "execution_queue": execution_queue_path.as_posix(),
        },
    }


def main() -> None:
    args = parse_args()
    summary = export_live_readiness_status(
        readiness_path=args.readiness,
        auto_configure_path=args.auto_configure,
        history_path=args.history,
        screen_phase_path=args.screen_phase,
        window_diagnostics_path=args.window_diagnostics,
        project_input_plan_path=args.project_input_plan,
        execution_queue_path=args.execution_queue,
    )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {args.out}")


if __name__ == "__main__":
    main()
