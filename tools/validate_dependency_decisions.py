from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

ALLOWED_PHASES = {"integrated", "adapter_boundary", "candidate", "fallback_only", "defer"}
ALLOWED_LICENSE_REVIEWS = {"verified_permissive", "needs_review", "restrictive_requires_approval", "stdlib_or_internal"}
ALLOWED_RISK_LEVELS = {"low", "medium", "high"}
REQUIRED_FIELDS = {
    "subsystem_id",
    "owner",
    "phase",
    "recommended_tools",
    "fallback_tools",
    "license_review",
    "risk_level",
    "rationale",
    "evidence_urls",
    "blocked_until",
}
LICENSE_BLOCKER_TERMS = ("license", "licence", "许可证", "许可协议")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Validate dependency_decisions_v1 JSON.")
    parser.add_argument("--input", type=Path, default=Path("dependency_decisions.json"))
    parser.add_argument("--open-source-stack", type=Path, default=Path("open_source_stack.json"))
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


def string_list(value: Any) -> bool:
    return isinstance(value, list) and all(isinstance(item, str) for item in value)


def evidence_list(value: Any) -> bool:
    if not non_empty_string_list(value):
        return False
    return all(item.startswith(("http://", "https://", "docs/", "OPEN_SOURCE_STACK_zh_CN.md")) for item in value)


def open_source_subsystem_ids(path: Path) -> set[str]:
    stack = load_json(path)
    return {
        item["id"] for item in stack.get("subsystems", []) if isinstance(item, dict) and isinstance(item.get("id"), str)
    }


def validate_decision(decision: Any, known_subsystems: set[str], seen_ids: set[str]) -> list[dict[str, Any]]:
    issues: list[dict[str, Any]] = []
    if not isinstance(decision, dict):
        return [issue("error", "invalid_decision", "decision must be an object")]
    subsystem_id = decision.get("subsystem_id") if isinstance(decision.get("subsystem_id"), str) else None
    missing = sorted(REQUIRED_FIELDS - set(decision))
    for field in missing:
        issues.append(issue("error", "missing_field", f"missing required field: {field}", subsystem_id))
    if subsystem_id is None or not subsystem_id:
        issues.append(issue("error", "invalid_subsystem_id", "subsystem_id must be a non-empty string", subsystem_id))
    elif subsystem_id in seen_ids:
        issues.append(issue("error", "duplicate_subsystem_id", f"duplicate subsystem_id: {subsystem_id}", subsystem_id))
    else:
        seen_ids.add(subsystem_id)
    if subsystem_id is not None and subsystem_id not in known_subsystems and not subsystem_id.endswith("_fallback"):
        issues.append(
            issue(
                "error",
                "unknown_subsystem_id",
                "subsystem_id must match open_source_stack or be an explicit *_fallback decision",
                subsystem_id,
            )
        )

    phase = decision.get("phase")
    if phase not in ALLOWED_PHASES:
        issues.append(issue("error", "invalid_phase", f"phase must be one of {sorted(ALLOWED_PHASES)}", subsystem_id))
    license_review = decision.get("license_review")
    if license_review not in ALLOWED_LICENSE_REVIEWS:
        issues.append(
            issue(
                "error",
                "invalid_license_review",
                f"license_review must be one of {sorted(ALLOWED_LICENSE_REVIEWS)}",
                subsystem_id,
            )
        )
    risk_level = decision.get("risk_level")
    if risk_level not in ALLOWED_RISK_LEVELS:
        issues.append(
            issue(
                "error", "invalid_risk_level", f"risk_level must be one of {sorted(ALLOWED_RISK_LEVELS)}", subsystem_id
            )
        )

    if phase not in {"fallback_only", "defer"} and not non_empty_string_list(decision.get("recommended_tools")):
        issues.append(
            issue("error", "missing_recommended_tools", "active decisions must list recommended_tools", subsystem_id)
        )
    if "recommended_tools" in decision and not string_list(decision.get("recommended_tools")):
        issues.append(
            issue("error", "invalid_recommended_tools", "recommended_tools must be a string list", subsystem_id)
        )
    for field in ("fallback_tools", "blocked_until"):
        if field in decision and not string_list(decision.get(field)):
            issues.append(issue("error", "invalid_list", f"{field} must be a string list", subsystem_id))
    for blocker in decision.get("blocked_until", []):
        if isinstance(blocker, str) and any(term in blocker.lower() for term in LICENSE_BLOCKER_TERMS):
            issues.append(
                issue(
                    "error",
                    "license_blocker_not_allowed",
                    "license metadata is advisory only and must not appear in blocked_until",
                    subsystem_id,
                )
            )
    if "evidence_urls" in decision and not evidence_list(decision.get("evidence_urls")):
        issues.append(
            issue(
                "error",
                "invalid_evidence_urls",
                "evidence_urls must be non-empty http(s) or local doc references",
                subsystem_id,
            )
        )
    if isinstance(decision.get("rationale"), str) and len(decision["rationale"].strip()) < 20:
        issues.append(issue("warning", "short_rationale", "rationale is very short", subsystem_id))
    if risk_level == "high" and not non_empty_string_list(decision.get("blocked_until")):
        issues.append(
            issue(
                "error",
                "high_risk_without_blocker",
                "high-risk decisions must list blocked_until conditions",
                subsystem_id,
            )
        )
    return issues


def validate_dependency_decisions(path: Path, open_source_stack_path: Path) -> dict[str, Any]:
    data = load_json(path)
    known_subsystems = open_source_subsystem_ids(open_source_stack_path)
    issues: list[dict[str, Any]] = []
    if data.get("format") != "dependency_decisions_v1":
        issues.append(issue("error", "invalid_format", "format must be dependency_decisions_v1"))
    policy = data.get("policy")
    if not isinstance(policy, dict):
        issues.append(issue("error", "invalid_policy", "policy must be an object"))
    else:
        for key in (
            "evidence_required",
            "technical_fit_required",
            "no_heavy_framework_in_main_loop",
            "thin_adapters_only",
        ):
            if policy.get(key) is not True:
                issues.append(issue("error", "policy_disabled", f"policy.{key} must be true"))
    decisions = data.get("decisions")
    if not isinstance(decisions, list):
        issues.append(issue("error", "invalid_decisions", "decisions must be a list"))
        decisions = []

    seen_ids: set[str] = set()
    for decision in decisions:
        issues.extend(validate_decision(decision, known_subsystems, seen_ids))

    covered_subsystems = {item.get("subsystem_id") for item in decisions if isinstance(item, dict)}
    for missing in sorted(known_subsystems - covered_subsystems):
        issues.append(
            issue(
                "error", "missing_subsystem_decision", "open_source_stack subsystem has no dependency decision", missing
            )
        )

    error_count = sum(1 for item in issues if item["severity"] == "error")
    warning_count = sum(1 for item in issues if item["severity"] == "warning")
    return {
        "format": "dependency_decisions_validation_v1",
        "valid": error_count == 0,
        "decision_count": len(decisions),
        "covered_subsystem_count": len(known_subsystems & covered_subsystems),
        "error_count": error_count,
        "warning_count": warning_count,
        "issues": issues,
    }


def main() -> None:
    args = parse_args()
    summary = validate_dependency_decisions(args.input, args.open_source_stack)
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
