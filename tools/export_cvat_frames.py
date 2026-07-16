from __future__ import annotations

import argparse
import json
import os
import shutil
from pathlib import Path
from typing import Any


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Export recorded observation screenshots for CVAT labeling.")
    parser.add_argument(
        "--input", type=Path, required=True, help="Observation directory containing observations.jsonl."
    )
    parser.add_argument("--out", type=Path, required=True, help="Output directory for images/ and manifest.json.")
    parser.add_argument("--every", type=int, default=5, help="Export every Nth frame by observation index.")
    return parser.parse_args()


def read_observations(jsonl_path: Path) -> list[dict[str, Any]]:
    observations: list[dict[str, Any]] = []
    with jsonl_path.open("r", encoding="utf-8") as f:
        for line_number, line in enumerate(f, start=1):
            stripped = line.strip()
            if not stripped:
                continue
            try:
                record = json.loads(stripped)
            except json.JSONDecodeError as exc:
                raise ValueError(f"Invalid JSON at {jsonl_path}:{line_number}: {exc}") from exc
            if not isinstance(record, dict):
                raise ValueError(f"Observation at {jsonl_path}:{line_number} must be a JSON object.")
            observations.append(record)
    return observations


def resolve_screenshot(input_dir: Path, screenshot_value: Any) -> Path:
    if not isinstance(screenshot_value, str) or not screenshot_value:
        raise ValueError("Observation is missing a non-empty screenshot field.")

    screenshot_path = Path(screenshot_value)
    if screenshot_path.is_absolute():
        return screenshot_path
    if screenshot_path.parts and screenshot_path.parts[0] == "screenshots":
        return input_dir / screenshot_path
    return input_dir / "screenshots" / screenshot_path


def relative_to_directory(path: Path, directory: Path) -> str:
    try:
        return path.resolve().relative_to(directory.resolve()).as_posix()
    except ValueError:
        return Path(os.path.relpath(path, directory)).as_posix()


def compact_summary(value: Any) -> Any:
    if not isinstance(value, dict):
        return value

    summary: dict[str, Any] = {}
    for key in (
        "kind",
        "timestamp",
        "health_ratio",
        "mana_ratio",
        "confidence",
        "params",
        "reason",
    ):
        if key in value:
            summary[key] = value[key]

    hero = value.get("hero")
    if isinstance(hero, dict):
        summary["hero"] = {key: hero[key] for key in ("health_ratio", "mana_ratio", "confidence") if key in hero}

    enemies = value.get("enemy_candidates")
    if enemies is None:
        enemies = value.get("visible_enemies")
    if isinstance(enemies, list):
        summary["enemy_candidates_count"] = len(enemies)

    return summary or value


def exported_image_name(record: dict[str, Any], source_path: Path) -> str:
    index = record.get("index")
    try:
        index_number = int(index)
        prefix = f"frame_{index_number:06d}"
    except (TypeError, ValueError):
        prefix = source_path.stem
    return f"{prefix}{source_path.suffix.lower() or '.png'}"


def export_frames(input_dir: Path, out_dir: Path, every: int) -> dict[str, Any]:
    if every <= 0:
        raise ValueError("--every must be a positive integer.")

    jsonl_path = input_dir / "observations.jsonl"
    screenshot_dir = input_dir / "screenshots"
    if not jsonl_path.is_file():
        raise FileNotFoundError(f"Missing observations file: {jsonl_path}")
    if not screenshot_dir.is_dir():
        raise FileNotFoundError(f"Missing screenshots directory: {screenshot_dir}")

    images_dir = out_dir / "images"
    images_dir.mkdir(parents=True, exist_ok=True)

    frames: list[dict[str, Any]] = []
    for ordinal, record in enumerate(read_observations(jsonl_path)):
        index_value = record.get("index", ordinal)
        try:
            index = int(index_value)
        except (TypeError, ValueError):
            index = ordinal

        if index % every != 0:
            continue

        source_path = resolve_screenshot(input_dir, record.get("screenshot"))
        if not source_path.is_file():
            raise FileNotFoundError(f"Missing screenshot for observation {index}: {source_path}")

        image_name = exported_image_name({"index": index}, source_path)
        exported_path = images_dir / image_name
        shutil.copy2(source_path, exported_path)

        frame: dict[str, Any] = {
            "index": index,
            "timestamp": record.get("timestamp"),
            "source_screenshot": relative_to_directory(source_path, input_dir),
            "exported_image": relative_to_directory(exported_path, out_dir),
        }
        if "state" in record:
            frame["state_summary"] = compact_summary(record["state"])
        if "suggested_action" in record:
            frame["action_summary"] = compact_summary(record["suggested_action"])
        elif "action" in record:
            frame["action_summary"] = compact_summary(record["action"])
        frames.append(frame)

    manifest = {
        "source_observations": relative_to_directory(jsonl_path, out_dir),
        "every": every,
        "frames": frames,
    }

    out_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = out_dir / "manifest.json"
    with manifest_path.open("w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
        f.write("\n")

    return manifest


def main() -> None:
    args = parse_args()
    manifest = export_frames(args.input, args.out, args.every)
    print(f"exported {len(manifest['frames'])} frames to {args.out / 'images'}")
    print(f"wrote {args.out / 'manifest.json'}")


if __name__ == "__main__":
    main()
