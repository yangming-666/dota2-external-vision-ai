from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.suggest_config_from_readiness import make_config_suggestion
from vision_ai.hud_layout import detect_hud_rois, draw_preview


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Suggest HUD ROI config from an existing screenshot.")
    parser.add_argument("--config", type=Path, default=Path("config.local.json"))
    parser.add_argument("--image", type=Path, default=Path("calibration_screenshot.png"))
    parser.add_argument("--out", type=Path, default=Path("config.suggested.json"))
    parser.add_argument("--summary", type=Path, default=Path("config_suggestion.json"))
    parser.add_argument("--preview", type=Path, default=Path("readiness_debug/config_suggestion_preview.png"))
    return parser.parse_args()


def load_json(path: Path) -> dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path} must contain a JSON object.")
    return data


def suggest_config_from_image(
    config_path: Path,
    image_path: Path,
    out_path: Path,
    summary_path: Path,
    preview_path: Path | None = None,
) -> dict[str, Any]:
    config = load_json(config_path)
    with Image.open(image_path) as image:
        rois = detect_hud_rois(image)
        if preview_path is not None:
            preview_path.parent.mkdir(parents=True, exist_ok=True)
            draw_preview(image, rois, preview_path)
    readiness = {
        "format": "recording_readiness_v1",
        "source_config": config_path.as_posix(),
        "phase_hint": {"phase": "roi_mismatch_recalibration_available"},
        "debug": {
            "source_image": image_path.as_posix(),
            "auto_detected_bars": {
                "health_bar": rois.get("health_bar"),
                "mana_bar": rois.get("mana_bar"),
            },
        },
    }
    suggested, summary = make_config_suggestion(config, readiness)
    summary = dict(summary)
    summary["source_config"] = config_path.as_posix()
    summary["source_image"] = image_path.as_posix()
    summary["suggested_config"] = out_path.as_posix()
    summary["preview"] = preview_path.as_posix() if preview_path is not None else None
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(suggested, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return summary


def main() -> None:
    args = parse_args()
    summary = suggest_config_from_image(args.config, args.image, args.out, args.summary, args.preview)
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    raise SystemExit(0 if summary["change_count"] > 0 else 2)


if __name__ == "__main__":
    main()
