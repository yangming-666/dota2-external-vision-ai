from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.plan_offline_pipeline import PipelinePaths, plan_offline_pipeline
from tools.run_pipeline_step import run_pipeline_steps

PREP_FORMAT = "detection_annotation_input_prep_v1"
ORDERED_STEPS = [
    "auto_configure_readiness",
    "record_observations",
    "export_cvat_frames",
    "build_detection_dataset",
    "summarize_detection_annotation_plan",
]
READINESS_WAIT_STEPS = {"auto_configure_readiness"}
LIVE_RECORDING_STEPS = {"record_observations"}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Prepare read-only detection annotation inputs through the next safe step."
    )
    parser.add_argument("--execute", action="store_true", help="Execute ready steps. Default only reports the plan.")
    parser.add_argument(
        "--all-ready", action="store_true", help="Execute all currently reachable ordered steps until blocked."
    )
    parser.add_argument(
        "--include-readiness-wait",
        action="store_true",
        help="Allow readiness auto-configuration steps that may wait for the Dota 2 window/HUD.",
    )
    parser.add_argument(
        "--include-live-recording",
        action="store_true",
        help="Allow execution of live Dota-window recording steps that may wait for the game/HUD.",
    )
    parser.add_argument("--config", type=Path, default=Path("config.local.json"))
    parser.add_argument("--recording-readiness", type=Path, default=Path("recording_readiness.json"))
    parser.add_argument("--suggested-config", type=Path, default=Path("config.suggested.json"))
    parser.add_argument("--config-suggestion", type=Path, default=Path("config_suggestion.json"))
    parser.add_argument("--config-backup", type=Path, default=Path("config.local.json.bak"))
    parser.add_argument("--config-apply-summary", type=Path, default=Path("config_apply_summary.json"))
    parser.add_argument("--readiness-auto-configure", type=Path, default=Path("readiness_auto_configure.json"))
    parser.add_argument("--observations", type=Path, default=Path("observations"))
    parser.add_argument("--dataset", type=Path, default=Path("dataset"))
    parser.add_argument("--cvat-xml", type=Path, default=Path("dataset/cvat_annotations.xml"))
    parser.add_argument("--out", type=Path, default=Path("detection_annotation_input_prep.json"))
    return parser.parse_args()


def paths_from_args(args: argparse.Namespace) -> PipelinePaths:
    return PipelinePaths(
        config=args.config,
        recording_readiness=args.recording_readiness,
        suggested_config=args.suggested_config,
        config_suggestion=args.config_suggestion,
        config_backup=args.config_backup,
        config_apply_summary=args.config_apply_summary,
        readiness_auto_configure=args.readiness_auto_configure,
        observations_dir=args.observations,
        dataset_dir=args.dataset,
        cvat_xml=args.cvat_xml,
    )


def ordered_step_view(plan: dict[str, Any]) -> list[dict[str, Any]]:
    by_id = {
        str(step.get("id")): step
        for step in plan.get("steps", [])
        if isinstance(step, dict) and isinstance(step.get("id"), str)
    }
    return [
        {
            "id": step_id,
            "status": by_id.get(step_id, {}).get("status", "missing"),
            "owner": by_id.get(step_id, {}).get("owner"),
            "missing_inputs": by_id.get(step_id, {}).get("missing_inputs", []),
            "command": by_id.get(step_id, {}).get("command"),
        }
        for step_id in ORDERED_STEPS
    ]


def step_wait_reason(step_id: str, *, include_readiness_wait: bool, include_live_recording: bool) -> str | None:
    if step_id in READINESS_WAIT_STEPS and not include_readiness_wait:
        return (
            "readiness auto-configuration may wait for Dota 2 window/HUD; pass --include-readiness-wait to execute it"
        )
    if step_id in LIVE_RECORDING_STEPS and not include_live_recording:
        return "live recording waits for Dota 2 window and in-game HUD; pass --include-live-recording to execute it"
    return None


def next_ordered_ready_step(
    plan: dict[str, Any],
    *,
    include_readiness_wait: bool = True,
    include_live_recording: bool = True,
) -> str | None:
    for step in ordered_step_view(plan):
        if step["status"] == "ready":
            if step_wait_reason(
                str(step["id"]),
                include_readiness_wait=include_readiness_wait,
                include_live_recording=include_live_recording,
            ):
                return None
            return str(step["id"])
        if step["status"] == "blocked":
            return None
    return None


def first_skipped_wait_step(
    plan: dict[str, Any],
    *,
    include_readiness_wait: bool = True,
    include_live_recording: bool = True,
) -> dict[str, Any] | None:
    for step in ordered_step_view(plan):
        reason = step_wait_reason(
            str(step["id"]),
            include_readiness_wait=include_readiness_wait,
            include_live_recording=include_live_recording,
        )
        if step["status"] == "ready" and reason is not None:
            return {
                "id": step["id"],
                "owner": step["owner"],
                "reason": reason,
                "command": step["command"],
            }
        if step["status"] == "blocked":
            return None
    return None


def first_blocker(plan: dict[str, Any]) -> dict[str, Any] | None:
    for step in ordered_step_view(plan):
        if step["status"] == "blocked":
            return {
                "id": step["id"],
                "owner": step["owner"],
                "missing_inputs": step["missing_inputs"],
            }
    return None


def is_complete(plan: dict[str, Any]) -> bool:
    statuses = {step["id"]: step["status"] for step in ordered_step_view(plan)}
    return all(statuses.get(step_id) == "done" for step_id in ORDERED_STEPS)


def prepare_detection_annotation_inputs(
    paths: PipelinePaths,
    *,
    execute: bool = False,
    all_ready: bool = False,
    include_readiness_wait: bool = False,
    include_live_recording: bool = False,
    planner: Callable[[PipelinePaths], dict[str, Any]] = plan_offline_pipeline,
    runner: Callable[..., dict[str, Any]] = run_pipeline_steps,
) -> dict[str, Any]:
    initial_plan = planner(paths)
    initial_steps = ordered_step_view(initial_plan)
    executions: list[dict[str, Any]] = []

    if execute:
        while True:
            current_plan = planner(paths)
            step_id = next_ordered_ready_step(
                current_plan,
                include_readiness_wait=include_readiness_wait,
                include_live_recording=include_live_recording,
            )
            if step_id is None:
                break
            run = runner(paths, step_ids=[step_id], execute=True)
            executions.append(run)
            statuses = [result.get("status") for result in run.get("results", []) if isinstance(result, dict)]
            if any(status in {"failed", "unsafe", "waiting"} for status in statuses) or run.get("valid") is not True:
                break
            if not all_ready:
                break

    final_plan = planner(paths)
    blocker = first_blocker(final_plan)
    complete = is_complete(final_plan)
    next_ready = next_ordered_ready_step(
        final_plan,
        include_readiness_wait=include_readiness_wait,
        include_live_recording=include_live_recording,
    )
    skipped_wait_step = first_skipped_wait_step(
        final_plan,
        include_readiness_wait=include_readiness_wait,
        include_live_recording=include_live_recording,
    )
    return {
        "format": PREP_FORMAT,
        "execute": execute,
        "all_ready": all_ready,
        "include_readiness_wait": include_readiness_wait,
        "include_live_recording": include_live_recording,
        "valid": all(item.get("valid") is True for item in executions),
        "complete": complete,
        "ordered_steps": ordered_step_view(final_plan),
        "initial_ordered_steps": initial_steps,
        "next_ready_step": next_ready,
        "next_blocker": blocker,
        "skipped_wait_step": skipped_wait_step,
        "skipped_live_step": skipped_wait_step,
        "executions": executions,
        "outputs": {
            "recording_readiness": paths.recording_readiness.as_posix(),
            "observations": paths.observations_dir.as_posix(),
            "cvat_manifest": paths.cvat_manifest.as_posix(),
            "detection_manifest": paths.detection_manifest.as_posix(),
            "detection_annotation_plan": paths.detection_annotation_plan.as_posix(),
        },
    }


def main() -> None:
    args = parse_args()
    summary = prepare_detection_annotation_inputs(
        paths_from_args(args),
        execute=args.execute,
        all_ready=args.all_ready,
        include_readiness_wait=args.include_readiness_wait,
        include_live_recording=args.include_live_recording,
    )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {args.out}")
    raise SystemExit(0 if summary["valid"] else 1)


if __name__ == "__main__":
    main()
