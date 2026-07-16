from __future__ import annotations

import argparse
import json
import math
import sys
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from vision_ai.config import load_config as load_typed_config
from vision_ai.events import to_jsonable
from vision_ai.strategy import Strategy
from vision_ai.types import FusionMetadata, GameState, HeroStatus, HudLayout, Rect, UnitCandidate

HIGH_RISK_ACTIONS = {"RETREAT", "ATTACK_MOVE"}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Replay current strategy against recorded observations.")
    parser.add_argument("--input", type=Path, required=True, help="Path to observations.jsonl.")
    parser.add_argument("--config", type=Path, required=True, help="Path to config JSON.")
    parser.add_argument("--out", type=Path, default=None, help="Optional JSON summary output path.")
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


def load_config(path: Path) -> dict[str, Any]:
    return load_typed_config(path).to_runtime_dict()


def as_float(value: Any) -> float | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)) and math.isfinite(float(value)):
        return float(value)
    return None


def as_int(value: Any) -> int | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, float) and math.isfinite(value):
        return int(value)
    return None


def as_bool(value: Any) -> bool | None:
    if isinstance(value, bool):
        return value
    return None


def as_str(value: Any, default: str = "") -> str:
    if isinstance(value, str):
        return value
    return default


def as_dict(value: Any) -> dict[str, Any]:
    if isinstance(value, dict):
        return value
    return {}


def as_list(value: Any) -> list[Any]:
    if isinstance(value, list):
        return value
    if isinstance(value, tuple):
        return list(value)
    return []


def restore_rect(value: Any) -> Rect | None:
    data = as_dict(value)
    x = as_int(data.get("x"))
    y = as_int(data.get("y"))
    width = as_int(data.get("width"))
    height = as_int(data.get("height"))
    if x is None or y is None or width is None or height is None:
        return None
    return Rect(x=x, y=y, width=width, height=height)


def restore_hud(value: Any) -> HudLayout | None:
    data = as_dict(value)
    health_bar = restore_rect(data.get("health_bar"))
    mana_bar = restore_rect(data.get("mana_bar"))
    center_play_area = restore_rect(data.get("center_play_area"))
    minimap = restore_rect(data.get("minimap"))
    if health_bar is None or mana_bar is None or center_play_area is None or minimap is None:
        return None
    return HudLayout(
        health_bar=health_bar,
        mana_bar=mana_bar,
        center_play_area=center_play_area,
        minimap=minimap,
        confidence=as_float(data.get("confidence")) or 0.0,
    )


def restore_hero(value: Any) -> HeroStatus | None:
    data = as_dict(value)
    if not data:
        return None
    return HeroStatus(
        health_ratio=as_float(data.get("health_ratio")),
        mana_ratio=as_float(data.get("mana_ratio")),
        level=as_int(data.get("level")),
        is_alive=as_bool(data.get("is_alive")),
        confidence=as_float(data.get("confidence")) or 0.0,
    )


def restore_unit_candidate(value: Any) -> UnitCandidate | None:
    data = as_dict(value)
    x = as_int(data.get("x"))
    y = as_int(data.get("y"))
    confidence = as_float(data.get("confidence"))
    if x is None or y is None or confidence is None:
        return None
    return UnitCandidate(x=x, y=y, confidence=confidence, kind=as_str(data.get("kind"), "unknown"))


def restore_candidates(value: Any) -> tuple[UnitCandidate, ...]:
    candidates: list[UnitCandidate] = []
    for item in as_list(value):
        candidate = restore_unit_candidate(item)
        if candidate is not None:
            candidates.append(candidate)
    return tuple(candidates)


def restore_notes(value: Any) -> tuple[str, ...]:
    return tuple(item for item in as_list(value) if isinstance(item, str))


def restore_fusion(value: Any) -> FusionMetadata | None:
    data = as_dict(value)
    if not data:
        return None
    schema_version = as_str(data.get("schema_version"))
    if not schema_version:
        return None
    return FusionMetadata(
        schema_version=schema_version,
        visible_enemies_source=as_str(data.get("visible_enemies_source"), "unknown"),
        detection_count=as_int(data.get("detection_count")) or 0,
        track_count=as_int(data.get("track_count")) or 0,
        min_detection_confidence=as_float(data.get("min_detection_confidence")) or 0.0,
        min_track_confidence=as_float(data.get("min_track_confidence")) or 0.0,
        enemy_labels=tuple(item for item in as_list(data.get("enemy_labels")) if isinstance(item, str)),
    )


def restore_state(record: dict[str, Any]) -> GameState:
    state = as_dict(record.get("state"))
    timestamp = as_float(state.get("timestamp"))
    if timestamp is None:
        timestamp = as_float(record.get("timestamp")) or 0.0
    return GameState(
        timestamp=timestamp,
        health_ratio=as_float(state.get("health_ratio")),
        mana_ratio=as_float(state.get("mana_ratio")),
        hero=restore_hero(state.get("hero")),
        hud=restore_hud(state.get("hud")),
        visible_enemies=restore_candidates(state.get("visible_enemies") or state.get("enemy_candidates")),
        fusion=restore_fusion(state.get("fusion")),
        notes=restore_notes(state.get("notes")),
    )


def normalize_action(value: Any) -> dict[str, Any]:
    data = to_jsonable(value)
    if not isinstance(data, dict):
        return {"kind": "UNKNOWN", "params": {}}
    kind = data.get("kind")
    params = data.get("params")
    return {
        "kind": kind if isinstance(kind, str) and kind else "UNKNOWN",
        "params": params if isinstance(params, dict) else {},
    }


def action_kind(value: Any) -> str:
    return normalize_action(value)["kind"]


def replay_records(records: list[dict[str, Any]], config: dict[str, Any]) -> dict[str, Any]:
    strategy = Strategy(config.get("strategy", config))
    replayed_action_counts: Counter[str] = Counter()
    original_action_counts: Counter[str] = Counter()
    changed_action_count = 0
    high_risk_action_count = 0

    for record in records:
        original_action = normalize_action(record.get("suggested_action") or record.get("action"))
        replayed_action = normalize_action(strategy.decide(restore_state(record)))

        original_action_counts[original_action["kind"]] += 1
        replayed_action_counts[replayed_action["kind"]] += 1
        if replayed_action["kind"] != original_action["kind"]:
            changed_action_count += 1
        if replayed_action["kind"] in HIGH_RISK_ACTIONS:
            high_risk_action_count += 1

    return {
        "frame_count": len(records),
        "replayed_action_counts": dict(sorted(replayed_action_counts.items())),
        "original_action_counts": dict(sorted(original_action_counts.items())),
        "changed_action_count": changed_action_count,
        "high_risk_action_count": high_risk_action_count,
    }


def replay_file(input_path: Path, config: dict[str, Any]) -> dict[str, Any]:
    return replay_records(read_jsonl(input_path), config)


def main() -> None:
    args = parse_args()
    summary = replay_file(args.input, load_config(args.config))
    text = json.dumps(summary, ensure_ascii=False, indent=2)
    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text + "\n", encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
