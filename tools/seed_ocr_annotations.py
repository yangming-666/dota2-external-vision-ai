from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from vision_ai.config import load_config
from vision_ai.hud_roi_extractor import clamp_rect, derive_hud_ocr_rois
from vision_ai.types import HudLayout, Rect


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Seed manual OCR annotations from calibrated HUD ROIs.")
    parser.add_argument("--config", type=Path, default=Path("config.local.json"))
    parser.add_argument("--image", type=Path, default=Path("calibration_screenshot.png"))
    parser.add_argument("--out", type=Path, default=Path("ocr_annotations.json"))
    parser.add_argument("--confidence", type=float, default=1.0, help="HUD layout confidence for derived ROI priors.")
    return parser.parse_args()


def relative_to_directory(path: Path, directory: Path) -> str:
    try:
        return path.resolve().relative_to(directory.resolve()).as_posix()
    except ValueError:
        return Path(os.path.relpath(path, directory)).as_posix()


def rect_from_config(rois: dict[str, list[int]], name: str) -> Rect:
    values = rois.get(name)
    if values is None:
        raise ValueError(f"config perception.rois is missing required ROI: {name}")
    return Rect(int(values[0]), int(values[1]), int(values[2]), int(values[3]))


def hud_layout_from_config(config_path: Path, confidence: float) -> HudLayout:
    config = load_config(config_path)
    rois = config.perception.rois
    return HudLayout(
        health_bar=rect_from_config(rois, "health_bar"),
        mana_bar=rect_from_config(rois, "mana_bar"),
        center_play_area=rect_from_config(rois, "center_play_area"),
        minimap=rect_from_config(rois, "minimap"),
        confidence=confidence,
    )


def image_size(path: Path) -> tuple[int, int] | tuple[None, None]:
    if not path.exists():
        return (None, None)
    with Image.open(path) as image:
        return image.size


def seed_ocr_annotations(
    config_path: Path, image_path: Path, out_path: Path, confidence: float = 1.0
) -> dict[str, Any]:
    hud = hud_layout_from_config(config_path, confidence)
    width, height = image_size(image_path)
    samples: list[dict[str, Any]] = []

    for roi in derive_hud_ocr_rois(hud):
        rect = clamp_rect(roi.rect, width=width, height=height)
        samples.append(
            {
                "image": relative_to_directory(image_path, out_path.parent),
                "field": roi.field,
                "roi": [rect.x, rect.y, rect.width, rect.height],
                "expected_text": "",
                "visible": True,
                "source": roi.source,
                "roi_confidence": roi.confidence,
                "needs_manual_label": True,
            }
        )

    manifest = {
        "format": "ocr_annotations_v1",
        "source_config": relative_to_directory(config_path, out_path.parent),
        "image": relative_to_directory(image_path, out_path.parent),
        "samples": samples,
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return manifest


def main() -> None:
    args = parse_args()
    manifest = seed_ocr_annotations(args.config, args.image, args.out, args.confidence)
    print(f"wrote {args.out}")
    print(f"samples={len(manifest['samples'])}")


if __name__ == "__main__":
    main()
