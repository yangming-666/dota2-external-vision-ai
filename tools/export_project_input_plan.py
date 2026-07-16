from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.plan_offline_pipeline import PipelinePaths, plan_offline_pipeline

INPUT_PLAN_FORMAT = "project_input_plan_v1"

INPUT_PROFILES: dict[str, dict[str, Any]] = {
    "recording_readiness": {
        "owner": "A8",
        "title": "Dota 2 window and HUD readiness",
        "live_required": True,
        "manual_required": False,
        "description": "Confirm Dota 2 is visible and the in-game HUD is stable enough for read-only capture.",
        "commands": ["check_recording_readiness", "auto_configure_readiness"],
    },
    "observations": {
        "owner": "A2",
        "title": "Read-only observation corpus",
        "live_required": True,
        "manual_required": False,
        "description": "Record screenshots and visible-state observations after readiness is true.",
        "commands": ["record_observations"],
        "depends_on": ["recording_readiness"],
    },
    "cvat_frames": {
        "owner": "A2",
        "title": "CVAT frame export",
        "live_required": False,
        "manual_required": False,
        "description": "Export sampled observation screenshots for external CVAT labeling.",
        "commands": ["export_cvat_frames"],
        "depends_on": ["observations"],
    },
    "detection_manifest": {
        "owner": "A2",
        "title": "Detection manifest",
        "live_required": False,
        "manual_required": True,
        "description": "Build detection_manifest_v1 from exported frames and optional CVAT annotations.",
        "commands": ["build_detection_dataset", "summarize_detection_annotation_plan"],
        "depends_on": ["cvat_frames"],
    },
    "detection_predictions": {
        "owner": "A3",
        "title": "Detection prediction stream",
        "live_required": False,
        "manual_required": False,
        "description": "Run detector adapter predictions after a detection manifest exists.",
        "commands": ["export_detection_predictions"],
        "depends_on": ["detection_manifest"],
    },
    "ocr_annotations": {
        "owner": "A10",
        "title": "OCR annotation draft",
        "live_required": False,
        "manual_required": False,
        "description": "Seed HUD OCR annotation ROIs from config and a calibration screenshot.",
        "commands": ["seed_ocr_annotations", "export_ocr_label_sheet"],
    },
    "ocr_labels": {
        "owner": "A10",
        "title": "Manual OCR text labels",
        "live_required": False,
        "manual_required": True,
        "description": "Transcribe visible HUD OCR crops into ocr_labels.csv and apply them to ocr_annotations.json.",
        "commands": ["export_ocr_label_sheet", "apply_ocr_labels"],
        "depends_on": ["ocr_annotations"],
    },
    "ocr_samples": {
        "owner": "A10",
        "title": "OCR regression samples",
        "live_required": False,
        "manual_required": False,
        "description": "Build OCR sample manifest from manually labeled OCR annotations.",
        "commands": ["build_ocr_samples"],
        "depends_on": ["ocr_labels"],
    },
    "quality_gates": {
        "owner": "A6",
        "title": "Offline quality gate inputs",
        "live_required": False,
        "manual_required": False,
        "description": "Aggregate observation, detection, OCR, and policy replay reports.",
        "commands": ["summarize_quality_gates"],
        "depends_on": ["observations", "detection_manifest", "detection_predictions", "ocr_samples"],
    },
}

MISSING_PATTERNS: list[tuple[str, str]] = [
    ("recording_readiness.json", "recording_readiness"),
    ("observations/observations.jsonl", "observations"),
    ("dataset/cvat_frames/manifest.json", "cvat_frames"),
    ("dataset/detection_manifest.json", "detection_manifest"),
    ("dataset/detection_predictions.json", "detection_predictions"),
    ("ocr_annotations.json:manual_labels", "ocr_labels"),
    ("ocr_annotations.json", "ocr_annotations"),
    ("ocr_labels.csv", "ocr_labels"),
    ("dataset/ocr_samples.json", "ocr_samples"),
    ("dataset/validation_summary.json", "quality_gates"),
    ("observations/summary.json", "quality_gates"),
    ("observations/policy_replay.json", "quality_gates"),
    ("dataset/detection_eval.json", "quality_gates"),
    ("dataset/ocr_eval.json", "quality_gates"),
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Export concrete project input acquisition plan from blocked pipeline steps."
    )
    parser.add_argument("--config", type=Path, default=Path("config.local.json"))
    parser.add_argument("--recording-readiness", type=Path, default=Path("recording_readiness.json"))
    parser.add_argument("--observations", type=Path, default=Path("observations"))
    parser.add_argument("--dataset", type=Path, default=Path("dataset"))
    parser.add_argument("--ocr-annotations", type=Path, default=Path("ocr_annotations.json"))
    parser.add_argument("--ocr-labels", type=Path, default=Path("ocr_labels.csv"))
    parser.add_argument("--ocr-image", type=Path, default=Path("calibration_screenshot.png"))
    parser.add_argument("--out", type=Path, default=Path("docs/project_input_plan.json"))
    parser.add_argument("--markdown", type=Path, default=Path("docs/project_input_plan.md"))
    return parser.parse_args()


def command_by_step(plan: dict[str, Any]) -> dict[str, str]:
    commands: dict[str, str] = {}
    for step in plan.get("steps", []):
        if isinstance(step, dict) and isinstance(step.get("id"), str) and isinstance(step.get("command"), str):
            commands[step["id"]] = step["command"]
    return commands


def wait_for_recording_readiness_command() -> str:
    return (
        "python tools/run_live_readiness.py --config config.local.json "
        "--window-out dota2_window_ensure.json --window-diagnostics live_window_diagnostics.json "
        "--window-timeout 120 --window-poll-interval 2 --stable-window-checks 2 --launch-window "
        "--readiness recording_readiness.json --history recording_readiness_history.jsonl "
        "--debug-dir readiness_debug --suggested config.suggested.json "
        "--suggestion-summary config_suggestion.json --backup config.local.json.bak "
        "--apply-summary config_apply_summary.json --auto-configure-out readiness_auto_configure.json "
        "--timeout 0 --poll-interval 2 --record-seconds 300 --record-fps 1 "
        "--max-reconfigurations 1 --execute-recording --out live_readiness_run.json"
    )


def live_window_diagnostics_command() -> str:
    return "python tools/export_live_window_diagnostics.py --config config.local.json --out live_window_diagnostics.json"


def refresh_live_status_command() -> str:
    return "python tools/refresh_live_status.py --config config.local.json --out live_status_refresh.json"


def ensure_dota2_window_command() -> str:
    return (
        "python tools/ensure_dota2_window.py --config config.local.json "
        "--out dota2_window_ensure.json --diagnostics-out live_window_diagnostics.json "
        "--timeout 120 --poll-interval 2 --stable-window-checks 2 --execute"
    )


def bounded_live_probe_command() -> str:
    return "python tools/run_agent_execution_queue.py --group live_readiness --execute --refresh --live-timeout 30 --live-probe"


def input_commands(input_id: str, profile: dict[str, Any], commands: dict[str, str]) -> list[dict[str, str | None]]:
    result = [
        {"step_id": command_id, "command": commands.get(command_id)}
        for command_id in profile.get("commands", [])
        if commands.get(command_id)
    ]
    if input_id == "recording_readiness":
        result.insert(0, {"step_id": "refresh_live_status", "command": refresh_live_status_command()})
        result.insert(1, {"step_id": "ensure_dota2_window", "command": ensure_dota2_window_command()})
        result.insert(2, {"step_id": "wait_for_recording_readiness", "command": wait_for_recording_readiness_command()})
        result.insert(3, {"step_id": "live_window_diagnostics", "command": live_window_diagnostics_command()})
        result.insert(4, {"step_id": "bounded_live_readiness_probe", "command": bounded_live_probe_command()})
    return result


def input_id_for_missing(value: str) -> str | None:
    normalized = value.replace("\\", "/")
    if ":phase=roi_mismatch_recalibration_available" in normalized:
        return None
    for pattern, input_id in MISSING_PATTERNS:
        if pattern in normalized:
            return input_id
    return None


def collect_needed_inputs(plan: dict[str, Any]) -> dict[str, dict[str, Any]]:
    commands = command_by_step(plan)
    needed: dict[str, dict[str, Any]] = {}
    for step in plan.get("steps", []):
        if not isinstance(step, dict) or step.get("status") != "blocked":
            continue
        missing_values = [value for value in step.get("missing_inputs", []) if isinstance(value, str)]
        for missing in missing_values:
            input_id = input_id_for_missing(missing)
            if input_id is None:
                continue
            profile = INPUT_PROFILES[input_id]
            entry = needed.setdefault(
                input_id,
                {
                    "id": input_id,
                    "owner": profile["owner"],
                    "title": profile["title"],
                    "description": profile["description"],
                    "live_required": profile["live_required"],
                    "manual_required": profile["manual_required"],
                    "depends_on": profile.get("depends_on", []),
                    "commands": input_commands(input_id, profile, commands),
                    "needed_by": [],
                    "missing_inputs": [],
                },
            )
            needed_by = {"step_id": step.get("id"), "owner": step.get("owner")}
            if needed_by not in entry["needed_by"]:
                entry["needed_by"].append(needed_by)
            if missing not in entry["missing_inputs"]:
                entry["missing_inputs"].append(missing)
    return needed


def input_priority(entry: dict[str, Any]) -> tuple[int, str]:
    if entry.get("live_required") is True:
        base = 100
    elif entry.get("manual_required") is True:
        base = 80
    else:
        base = 60
    if entry.get("id") == "recording_readiness":
        base += 20
    return (-base, str(entry.get("id")))


def export_project_input_plan(paths: PipelinePaths) -> dict[str, Any]:
    plan = plan_offline_pipeline(paths)
    needed = collect_needed_inputs(plan)
    inputs = sorted(needed.values(), key=input_priority)
    live_count = sum(1 for item in inputs if item.get("live_required") is True)
    manual_count = sum(1 for item in inputs if item.get("manual_required") is True)
    return {
        "format": INPUT_PLAN_FORMAT,
        "valid": True,
        "source_pipeline_plan": plan.get("format"),
        "blocked_step_count": sum(
            1 for step in plan.get("steps", []) if isinstance(step, dict) and step.get("status") == "blocked"
        ),
        "input_count": len(inputs),
        "live_required_count": live_count,
        "manual_required_count": manual_count,
        "inputs": inputs,
        "next_action": inputs[0] if inputs else {"kind": "none", "reason": "No missing project inputs detected."},
    }


def render_markdown(summary: dict[str, Any]) -> str:
    lines = [
        "# Project Input Plan",
        "",
        f"- Format: `{summary['format']}`",
        f"- Inputs: {summary.get('input_count')}",
        f"- Live-required: {summary.get('live_required_count')}",
        f"- Manual-required: {summary.get('manual_required_count')}",
        "",
        "| Priority | Owner | Input | Live | Manual | Depends On | First Command |",
        "| ---: | --- | --- | --- | --- | --- | --- |",
    ]
    for index, item in enumerate(summary.get("inputs", []), start=1):
        if not isinstance(item, dict):
            continue
        commands = item.get("commands", [])
        first_command = ""
        if isinstance(commands, list) and commands and isinstance(commands[0], dict):
            first_command = str(commands[0].get("command") or "")
        depends_on = ", ".join(str(value) for value in item.get("depends_on", []) if isinstance(value, str))
        lines.append(
            f"| {index} | {item.get('owner')} | {item.get('id')} | {str(item.get('live_required')).lower()} | "
            f"{str(item.get('manual_required')).lower()} | {depends_on} | {first_command} |"
        )
    lines.append("")
    return "\n".join(lines)


def main() -> None:
    args = parse_args()
    summary = export_project_input_plan(
        PipelinePaths(
            config=args.config,
            recording_readiness=args.recording_readiness,
            observations_dir=args.observations,
            dataset_dir=args.dataset,
            ocr_annotations=args.ocr_annotations,
            ocr_labels=args.ocr_labels,
            ocr_image=args.ocr_image,
        )
    )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    args.markdown.parent.mkdir(parents=True, exist_ok=True)
    args.markdown.write_text(render_markdown(summary), encoding="utf-8")
    print(f"wrote {args.out}")
    print(f"wrote {args.markdown}")


if __name__ == "__main__":
    main()
