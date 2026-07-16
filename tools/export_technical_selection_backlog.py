from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

TECHNICAL_SELECTION_FORMAT = "technical_selection_backlog_v1"

TECHNICAL_PROFILES: dict[str, dict[str, Any]] = {
    "mss": {
        "priority": 78,
        "role": "primary_window_capture_backend",
        "why": "Best first capture backend because it is lightweight, already available, and keeps multi-monitor screenshots behind the ScreenCapture adapter.",
        "verification": ["Dota window crop correctness", "multi-monitor selection", "missing-window fallback"],
    },
    "Pillow ImageGrab": {
        "priority": 66,
        "role": "capture_fallback_backend",
        "why": "Useful fallback capture path through Pillow, but mss remains the preferred backend for local screen capture throughput.",
        "verification": ["capture parity with mss", "Windows availability", "ROI crop compatibility"],
    },
    "CVAT": {
        "priority": 88,
        "role": "primary_annotation_platform",
        "why": "Best first annotation tool because it is a mature open-source platform and avoids building a custom labeling UI.",
        "verification": ["frame export compatibility", "box label workflow", "COCO/detection manifest round trip"],
    },
    "COCO": {
        "priority": 82,
        "role": "primary_detection_dataset_format",
        "why": "Best interchange format for detection labels because it is widely supported by detector frameworks and dataset tools.",
        "verification": ["COCO export validation", "class mapping stability", "bbox coordinate round trip"],
    },
    "RapidOCR": {
        "priority": 95,
        "role": "primary_ocr_engine",
        "why": "Best first OCR candidate for HUD numerals because the adapter is already lazy-loaded and the dependency footprint is lighter than full training-oriented OCR stacks.",
        "verification": [
            "OCR sample exact-match rate",
            "per-frame latency on cropped HUD ROIs",
            "confidence calibration on health/mana digits",
        ],
    },
    "PaddleOCR": {
        "priority": 70,
        "role": "ocr_fallback_or_comparison",
        "why": "Strong OCR baseline, but heavier to install and less attractive as the first local technical-validation dependency.",
        "verification": [
            "same OCR sample sheet as RapidOCR",
            "install/runtime footprint",
            "numeric ROI false positives",
        ],
    },
    "Tesseract for fixed high-contrast numeric ROIs": {
        "priority": 55,
        "role": "simple_fixed_roi_fallback",
        "why": "Useful for fixed high-contrast digits, but less flexible for Dota HUD variance and should remain a fallback benchmark.",
        "verification": [
            "fixed ROI digit accuracy",
            "preprocessing sensitivity",
            "failure cases on glow/combat overlays",
        ],
    },
    "RF-DETR": {
        "priority": 92,
        "role": "modern_detector_candidate",
        "why": "Best first detector experiment when dataset samples exist because it represents a modern detector family without tying the main loop to one framework.",
        "verification": [
            "offline mAP on Dota labels",
            "small-sample fine-tuning path",
            "adapter-only inference export",
        ],
    },
    "YOLOX": {
        "priority": 82,
        "role": "fast_realtime_detector_candidate",
        "why": "Good realtime detector candidate for screen observations and a useful speed baseline for local hardware tests.",
        "verification": ["offline mAP/latency tradeoff", "Windows setup complexity", "prediction export compatibility"],
    },
    "MMDetection": {
        "priority": 78,
        "role": "broad_detector_framework",
        "why": "Mature detector framework with many models, but heavier than a focused adapter experiment and better as the comparison framework.",
        "verification": [
            "training config reproducibility",
            "model zoo fit for Dota classes",
            "adapter isolation from main loop",
        ],
    },
    "Norfair": {
        "priority": 88,
        "role": "first_tracking_library",
        "why": "Best first tracking dependency because it is lightweight and easy to put behind the existing track protocol.",
        "verification": [
            "track ID stability on recorded clips",
            "simple detector-output adapter",
            "CPU latency per frame",
        ],
    },
    "ByteTrack": {
        "priority": 80,
        "role": "mot_algorithm_reference",
        "why": "Strong MOT algorithm reference, but current project should adopt it after detector prediction streams are stable.",
        "verification": ["ID switch rate", "adapter complexity", "confidence threshold behavior"],
    },
    "Roboflow supervision trackers": {
        "priority": 68,
        "role": "tracking_utility_fallback",
        "why": "Convenient utilities for datasets and tracking experiments, but not the first core tracking dependency.",
        "verification": ["tracker API fit", "overlay/debug utility value", "extra dependency footprint"],
    },
    "py_trees": {
        "priority": 72,
        "role": "policy_tree_orchestration",
        "why": "Useful as a thin selector around the current visible-state rules without rewriting policy logic.",
        "verification": [
            "rule parity with current strategy tests",
            "debug trace readability",
            "no hidden game-state assumptions",
        ],
    },
    "future py_trees": {
        "priority": 72,
        "role": "future_policy_orchestration",
        "why": "Useful once pure visible-state rules are stable; do not add before the confidence fields stop changing.",
        "verification": [
            "rule parity with current strategy tests",
            "debug trace readability",
            "no hidden game-state assumptions",
        ],
    },
    "rule-engine for configurable predicates": {
        "priority": 58,
        "role": "configurable_policy_fallback",
        "why": "Only useful if designers need editable predicates; pure Python rules are simpler for the current technical validation.",
        "verification": ["predicate expressiveness", "error messages", "testability of rule configs"],
    },
    "dry-run backend": {
        "priority": 96,
        "role": "default_input_safety_backend",
        "why": "Best default input backend because it exercises the action queue and safety gates without sending native input.",
        "verification": ["dry-run remains default", "rate limit behavior", "high-risk action rejection"],
    },
    "Windows SendInput": {
        "priority": 78,
        "role": "gated_local_input_api",
        "why": "Native Windows input API for isolated local hardware tests only after offline quality gates and explicit local-practice approval.",
        "verification": ["dry-run fallback", "manual approval gate", "rate-limited action execution"],
    },
    "pyserial HID bridge only for isolated hardware tests": {
        "priority": 45,
        "role": "isolated_hid_fallback",
        "why": "Keep as a fallback for separate hardware-loop experiments; it should not be part of the default software path.",
        "verification": ["separate hardware test profile", "manual approval gate", "no network match automation"],
    },
    "future Polars": {
        "priority": 84,
        "role": "first_large_eval_dataframe",
        "why": "Best first analytics upgrade after JSON summaries because it gives fast local dataframe processing without requiring a service.",
        "verification": ["observation corpus scan speed", "metric aggregation ergonomics", "CSV/Parquet export path"],
    },
    "Polars": {
        "priority": 84,
        "role": "first_large_eval_dataframe",
        "why": "Best first analytics upgrade after JSON summaries because it gives fast local dataframe processing without requiring a service.",
        "verification": ["observation corpus scan speed", "metric aggregation ergonomics", "CSV/Parquet export path"],
    },
    "future DuckDB": {
        "priority": 78,
        "role": "queryable_eval_store",
        "why": "Good local SQL engine for larger observation corpora, best paired after Polars or when ad-hoc queries dominate.",
        "verification": ["SQL metric queries", "joining observations/predictions", "portable local files"],
    },
    "DuckDB": {
        "priority": 78,
        "role": "queryable_eval_store",
        "why": "Good local SQL engine for larger observation corpora, best paired after Polars or when ad-hoc queries dominate.",
        "verification": ["SQL metric queries", "joining observations/predictions", "portable local files"],
    },
    "future Rerun": {
        "priority": 66,
        "role": "visual_debug_timeline",
        "why": "Useful for visual debugging after predictions and OCR samples exist; not required for the first metrics loop.",
        "verification": ["timeline debugging value", "image/box overlay workflow", "storage footprint"],
    },
    "future MLflow": {
        "priority": 52,
        "role": "experiment_tracking_later",
        "why": "Useful after repeated model experiments exist, but too heavy before the dataset/evaluation loop has volume.",
        "verification": ["run metadata schema", "artifact storage path", "model comparison reports"],
    },
    "ruff": {
        "priority": 90,
        "role": "dev_quality_gate",
        "why": "Best immediate infrastructure dependency because it is fast, local, and improves multi-agent code quality without runtime coupling.",
        "verification": ["repo lint command", "format/check speed", "CI or acceptance integration"],
    },
    "Hydra later for experiment matrices": {
        "priority": 48,
        "role": "experiment_config_later",
        "why": "Defer until experiment matrices are real; current typed config is simpler and already works.",
        "verification": ["config sweep need", "interaction with AppConfig", "CLI complexity"],
    },
    "structlog later for richer logging": {
        "priority": 54,
        "role": "structured_logging_later",
        "why": "Useful if JSONL events outgrow the current event helper, but not needed for the immediate pipeline.",
        "verification": ["event schema compatibility", "log volume", "debug readability"],
    },
    "DXcam": {
        "priority": 64,
        "role": "capture_performance_candidate",
        "why": "Good follow-up capture backend if mss/Pillow latency becomes the bottleneck on Windows multi-monitor capture.",
        "verification": [
            "Dota window crop latency",
            "multi-monitor correctness",
            "fallback behavior when the game window is missing",
        ],
    },
    "windows-capture": {
        "priority": 60,
        "role": "capture_backend_later",
        "why": "Windows-native capture candidate, best evaluated only after the existing mss baseline has measured latency limits.",
        "verification": ["window selection API fit", "frame latency", "adapter complexity"],
    },
    "Roboflow supervision": {
        "priority": 62,
        "role": "dataset_utility_candidate",
        "why": "Useful for dataset and overlay utilities, but not needed while CVAT/COCO export remains enough.",
        "verification": ["COCO utility value", "overlay/debug helpers", "dependency footprint"],
    },
    "Label Studio": {
        "priority": 60,
        "role": "annotation_platform_fallback",
        "why": "Mature open-source annotation fallback, but CVAT remains a better first fit for detection boxes and COCO-oriented workflows.",
        "verification": ["bbox labeling workflow", "COCO export parity", "local setup overhead"],
    },
    "Ultralytics YOLO": {
        "priority": 74,
        "role": "detector_speed_baseline",
        "why": "Strong practical detector baseline for latency comparisons, but keep it as a comparison path behind the detector adapter.",
        "verification": ["offline mAP/latency baseline", "adapter output parity", "Windows install path"],
    },
    "pure Python rule functions": {
        "priority": 64,
        "role": "policy_rule_baseline",
        "why": "Best transparent fallback for Dota-visible-state decisions; py_trees can orchestrate these rules without hiding assumptions.",
        "verification": ["rule trace readability", "unit-test coverage", "no hidden game-state inputs"],
    },
    "pytest": {
        "priority": 70,
        "role": "test_quality_gate",
        "why": "Established local quality gate for agent acceptance and regression checks; not a runtime AI component.",
        "verification": ["acceptance command coverage", "fast local failure signal", "fixture clarity"],
    },
    "plain JSON summaries for early prototype": {
        "priority": 56,
        "role": "early_metrics_artifact_format",
        "why": "Good first artifact format for small local evaluation outputs before Polars/DuckDB volume justifies richer querying.",
        "verification": ["schema version fields", "human-readable summaries", "conversion path to tabular reports"],
    },
    "Pydantic": {
        "priority": 68,
        "role": "config_validation_candidate",
        "why": "Useful validation option if config and artifact schemas outgrow dataclasses, but not needed as the first infrastructure choice.",
        "verification": ["schema error clarity", "serialization compatibility", "runtime dependency footprint"],
    },
    "Pydantic models if schema enforcement grows": {
        "priority": 45,
        "role": "schema_validation_later",
        "why": "Only adopt in state fusion if dataclasses and typed JSON schemas stop being enough.",
        "verification": ["schema drift frequency", "runtime validation need", "serialization compatibility"],
    },
    "NATS JetStream": {
        "priority": 50,
        "role": "event_bus_later",
        "why": "Service bus candidate for later decoupling; keep the current prototype single-process until measured pressure appears.",
        "verification": ["topic schema fit", "replay semantics", "operational overhead"],
    },
    "Redis Streams": {
        "priority": 46,
        "role": "event_bus_later",
        "why": "Useful if Redis is already operationally acceptable, but not the first choice for a local single-process prototype.",
        "verification": ["stream replay fit", "local setup overhead", "message schema ergonomics"],
    },
    "Prefect": {
        "priority": 42,
        "role": "workflow_orchestration_later",
        "why": "Workflow orchestration is premature until offline datasets and recurring experiment jobs are established.",
        "verification": ["scheduled evaluation need", "artifact tracking fit", "CLI complexity"],
    },
    "asyncio": {
        "priority": 68,
        "role": "stdlib_event_loop_baseline",
        "why": "Best default orchestration baseline because it is stdlib, local, and does not force a service split before measured need.",
        "verification": ["single-process fit", "message boundary clarity", "no external broker dependency"],
    },
    "official documentation": {
        "priority": 86,
        "role": "primary_research_evidence_source",
        "why": "Best first research source because dependency claims should be anchored to upstream documentation before secondary commentary.",
        "verification": ["source URL traceability", "decision rationale coverage", "version or release context"],
    },
    "official repositories": {
        "priority": 84,
        "role": "primary_source_code_evidence",
        "why": "Best code-level evidence source for dependency capability, activity, and integration boundaries.",
        "verification": ["repository link present", "adapter/API fit evidence", "maintenance signal"],
    },
    "ADR": {
        "priority": 76,
        "role": "architecture_decision_record",
        "why": "Best local record format for preserving why a tool was selected, deferred, or rejected.",
        "verification": ["decision context", "consequence section", "linked implementation boundary"],
    },
    "release notes": {
        "priority": 58,
        "role": "release_context_fallback",
        "why": "Useful follow-up source for recent changes, but not the primary evidence base for adoption decisions.",
        "verification": ["change relevance", "version impact", "migration risk"],
    },
    "license files": {
        "priority": 55,
        "role": "license_evidence_fallback",
        "why": "Useful for license review context, while technical adoption should remain driven by fit and boundary evidence.",
        "verification": ["license file link", "package metadata consistency", "review note"],
    },
    "Python dataclasses": {
        "priority": 82,
        "role": "state_schema_baseline",
        "why": "Best first state-fusion schema because it is stdlib, typed enough for the current GameState, and avoids premature runtime model complexity.",
        "verification": ["GameState serialization", "confidence field preservation", "policy replay compatibility"],
    },
    "typed JSON schemas": {
        "priority": 74,
        "role": "state_contract_format",
        "why": "Good contract layer for persisted observations and evaluation artifacts without forcing runtime model dependencies.",
        "verification": ["artifact version fields", "schema drift detection", "round-trip compatibility"],
    },
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Export a technical selection backlog from dependency matrix entries.")
    parser.add_argument("--matrix", type=Path, default=Path("dependency_matrix.json"))
    parser.add_argument("--out", type=Path, default=Path("docs/technical_selection_backlog.json"))
    parser.add_argument("--markdown", type=Path, default=Path("docs/technical_selection_backlog.md"))
    return parser.parse_args()


def load_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict):
        raise ValueError(f"{path} must contain a JSON object.")
    return data


def profile_for(tool: str) -> dict[str, Any]:
    return TECHNICAL_PROFILES.get(
        tool,
        {
            "priority": 50,
            "role": "unprofiled_candidate",
            "why": "Needs a focused technical-fit review before adoption.",
            "verification": ["adapter fit", "Windows install path", "offline evaluation signal"],
        },
    )


def candidate_entry(tool_info: dict[str, Any], source: str) -> dict[str, Any]:
    tool = str(tool_info.get("tool"))
    profile = profile_for(tool)
    return {
        "tool": tool,
        "source": source,
        "kind": tool_info.get("kind"),
        "module": tool_info.get("module"),
        "available": tool_info.get("available"),
        "priority": profile["priority"],
        "role": profile["role"],
        "why": profile["why"],
        "verification": profile["verification"],
    }


def is_later_candidate(candidate: dict[str, Any]) -> bool:
    role = str(candidate.get("role") or "")
    return role.endswith("_later") or "_later_" in role or role == "event_bus_later"


def entry_priority(candidates: list[dict[str, Any]], state: str) -> int:
    if not candidates:
        return 0
    base = max(int(candidate.get("priority", 0)) for candidate in candidates)
    if state == "blocked_by_missing_python_modules":
        return base + 10
    if state == "blocked_by_project_inputs":
        return base - 10
    if state == "deferred":
        return base - 30
    return base


def selection_entry(matrix_entry: dict[str, Any]) -> dict[str, Any] | None:
    state = str(matrix_entry.get("state"))
    candidates: list[dict[str, Any]] = []
    for source in ("recommended", "fallback"):
        values = matrix_entry.get(source, [])
        if not isinstance(values, list):
            continue
        for value in values:
            if not isinstance(value, dict):
                continue
            selectable_kind = value.get("kind") in {"python_module", "unmapped", "internal_or_stdlib"}
            unresolved_candidate = value.get("available") is not True
            if selectable_kind and (state != "ready" or unresolved_candidate):
                candidate = candidate_entry(value, source)
                if state == "ready" and is_later_candidate(candidate):
                    continue
                candidates.append(candidate)
    if not candidates and state == "ready":
        return None
    candidates.sort(key=lambda item: (-int(item["priority"]), str(item["tool"])))
    recommended = candidates[0] if candidates else None
    return {
        "subsystem_id": matrix_entry.get("subsystem_id"),
        "owner": matrix_entry.get("owner"),
        "name": matrix_entry.get("name"),
        "state": state,
        "phase": matrix_entry.get("phase"),
        "blocked_until": matrix_entry.get("blocked_until", []),
        "missing_python_modules": matrix_entry.get("missing_python_modules", []),
        "unmapped_tools": matrix_entry.get("unmapped_tools", []),
        "priority": entry_priority(candidates, state),
        "recommended_first_tool": recommended["tool"] if recommended else None,
        "recommended_first_role": recommended["role"] if recommended else None,
        "selection_reason": recommended["why"] if recommended else "No external candidate is required yet.",
        "verification": recommended["verification"] if recommended else [],
        "candidates": candidates,
    }


def export_technical_selection_backlog_from_matrix(matrix: dict[str, Any], source: str) -> dict[str, Any]:
    if matrix.get("format") != "dependency_capability_matrix_v1":
        raise ValueError(f"{source} must be a dependency_capability_matrix_v1 manifest.")
    entries = [
        entry
        for raw in matrix.get("entries", [])
        if isinstance(raw, dict)
        for entry in [selection_entry(raw)]
        if entry is not None
    ]
    entries.sort(key=lambda item: (-int(item["priority"]), str(item.get("owner")), str(item.get("subsystem_id"))))
    owners = sorted({str(item.get("owner")) for item in entries})
    states = sorted({str(item.get("state")) for item in entries})
    return {
        "format": TECHNICAL_SELECTION_FORMAT,
        "source_dependency_matrix": source,
        "valid": True,
        "entry_count": len(entries),
        "owner_counts": {owner: sum(1 for item in entries if item.get("owner") == owner) for owner in owners},
        "state_counts": {state: sum(1 for item in entries if item.get("state") == state) for state in states},
        "entries": entries,
    }


def export_technical_selection_backlog(matrix_path: Path) -> dict[str, Any]:
    return export_technical_selection_backlog_from_matrix(load_json(matrix_path), matrix_path.as_posix())


def render_markdown(backlog: dict[str, Any]) -> str:
    lines = [
        "# Technical Selection Backlog",
        "",
        f"- Format: `{backlog['format']}`",
        f"- Valid: `{str(backlog.get('valid')).lower()}`",
        f"- Entries: {backlog.get('entry_count')}",
        "",
        "| Priority | Owner | Subsystem | First Tool | State | Verification |",
        "| ---: | --- | --- | --- | --- | --- |",
    ]
    for item in backlog.get("entries", []):
        if not isinstance(item, dict):
            continue
        verification = item.get("verification", [])
        verification_text = (
            ", ".join(str(value) for value in verification[:3]) if isinstance(verification, list) else ""
        )
        lines.append(
            f"| {item.get('priority')} | {item.get('owner')} | {item.get('subsystem_id')} | "
            f"{item.get('recommended_first_tool') or ''} | {item.get('state')} | {verification_text} |"
        )
    lines.append("")
    return "\n".join(lines)


def main() -> None:
    args = parse_args()
    backlog = export_technical_selection_backlog(args.matrix)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(backlog, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    args.markdown.parent.mkdir(parents=True, exist_ok=True)
    args.markdown.write_text(render_markdown(backlog), encoding="utf-8")
    print(f"wrote {args.out}")
    print(f"wrote {args.markdown}")


if __name__ == "__main__":
    main()
