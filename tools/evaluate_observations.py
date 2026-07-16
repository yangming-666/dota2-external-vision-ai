from __future__ import annotations

import argparse
import json
import math
from collections import Counter
from pathlib import Path
from statistics import mean, pstdev
from typing import Any

HIGH_RISK_ACTIONS = {"RETREAT", "ATTACK_MOVE"}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Evaluate recorded visual observations.")
    parser.add_argument("--input", type=Path, required=True, help="Path to observations.jsonl.")
    parser.add_argument("--out", type=Path, default=None, help="Optional JSON summary output path.")
    parser.add_argument("--hud-confidence-threshold", type=float, default=0.8)
    parser.add_argument("--game-started-min-bar-ratio", type=float, default=0.05)
    return parser.parse_args()


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as f:
        for line_number, line in enumerate(f, start=1):
            stripped = line.strip()
            if not stripped:
                continue
            try:
                record = json.loads(stripped)
            except json.JSONDecodeError as exc:
                raise ValueError(f"Invalid JSON at {path}:{line_number}: {exc}") from exc
            if not isinstance(record, dict):
                raise ValueError(f"Record at {path}:{line_number} must be a JSON object.")
            records.append(record)
    return records


def nested_get(value: dict[str, Any], path: tuple[str, ...]) -> Any:
    current: Any = value
    for key in path:
        if not isinstance(current, dict) or key not in current:
            return None
        current = current[key]
    return current


def as_float(value: Any) -> float | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)) and math.isfinite(float(value)):
        return float(value)
    return None


def action_kind(record: dict[str, Any]) -> str:
    action = record.get("suggested_action") or record.get("action") or {}
    if not isinstance(action, dict):
        return "UNKNOWN"
    kind = action.get("kind")
    if isinstance(kind, str) and kind:
        return kind
    return "UNKNOWN"


def health_ratio(record: dict[str, Any]) -> float | None:
    return as_float(nested_get(record, ("state", "hero", "health_ratio"))) or as_float(
        nested_get(record, ("state", "health_ratio"))
    )


def mana_ratio(record: dict[str, Any]) -> float | None:
    return as_float(nested_get(record, ("state", "hero", "mana_ratio"))) or as_float(
        nested_get(record, ("state", "mana_ratio"))
    )


def hero_confidence(record: dict[str, Any]) -> float:
    return as_float(nested_get(record, ("state", "hero", "confidence"))) or 0.0


def visible_enemy_count(record: dict[str, Any]) -> int:
    candidates = nested_get(record, ("state", "visible_enemies"))
    if isinstance(candidates, list):
        return len(candidates)
    candidates = nested_get(record, ("state", "enemy_candidates"))
    if isinstance(candidates, list):
        return len(candidates)
    return 0


def is_hud_detected(record: dict[str, Any], confidence_threshold: float, min_bar_ratio: float) -> bool:
    health = health_ratio(record)
    mana = mana_ratio(record)
    if health is None or mana is None:
        return False
    return hero_confidence(record) >= confidence_threshold and health >= min_bar_ratio and mana >= min_bar_ratio


def ratio_stats(values: list[float]) -> dict[str, float | None]:
    if not values:
        return {"mean": None, "pstdev": None, "min": None, "max": None}
    return {
        "mean": mean(values),
        "pstdev": pstdev(values) if len(values) > 1 else 0.0,
        "min": min(values),
        "max": max(values),
    }


def evaluate_records(
    records: list[dict[str, Any]],
    hud_confidence_threshold: float = 0.8,
    game_started_min_bar_ratio: float = 0.05,
) -> dict[str, Any]:
    action_counts = Counter(action_kind(record) for record in records)
    hud_detected = [is_hud_detected(record, hud_confidence_threshold, game_started_min_bar_ratio) for record in records]
    high_risk_when_hud_uncertain = [
        record
        for record, detected in zip(records, hud_detected, strict=True)
        if not detected and action_kind(record) in HIGH_RISK_ACTIONS
    ]

    health_values = [value for record in records if (value := health_ratio(record)) is not None]
    mana_values = [value for record in records if (value := mana_ratio(record)) is not None]
    enemy_counts = [visible_enemy_count(record) for record in records]

    frame_count = len(records)
    hud_detected_count = sum(1 for detected in hud_detected if detected)
    summary = {
        "frame_count": frame_count,
        "hud": {
            "confidence_threshold": hud_confidence_threshold,
            "game_started_min_bar_ratio": game_started_min_bar_ratio,
            "detected_count": hud_detected_count,
            "detected_rate": hud_detected_count / frame_count if frame_count else 0.0,
            "health_ratio": ratio_stats(health_values),
            "mana_ratio": ratio_stats(mana_values),
        },
        "actions": {
            "counts": dict(sorted(action_counts.items())),
            "high_risk_actions": sorted(HIGH_RISK_ACTIONS),
            "high_risk_when_hud_uncertain_count": len(high_risk_when_hud_uncertain),
            "high_risk_when_hud_uncertain_indices": [record.get("index") for record in high_risk_when_hud_uncertain],
        },
        "vision": {
            "visible_enemy_count": ratio_stats([float(value) for value in enemy_counts]),
            "frames_with_visible_enemies": sum(1 for value in enemy_counts if value > 0),
        },
    }
    try:
        from tools.evaluation_tables import duckdb_action_counts, observations_to_polars
    except ImportError:
        return summary
    try:
        frame = observations_to_polars(records, hud_confidence_threshold, game_started_min_bar_ratio)
        summary["evaluation_backend"] = {
            "table_engine": "polars",
            "query_engine": "duckdb",
            "row_count": int(frame.height),
            "action_counts": duckdb_action_counts(frame),
        }
    except RuntimeError:
        summary["evaluation_backend"] = {"table_engine": "json", "query_engine": "python", "row_count": frame_count}
    return summary


def evaluate_file(
    input_path: Path,
    hud_confidence_threshold: float = 0.8,
    game_started_min_bar_ratio: float = 0.05,
) -> dict[str, Any]:
    return evaluate_records(read_jsonl(input_path), hud_confidence_threshold, game_started_min_bar_ratio)


def main() -> None:
    args = parse_args()
    summary = evaluate_file(args.input, args.hud_confidence_threshold, args.game_started_min_bar_ratio)
    text = json.dumps(summary, ensure_ascii=False, indent=2)
    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text + "\n", encoding="utf-8")
        print(f"wrote {args.out}")
    else:
        print(text)


if __name__ == "__main__":
    main()
