from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.plan_offline_pipeline import PipelinePaths, plan_offline_pipeline
from tools.run_agent_acceptance import is_safe_acceptance_command, run_command


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Plan or run ready offline pipeline steps.")
    parser.add_argument("--step", action="append", default=None, help="Step id to include. Can be repeated.")
    parser.add_argument("--agent", action="append", default=None, help="Agent id to include, e.g. A2. Can be repeated.")
    parser.add_argument("--all-ready", action="store_true", help="Include every ready step after filters.")
    parser.add_argument(
        "--execute", action="store_true", help="Actually run selected steps. Default only prints the plan."
    )
    parser.add_argument("--config", type=Path, default=Path("config.local.json"))
    parser.add_argument("--environment-check", type=Path, default=Path("environment_check.json"))
    parser.add_argument("--code-quality", type=Path, default=Path("code_quality.json"))
    parser.add_argument("--recording-readiness", type=Path, default=Path("recording_readiness.json"))
    parser.add_argument("--suggested-config", type=Path, default=Path("config.suggested.json"))
    parser.add_argument("--config-suggestion", type=Path, default=Path("config_suggestion.json"))
    parser.add_argument("--config-backup", type=Path, default=Path("config.local.json.bak"))
    parser.add_argument("--config-apply-summary", type=Path, default=Path("config_apply_summary.json"))
    parser.add_argument("--readiness-auto-configure", type=Path, default=Path("readiness_auto_configure.json"))
    parser.add_argument("--observations", type=Path, default=Path("observations"))
    parser.add_argument("--dataset", type=Path, default=Path("dataset"))
    parser.add_argument("--cvat-xml", type=Path, default=Path("dataset/cvat_annotations.xml"))
    parser.add_argument("--detector-config", type=Path, default=Path("detector_config.json"))
    parser.add_argument("--ocr-annotations", type=Path, default=Path("ocr_annotations.json"))
    parser.add_argument("--ocr-labels", type=Path, default=Path("ocr_labels.csv"))
    parser.add_argument("--ocr-image", type=Path, default=Path("calibration_screenshot.png"))
    parser.add_argument("--out", type=Path, default=None)
    return parser.parse_args()


def paths_from_args(args: argparse.Namespace) -> PipelinePaths:
    return PipelinePaths(
        config=args.config,
        environment_check=args.environment_check,
        code_quality=args.code_quality,
        recording_readiness=args.recording_readiness,
        suggested_config=args.suggested_config,
        config_suggestion=args.config_suggestion,
        config_backup=args.config_backup,
        config_apply_summary=args.config_apply_summary,
        readiness_auto_configure=args.readiness_auto_configure,
        observations_dir=args.observations,
        dataset_dir=args.dataset,
        cvat_xml=args.cvat_xml,
        detector_config=args.detector_config,
        ocr_annotations=args.ocr_annotations,
        ocr_labels=args.ocr_labels,
        ocr_image=args.ocr_image,
    )


def classify_executed_step(step: dict[str, Any], run: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    exit_code = run.get("exit_code")
    if exit_code == 0:
        return "passed", {}

    if step.get("id") == "check_recording_readiness" and exit_code == 2:
        details: dict[str, Any] = {}
        outputs = step.get("outputs")
        if isinstance(outputs, list) and outputs:
            readiness_path = Path(str(outputs[0]))
            try:
                with readiness_path.open("r", encoding="utf-8") as f:
                    report = json.load(f)
                if isinstance(report, dict):
                    details = {
                        "readiness_status": report.get("status"),
                        "readiness_reason": report.get("reason"),
                        "readiness_ready": report.get("ready"),
                        "readiness_phase": report.get("phase_hint", {}).get("phase")
                        if isinstance(report.get("phase_hint"), dict)
                        else None,
                    }
            except (OSError, json.JSONDecodeError):
                details = {"readiness_status": "unknown", "readiness_reason": "readiness report could not be read"}
        return "waiting", details

    if step.get("id") == "auto_configure_readiness" and exit_code in {2, 3}:
        details = {}
        outputs = step.get("outputs")
        if isinstance(outputs, list) and outputs:
            summary_path = Path(str(outputs[0]))
            try:
                with summary_path.open("r", encoding="utf-8") as f:
                    summary = json.load(f)
                if isinstance(summary, dict):
                    details = {
                        "readiness_status": summary.get("final_readiness_status"),
                        "readiness_reason": summary.get("final_reason"),
                        "readiness_ready": summary.get("ready"),
                        "readiness_phase": summary.get("final_phase"),
                        "auto_configure_status": summary.get("status"),
                        "reconfiguration_count": summary.get("reconfiguration_count"),
                    }
            except (OSError, json.JSONDecodeError):
                details = {
                    "auto_configure_status": "unknown",
                    "readiness_reason": "auto configure summary could not be read",
                }
        return "waiting", details

    return "failed", {}


def select_ready_steps(
    plan: dict[str, Any],
    step_ids: list[str] | None = None,
    agent_ids: list[str] | None = None,
    all_ready: bool = False,
) -> list[dict[str, Any]]:
    steps = [step for step in plan.get("steps", []) if isinstance(step, dict)]
    known_steps = {str(step.get("id")) for step in steps}
    known_agents = {str(step.get("owner")) for step in steps if isinstance(step.get("owner"), str)}
    requested_steps = set(step_ids or [])
    requested_agents = set(agent_ids or [])
    missing_steps = sorted(requested_steps - known_steps)
    missing_agents = sorted(requested_agents - known_agents)
    if missing_steps:
        raise ValueError(f"unknown step id(s): {', '.join(missing_steps)}")
    if missing_agents:
        raise ValueError(f"unknown agent id(s): {', '.join(missing_agents)}")

    ready = [step for step in steps if step.get("status") == "ready"]
    if requested_steps:
        ready = [step for step in ready if step.get("id") in requested_steps]
    if requested_agents:
        ready = [step for step in ready if step.get("owner") in requested_agents]
    if not all_ready and not requested_steps and not requested_agents:
        ready = ready[:1]
    return ready


def run_pipeline_steps(
    paths: PipelinePaths,
    step_ids: list[str] | None = None,
    agent_ids: list[str] | None = None,
    all_ready: bool = False,
    execute: bool = False,
) -> dict[str, Any]:
    plan = plan_offline_pipeline(paths)
    selected = select_ready_steps(plan, step_ids, agent_ids, all_ready)
    results: list[dict[str, Any]] = []
    root = ROOT

    for step in selected:
        command = str(step.get("command", ""))
        safe = is_safe_acceptance_command(command)
        result: dict[str, Any] = {
            "id": step.get("id"),
            "owner": step.get("owner"),
            "command": command,
            "safe_to_execute": safe,
            "status": "planned",
        }
        if execute:
            if safe:
                run = run_command(command, root)
                result.update(run)
                status, details = classify_executed_step(step, run)
                result["status"] = status
                result.update(details)
            else:
                result["status"] = "unsafe"
                result["exit_code"] = None
        results.append(result)

    failed = [item for item in results if item["status"] in {"failed", "unsafe"}]
    return {
        "format": "pipeline_step_run_v1",
        "execute": execute,
        "source_pipeline_plan": "offline_pipeline_plan_v1",
        "ready_step_count": len(plan.get("next_ready", [])),
        "selected_step_count": len(selected),
        "valid": not failed,
        "results": results,
    }


def main() -> None:
    args = parse_args()
    summary = run_pipeline_steps(
        paths_from_args(args),
        step_ids=args.step,
        agent_ids=args.agent,
        all_ready=args.all_ready,
        execute=args.execute,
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
