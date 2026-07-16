from __future__ import annotations

import argparse
import json
import sys
from copy import deepcopy
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from vision_ai.config import AppConfig

SUGGESTION_FORMAT = "config_suggestion_from_readiness_v1"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Suggest a calibrated config from readiness auto-detected HUD bars.")
    parser.add_argument("--config", type=Path, default=Path("config.local.json"))
    parser.add_argument("--readiness", type=Path, default=Path("recording_readiness.json"))
    parser.add_argument("--out", type=Path, default=Path("config.suggested.json"))
    parser.add_argument("--summary", type=Path, default=Path("config_suggestion.json"))
    return parser.parse_args()


def load_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict):
        raise ValueError(f"{path} must contain a JSON object.")
    return data


def valid_rect(value: Any) -> list[int] | None:
    if not isinstance(value, list) or len(value) != 4:
        return None
    try:
        rect = [int(item) for item in value]
    except (TypeError, ValueError):
        return None
    if rect[2] <= 0 or rect[3] <= 0:
        return None
    return rect


def suggested_bar_rois(readiness: dict[str, Any]) -> dict[str, list[int]]:
    debug = readiness.get("debug")
    auto = debug.get("auto_detected_bars") if isinstance(debug, dict) else None
    if not isinstance(auto, dict):
        return {}
    suggestions: dict[str, list[int]] = {}
    for name in ("health_bar", "mana_bar"):
        rect = valid_rect(auto.get(name))
        if rect is not None:
            suggestions[name] = rect
    return suggestions


def make_config_suggestion(config: dict[str, Any], readiness: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    if readiness.get("format") != "recording_readiness_v1":
        raise ValueError("readiness report must use recording_readiness_v1 format.")

    rois = suggested_bar_rois(readiness)
    suggested = deepcopy(config)
    perception = suggested.setdefault("perception", {})
    configured_rois = perception.setdefault("rois", {})

    changes: list[dict[str, Any]] = []
    for name, rect in rois.items():
        old = configured_rois.get(name)
        if old != rect:
            configured_rois[name] = rect
            changes.append({"path": f"perception.rois.{name}", "old": old, "new": rect})

    AppConfig.model_validate(suggested)
    summary = {
        "format": SUGGESTION_FORMAT,
        "source_readiness": readiness.get("source_config"),
        "readiness_phase": readiness.get("phase_hint", {}).get("phase")
        if isinstance(readiness.get("phase_hint"), dict)
        else None,
        "change_count": len(changes),
        "changes": changes,
        "safe_to_apply_manually": len(changes) > 0,
        "note": "This tool writes a suggested config only; it does not overwrite config.local.json.",
    }
    return suggested, summary


def suggest_config(config_path: Path, readiness_path: Path, out_path: Path, summary_path: Path) -> dict[str, Any]:
    config = load_json(config_path)
    readiness = load_json(readiness_path)
    suggested, summary = make_config_suggestion(config, readiness)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(suggested, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    summary = dict(summary)
    summary["source_config"] = config_path.as_posix()
    summary["suggested_config"] = out_path.as_posix()
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return summary


def main() -> None:
    args = parse_args()
    summary = suggest_config(args.config, args.readiness, args.out, args.summary)
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    raise SystemExit(0 if summary["change_count"] > 0 else 2)


if __name__ == "__main__":
    main()
