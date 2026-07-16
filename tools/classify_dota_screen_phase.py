from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from PIL import Image

SCREEN_PHASE_FORMAT = "dota_screen_phase_v1"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Classify the current Dota 2 screen phase from readiness artifacts.")
    parser.add_argument("--readiness", type=Path, default=Path("recording_readiness.json"))
    parser.add_argument("--frame", type=Path, default=Path("readiness_debug/latest_frame.png"))
    parser.add_argument("--out", type=Path, default=Path("dota_screen_phase.json"))
    return parser.parse_args()


def load_json(path: Path) -> dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path} must contain a JSON object.")
    return data


def sample_mean_luma(image: Image.Image, box: tuple[float, float, float, float]) -> float:
    left = int(image.width * box[0])
    top = int(image.height * box[1])
    right = int(image.width * box[2])
    bottom = int(image.height * box[3])
    crop = image.crop((left, top, max(left + 1, right), max(top + 1, bottom))).convert("L")
    pixels = list(crop.getdata()) if not hasattr(crop, "get_flattened_data") else list(crop.get_flattened_data())
    return sum(pixels) / max(1, len(pixels))


def image_features(frame_path: Path | None) -> dict[str, Any]:
    if frame_path is None or not frame_path.exists():
        return {"available": False}
    image = Image.open(frame_path).convert("RGB")
    return {
        "available": True,
        "frame_size": [image.width, image.height],
        "center_luma": round(sample_mean_luma(image, (0.34, 0.18, 0.84, 0.82)), 2),
        "bottom_hud_luma": round(sample_mean_luma(image, (0.20, 0.82, 0.82, 0.97)), 2),
        "top_luma": round(sample_mean_luma(image, (0.20, 0.02, 0.82, 0.12)), 2),
    }


def crop_metrics(readiness: dict[str, Any]) -> dict[str, Any]:
    crops = readiness.get("debug", {}).get("crops") if isinstance(readiness.get("debug"), dict) else {}
    if not isinstance(crops, dict):
        crops = {}
    metrics: dict[str, Any] = {}
    for name in ("health_bar", "mana_bar"):
        entry = crops.get(name)
        if isinstance(entry, dict):
            metrics[name] = {
                "within_frame": entry.get("within_frame"),
                "non_dark_ratio": entry.get("non_dark_ratio"),
                "matched_column_ratio": entry.get("matched_column_ratio"),
            }
    return metrics


def classify_phase(readiness: dict[str, Any], features: dict[str, Any]) -> dict[str, Any]:
    phase = readiness.get("phase_hint", {}).get("phase") if isinstance(readiness.get("phase_hint"), dict) else None
    ready = readiness.get("ready") is True
    metrics = crop_metrics(readiness)
    auto = readiness.get("debug", {}).get("auto_detected_bars") if isinstance(readiness.get("debug"), dict) else {}
    auto_found = (
        isinstance(auto, dict)
        and isinstance(auto.get("health_bar"), list)
        and isinstance(auto.get("mana_bar"), list)
    )

    if ready:
        return {
            "phase": "in_game_hud",
            "confidence": 0.95,
            "operator_next_action": "record_observations",
            "reasons": ["recording_readiness is ready"],
        }
    if phase == "window_missing":
        return {
            "phase": "window_missing",
            "confidence": 1.0,
            "operator_next_action": "ensure_dota2_window",
            "reasons": ["Dota 2 window is not visible to the window finder"],
        }
    if auto_found:
        return {
            "phase": "roi_mismatch_recalibration_available",
            "confidence": 0.9,
            "operator_next_action": "apply_config_suggestion_or_review_auto_detected_bars",
            "reasons": ["automatic scan found health and mana bar candidates"],
        }

    health = metrics.get("health_bar", {})
    mana = metrics.get("mana_bar", {})
    health_dark = float(health.get("non_dark_ratio") or 0.0) < 0.02
    mana_dark = float(mana.get("non_dark_ratio") or 0.0) < 0.02
    center_luma = float(features.get("center_luma") or 0.0)
    bottom_luma = float(features.get("bottom_hud_luma") or 0.0)
    if phase in {"non_game_hud_screen", "hud_not_detected"} and health_dark and mana_dark:
        specific = "settings_or_menu_overlay" if center_luma > bottom_luma + 5 else "non_game_hud_screen"
        return {
            "phase": specific,
            "confidence": 0.82 if specific == "settings_or_menu_overlay" else 0.78,
            "operator_next_action": "close_menu_and_enter_local_practice_or_bot_game",
            "reasons": [
                "configured HUD ROIs are dark",
                "automatic HUD bar scan found no candidates",
                "center panel is brighter than bottom HUD area" if specific == "settings_or_menu_overlay" else "no HUD bars visible",
            ],
        }

    return {
        "phase": str(phase or "unknown"),
        "confidence": 0.5,
        "operator_next_action": "inspect_readiness_debug_latest_frame",
        "reasons": ["readiness did not match a more specific screen phase"],
    }


def classify_dota_screen_phase(readiness_path: Path, frame_path: Path | None) -> dict[str, Any]:
    readiness = load_json(readiness_path)
    features = image_features(frame_path)
    classification = classify_phase(readiness, features)
    return {
        "format": SCREEN_PHASE_FORMAT,
        "valid": True,
        "source_readiness": readiness_path.as_posix(),
        "source_frame": frame_path.as_posix() if frame_path is not None else None,
        "readiness_status": readiness.get("status"),
        "readiness_phase": readiness.get("phase_hint", {}).get("phase")
        if isinstance(readiness.get("phase_hint"), dict)
        else None,
        "classification": classification,
        "image_features": features,
        "crop_metrics": crop_metrics(readiness),
        "safety_boundary": [
            "offline_artifact_read_only",
            "no_screen_capture",
            "no_input_sent",
            "no_process_memory_read",
        ],
    }


def main() -> None:
    args = parse_args()
    summary = classify_dota_screen_phase(args.readiness, args.frame)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {args.out}")


if __name__ == "__main__":
    main()
