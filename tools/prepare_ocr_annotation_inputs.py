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

PREP_FORMAT = "ocr_annotation_input_prep_v1"
ORDERED_STEPS = [
    "seed_ocr_annotations",
    "export_ocr_label_sheet",
    "apply_ocr_labels",
    "build_ocr_samples",
    "export_ocr_predictions",
    "evaluate_ocr_samples",
    "summarize_ocr_technical_eval",
]
MANUAL_LABEL_STEPS = {"apply_ocr_labels"}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Prepare read-only OCR annotation inputs through the next safe step.")
    parser.add_argument("--execute", action="store_true", help="Execute ready steps. Default only reports the plan.")
    parser.add_argument(
        "--all-ready", action="store_true", help="Execute all currently reachable ordered steps until blocked."
    )
    parser.add_argument(
        "--include-manual-labels",
        action="store_true",
        help="Allow applying a local OCR labels CSV/TSV into annotations.",
    )
    parser.add_argument("--config", type=Path, default=Path("config.local.json"))
    parser.add_argument("--dataset", type=Path, default=Path("dataset"))
    parser.add_argument("--ocr-annotations", type=Path, default=Path("ocr_annotations.json"))
    parser.add_argument("--ocr-labels", type=Path, default=Path("ocr_labels.csv"))
    parser.add_argument("--ocr-image", type=Path, default=Path("calibration_screenshot.png"))
    parser.add_argument("--out", type=Path, default=Path("ocr_annotation_input_prep.json"))
    return parser.parse_args()


def paths_from_args(args: argparse.Namespace) -> PipelinePaths:
    return PipelinePaths(
        config=args.config,
        dataset_dir=args.dataset,
        ocr_annotations=args.ocr_annotations,
        ocr_labels=args.ocr_labels,
        ocr_image=args.ocr_image,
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


def step_wait_reason(step_id: str, *, include_manual_labels: bool) -> str | None:
    if step_id in MANUAL_LABEL_STEPS and not include_manual_labels:
        return "applying OCR labels mutates the annotation file; pass --include-manual-labels to execute it"
    return None


def next_ordered_ready_step(plan: dict[str, Any], *, include_manual_labels: bool = True) -> str | None:
    for step in ordered_step_view(plan):
        if step["status"] == "ready":
            if step_wait_reason(str(step["id"]), include_manual_labels=include_manual_labels):
                return None
            return str(step["id"])
        if step["status"] == "blocked":
            return None
    return None


def first_skipped_step(plan: dict[str, Any], *, include_manual_labels: bool = True) -> dict[str, Any] | None:
    for step in ordered_step_view(plan):
        reason = step_wait_reason(str(step["id"]), include_manual_labels=include_manual_labels)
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


def prepare_ocr_annotation_inputs(
    paths: PipelinePaths,
    *,
    execute: bool = False,
    all_ready: bool = False,
    include_manual_labels: bool = False,
    planner: Callable[[PipelinePaths], dict[str, Any]] = plan_offline_pipeline,
    runner: Callable[..., dict[str, Any]] = run_pipeline_steps,
) -> dict[str, Any]:
    initial_plan = planner(paths)
    initial_steps = ordered_step_view(initial_plan)
    executions: list[dict[str, Any]] = []

    if execute:
        while True:
            current_plan = planner(paths)
            step_id = next_ordered_ready_step(current_plan, include_manual_labels=include_manual_labels)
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
    return {
        "format": PREP_FORMAT,
        "execute": execute,
        "all_ready": all_ready,
        "include_manual_labels": include_manual_labels,
        "valid": all(item.get("valid") is True for item in executions),
        "complete": is_complete(final_plan),
        "ordered_steps": ordered_step_view(final_plan),
        "initial_ordered_steps": initial_steps,
        "next_ready_step": next_ordered_ready_step(final_plan, include_manual_labels=include_manual_labels),
        "next_blocker": first_blocker(final_plan),
        "skipped_manual_step": first_skipped_step(final_plan, include_manual_labels=include_manual_labels),
        "executions": executions,
        "outputs": {
            "ocr_annotations": paths.ocr_annotations.as_posix(),
            "ocr_label_sheet": paths.ocr_label_sheet.as_posix(),
            "ocr_labels": paths.ocr_labels.as_posix(),
            "ocr_samples": paths.ocr_samples.as_posix(),
            "ocr_predictions": paths.ocr_predictions.as_posix(),
            "ocr_eval": paths.ocr_eval.as_posix(),
            "ocr_technical_eval": paths.ocr_technical_eval.as_posix(),
        },
    }


def main() -> None:
    args = parse_args()
    summary = prepare_ocr_annotation_inputs(
        paths_from_args(args),
        execute=args.execute,
        all_ready=args.all_ready,
        include_manual_labels=args.include_manual_labels,
    )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {args.out}")
    raise SystemExit(0 if summary["valid"] else 1)


if __name__ == "__main__":
    main()
