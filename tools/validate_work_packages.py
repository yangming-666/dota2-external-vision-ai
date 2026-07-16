from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

REQUIRED_FIELDS = {
    "id",
    "name",
    "status",
    "scope",
    "owned_paths",
    "not_responsible_for",
    "open_source_stack",
    "deliverables",
    "acceptance_commands",
    "safety_boundary",
}
ALLOWED_STATUS = {"planned", "in_progress", "blocked", "complete"}
GLOBAL_FORBIDDEN = {
    "no_process_memory_read",
    "no_packet_or_realtime_game_data",
    "no_dll_injection",
    "no_hooks",
    "no_anti_cheat_bypass",
    "no_network_match_automation",
    "dry_run_by_default",
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Validate agent_work_packages_v1 JSON.")
    parser.add_argument("--input", type=Path, default=Path("work_packages.json"))
    parser.add_argument("--out", type=Path, default=None)
    return parser.parse_args()


def load_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict):
        raise ValueError(f"{path} must contain a JSON object.")
    return data


def issue(severity: str, code: str, message: str, package_id: str | None = None) -> dict[str, Any]:
    result: dict[str, Any] = {"severity": severity, "code": code, "message": message}
    if package_id is not None:
        result["package_id"] = package_id
    return result


def non_empty_string_list(value: Any) -> bool:
    return isinstance(value, list) and bool(value) and all(isinstance(item, str) and item for item in value)


def validate_package(package: Any, index: int, seen_ids: set[str]) -> list[dict[str, Any]]:
    issues: list[dict[str, Any]] = []
    if not isinstance(package, dict):
        return [issue("error", "invalid_package", f"packages[{index}] must be an object")]

    package_id = package.get("id")
    id_for_issue = package_id if isinstance(package_id, str) else None
    missing = sorted(field for field in REQUIRED_FIELDS if field not in package)
    for field in missing:
        issues.append(issue("error", "missing_field", f"missing required field: {field}", id_for_issue))

    if not isinstance(package_id, str) or not package_id:
        issues.append(issue("error", "invalid_id", "package id must be a non-empty string", id_for_issue))
    elif package_id in seen_ids:
        issues.append(issue("error", "duplicate_id", f"duplicate package id: {package_id}", package_id))
    else:
        seen_ids.add(package_id)

    status = package.get("status")
    if status not in ALLOWED_STATUS:
        issues.append(issue("error", "invalid_status", f"status must be one of {sorted(ALLOWED_STATUS)}", id_for_issue))

    for field in (
        "owned_paths",
        "not_responsible_for",
        "open_source_stack",
        "deliverables",
        "acceptance_commands",
        "safety_boundary",
    ):
        if field in package and not non_empty_string_list(package.get(field)):
            issues.append(issue("error", "invalid_list", f"{field} must be a non-empty string list", id_for_issue))

    if isinstance(package.get("scope"), str) and len(package["scope"].strip()) < 10:
        issues.append(issue("warning", "short_scope", "scope is very short", id_for_issue))

    return issues


def validate_work_packages(path: Path) -> dict[str, Any]:
    data = load_json(path)
    issues: list[dict[str, Any]] = []
    if data.get("format") != "agent_work_packages_v1":
        issues.append(issue("error", "invalid_format", "format must be agent_work_packages_v1"))

    global_boundary = data.get("safety_boundary")
    if not isinstance(global_boundary, list):
        issues.append(issue("error", "invalid_safety_boundary", "global safety_boundary must be a list"))
        global_boundary_set: set[str] = set()
    else:
        global_boundary_set = {item for item in global_boundary if isinstance(item, str)}
        missing_global = sorted(GLOBAL_FORBIDDEN - global_boundary_set)
        for item in missing_global:
            issues.append(issue("error", "missing_global_safety_boundary", f"missing global safety boundary: {item}"))

    packages = data.get("packages")
    if not isinstance(packages, list):
        issues.append(issue("error", "invalid_packages", "packages must be a list"))
        packages = []

    seen_ids: set[str] = set()
    for index, package in enumerate(packages):
        issues.extend(validate_package(package, index, seen_ids))

    error_count = sum(1 for item in issues if item["severity"] == "error")
    warning_count = sum(1 for item in issues if item["severity"] == "warning")
    return {
        "format": "work_package_validation_v1",
        "valid": error_count == 0,
        "package_count": len(packages),
        "error_count": error_count,
        "warning_count": warning_count,
        "issues": issues,
    }


def main() -> None:
    args = parse_args()
    summary = validate_work_packages(args.input)
    text = json.dumps(summary, ensure_ascii=False, indent=2)
    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text + "\n", encoding="utf-8")
        print(f"wrote {args.out}")
    else:
        print(text)
    raise SystemExit(0 if summary["valid"] else 1)


if __name__ == "__main__":
    main()
