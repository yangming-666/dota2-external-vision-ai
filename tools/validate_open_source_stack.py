from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

REQUIRED_FIELDS = {
    "id",
    "owner",
    "name",
    "status",
    "primary_tools",
    "fallback_tools",
    "integration_boundary",
    "project_code_responsibility",
    "do_not_build",
    "references",
}
ALLOWED_STATUS = {
    "planned",
    "adapter_boundary",
    "protocol_baseline",
    "integrated_baseline",
    "json_baseline",
    "rapidocr_lazy_adapter",
    "pure_rules_baseline",
}
GLOBAL_SAFETY = {
    "screen_and_offline_files_only",
    "no_process_memory_read",
    "no_injection_or_hooks",
    "no_anti_cheat_bypass",
    "no_network_match_automation",
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Validate open_source_stack_v1 JSON.")
    parser.add_argument("--input", type=Path, default=Path("open_source_stack.json"))
    parser.add_argument("--out", type=Path, default=None)
    return parser.parse_args()


def load_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict):
        raise ValueError(f"{path} must contain a JSON object.")
    return data


def issue(severity: str, code: str, message: str, subsystem_id: str | None = None) -> dict[str, Any]:
    result: dict[str, Any] = {"severity": severity, "code": code, "message": message}
    if subsystem_id is not None:
        result["subsystem_id"] = subsystem_id
    return result


def non_empty_string_list(value: Any) -> bool:
    return isinstance(value, list) and bool(value) and all(isinstance(item, str) and item for item in value)


def validate_subsystem(value: Any, seen_ids: set[str]) -> list[dict[str, Any]]:
    issues: list[dict[str, Any]] = []
    if not isinstance(value, dict):
        return [issue("error", "invalid_subsystem", "subsystem must be an object")]
    subsystem_id = value.get("id") if isinstance(value.get("id"), str) else None
    for field in sorted(REQUIRED_FIELDS - set(value)):
        issues.append(issue("error", "missing_field", f"missing required field: {field}", subsystem_id))
    if subsystem_id is None or not subsystem_id:
        issues.append(issue("error", "invalid_id", "subsystem id must be a non-empty string", subsystem_id))
    elif subsystem_id in seen_ids:
        issues.append(issue("error", "duplicate_id", f"duplicate subsystem id: {subsystem_id}", subsystem_id))
    else:
        seen_ids.add(subsystem_id)
    if value.get("status") not in ALLOWED_STATUS:
        issues.append(issue("error", "invalid_status", f"status must be one of {sorted(ALLOWED_STATUS)}", subsystem_id))
    for field in ("primary_tools", "fallback_tools", "do_not_build", "references"):
        if field in value and not non_empty_string_list(value.get(field)):
            issues.append(issue("error", "invalid_list", f"{field} must be a non-empty string list", subsystem_id))
    if "do_not_build" in value and non_empty_string_list(value.get("do_not_build")) is False:
        issues.append(
            issue("error", "missing_do_not_build", "do_not_build must explain what not to reinvent", subsystem_id)
        )
    return issues


def validate_open_source_stack(path: Path) -> dict[str, Any]:
    data = load_json(path)
    issues: list[dict[str, Any]] = []
    if data.get("format") != "open_source_stack_v1":
        issues.append(issue("error", "invalid_format", "format must be open_source_stack_v1"))
    policy = data.get("policy")
    if not isinstance(policy, dict):
        issues.append(issue("error", "invalid_policy", "policy must be an object"))
    else:
        if policy.get("prefer_existing_tools") is not True:
            issues.append(issue("error", "prefer_existing_tools_disabled", "prefer_existing_tools must be true"))
        if policy.get("thin_adapters_only") is not True:
            issues.append(issue("error", "thin_adapters_disabled", "thin_adapters_only must be true"))
        safety = policy.get("safety_boundary")
        safety_set = {item for item in safety if isinstance(item, str)} if isinstance(safety, list) else set()
        for missing in sorted(GLOBAL_SAFETY - safety_set):
            issues.append(issue("error", "missing_safety_boundary", f"missing safety boundary: {missing}"))
    subsystems = data.get("subsystems")
    if not isinstance(subsystems, list):
        issues.append(issue("error", "invalid_subsystems", "subsystems must be a list"))
        subsystems = []
    seen_ids: set[str] = set()
    for subsystem in subsystems:
        issues.extend(validate_subsystem(subsystem, seen_ids))
    error_count = sum(1 for item in issues if item["severity"] == "error")
    warning_count = sum(1 for item in issues if item["severity"] == "warning")
    return {
        "format": "open_source_stack_validation_v1",
        "valid": error_count == 0,
        "subsystem_count": len(subsystems),
        "error_count": error_count,
        "warning_count": warning_count,
        "issues": issues,
    }


def main() -> None:
    args = parse_args()
    summary = validate_open_source_stack(args.input)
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
