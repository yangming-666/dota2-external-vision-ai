from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.suggest_config_from_readiness import SUGGESTION_FORMAT, load_json
from vision_ai.config import AppConfig

APPLY_FORMAT = "config_suggestion_apply_v1"
ROLLBACK_FORMAT = "config_suggestion_rollback_v1"
ALLOWED_CHANGE_PATHS = {"perception.rois.health_bar", "perception.rois.mana_bar"}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Safely apply or roll back a generated config suggestion.")
    subparsers = parser.add_subparsers(dest="command", required=True)

    apply_parser = subparsers.add_parser("apply", help="Apply a suggested config after validation and backup.")
    apply_parser.add_argument("--config", type=Path, default=Path("config.local.json"))
    apply_parser.add_argument("--suggested", type=Path, default=Path("config.suggested.json"))
    apply_parser.add_argument("--suggestion-summary", type=Path, default=Path("config_suggestion.json"))
    apply_parser.add_argument("--backup", type=Path, default=Path("config.local.json.bak"))
    apply_parser.add_argument("--out", type=Path, default=Path("config_apply_summary.json"))

    rollback_parser = subparsers.add_parser("rollback", help="Restore config from a previous backup.")
    rollback_parser.add_argument("--config", type=Path, default=Path("config.local.json"))
    rollback_parser.add_argument("--backup", type=Path, default=Path("config.local.json.bak"))
    rollback_parser.add_argument("--out", type=Path, default=Path("config_rollback_summary.json"))
    return parser.parse_args()


def json_diff_paths(left: Any, right: Any, prefix: str = "") -> set[str]:
    if isinstance(left, dict) and isinstance(right, dict):
        paths: set[str] = set()
        for key in sorted(set(left) | set(right)):
            child_prefix = f"{prefix}.{key}" if prefix else str(key)
            if key not in left or key not in right:
                paths.add(child_prefix)
            else:
                paths.update(json_diff_paths(left[key], right[key], child_prefix))
        return paths
    if left != right:
        return {prefix}
    return set()


def validate_config_object(path: Path, value: dict[str, Any]) -> None:
    try:
        AppConfig.model_validate(value)
    except Exception as exc:
        raise ValueError(f"{path} is not a valid AppConfig: {exc}") from exc


def validate_suggestion_summary(path: Path, value: dict[str, Any]) -> set[str]:
    if value.get("format") != SUGGESTION_FORMAT:
        raise ValueError(f"{path} must use {SUGGESTION_FORMAT} format.")
    changes = value.get("changes")
    if not isinstance(changes, list):
        raise ValueError(f"{path} must contain a changes list.")
    paths: set[str] = set()
    for change in changes:
        if not isinstance(change, dict) or not isinstance(change.get("path"), str):
            raise ValueError(f"{path} contains an invalid change entry.")
        paths.add(change["path"])
    if not paths:
        raise ValueError(f"{path} does not contain any changes to apply.")
    unsupported = paths - ALLOWED_CHANGE_PATHS
    if unsupported:
        raise ValueError(f"{path} contains unsupported change path(s): {', '.join(sorted(unsupported))}.")
    return paths


def apply_config_suggestion(
    config_path: Path,
    suggested_path: Path,
    suggestion_summary_path: Path,
    backup_path: Path,
    out_path: Path,
) -> dict[str, Any]:
    current = load_json(config_path)
    suggested = load_json(suggested_path)
    suggestion_summary = load_json(suggestion_summary_path)
    validate_config_object(config_path, current)
    validate_config_object(suggested_path, suggested)
    summary_paths = validate_suggestion_summary(suggestion_summary_path, suggestion_summary)

    changed_paths = json_diff_paths(current, suggested)
    if not changed_paths:
        raise ValueError("suggested config is identical to current config.")
    unsupported = changed_paths - ALLOWED_CHANGE_PATHS
    if unsupported:
        raise ValueError(f"suggested config modifies unsupported path(s): {', '.join(sorted(unsupported))}.")
    undocumented = changed_paths - summary_paths
    if undocumented:
        raise ValueError(f"suggested config has undocumented change path(s): {', '.join(sorted(undocumented))}.")

    backup_path.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(config_path, backup_path)
    config_path.write_text(json.dumps(suggested, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    summary = {
        "format": APPLY_FORMAT,
        "source_config": config_path.as_posix(),
        "suggested_config": suggested_path.as_posix(),
        "source_suggestion_summary": suggestion_summary_path.as_posix(),
        "backup": backup_path.as_posix(),
        "applied_change_count": len(changed_paths),
        "applied_paths": sorted(changed_paths),
        "rollback_command": (
            "python tools/apply_config_suggestion.py rollback "
            f"--config {config_path.as_posix()} "
            f"--backup {backup_path.as_posix()}"
        ),
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return summary


def rollback_config(config_path: Path, backup_path: Path, out_path: Path) -> dict[str, Any]:
    backup = load_json(backup_path)
    validate_config_object(backup_path, backup)
    shutil.copy2(backup_path, config_path)
    summary = {
        "format": ROLLBACK_FORMAT,
        "restored_config": config_path.as_posix(),
        "backup": backup_path.as_posix(),
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return summary


def main() -> None:
    args = parse_args()
    if args.command == "apply":
        summary = apply_config_suggestion(args.config, args.suggested, args.suggestion_summary, args.backup, args.out)
    else:
        summary = rollback_config(args.config, args.backup, args.out)
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
