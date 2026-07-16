from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

LICENSE_REVIEW_FORMAT = "license_review_backlog_v1"
REVIEW_REQUIRED = {"needs_review", "restrictive_requires_approval"}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Export dependency decisions that are blocked on license review.")
    parser.add_argument("--dependency-decisions", type=Path, default=Path("dependency_decisions.json"))
    parser.add_argument("--out", type=Path, default=Path("docs/license_review_backlog.json"))
    parser.add_argument("--markdown", type=Path, default=Path("docs/license_review_backlog.md"))
    return parser.parse_args()


def load_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict):
        raise ValueError(f"{path} must contain a JSON object.")
    return data


def review_action(license_review: str) -> str:
    if license_review == "restrictive_requires_approval":
        return "advisory_restrictive_review"
    return "review_license"


def priority_for(decision: dict[str, Any]) -> int:
    if decision.get("license_review") == "restrictive_requires_approval" or decision.get("risk_level") == "high":
        return 100
    if decision.get("risk_level") == "medium":
        return 80
    return 60


def review_entry(decision: dict[str, Any]) -> dict[str, Any]:
    license_review = str(decision.get("license_review"))
    return {
        "subsystem_id": decision.get("subsystem_id"),
        "owner": decision.get("owner"),
        "phase": decision.get("phase"),
        "license_review": license_review,
        "risk_level": decision.get("risk_level"),
        "priority": priority_for(decision),
        "review_action": review_action(license_review),
        "advisory_only": True,
        "blocks_runtime_adoption": False,
        "runtime_adoption_allowed": True,
        "recommended_tools": decision.get("recommended_tools", []),
        "fallback_tools": decision.get("fallback_tools", []),
        "evidence_urls": decision.get("evidence_urls", []),
        "blocked_until": decision.get("blocked_until", []),
        "rationale": decision.get("rationale", ""),
        "recommended_next_steps": [
            "Treat license metadata as advisory for this private technical validation project.",
            "Prioritize technical fit, Windows compatibility, runtime performance, and adapter simplicity.",
            "Do not let license metadata block local technical evaluation.",
        ],
    }


def export_license_review_backlog_from_decisions(decisions: dict[str, Any], source: str) -> dict[str, Any]:
    if decisions.get("format") != "dependency_decisions_v1":
        raise ValueError(f"{source} must be a dependency_decisions_v1 manifest.")
    entries = [
        review_entry(decision)
        for decision in decisions.get("decisions", [])
        if isinstance(decision, dict) and decision.get("license_review") in REVIEW_REQUIRED
    ]
    entries.sort(key=lambda item: (-int(item["priority"]), str(item.get("owner")), str(item.get("subsystem_id"))))
    owners = sorted({str(item.get("owner")) for item in entries})
    actions = sorted({str(item.get("review_action")) for item in entries})
    risks = sorted({str(item.get("risk_level")) for item in entries})
    return {
        "format": LICENSE_REVIEW_FORMAT,
        "source_dependency_decisions": source,
        "valid": True,
        "review_count": len(entries),
        "owner_counts": {owner: sum(1 for item in entries if item.get("owner") == owner) for owner in owners},
        "review_action_counts": {
            action: sum(1 for item in entries if item.get("review_action") == action) for action in actions
        },
        "risk_counts": {risk: sum(1 for item in entries if item.get("risk_level") == risk) for risk in risks},
        "entries": entries,
    }


def export_license_review_backlog(dependency_decisions_path: Path) -> dict[str, Any]:
    return export_license_review_backlog_from_decisions(
        load_json(dependency_decisions_path),
        dependency_decisions_path.as_posix(),
    )


def render_markdown(backlog: dict[str, Any]) -> str:
    lines = [
        "# License Review Backlog",
        "",
        f"- Format: `{backlog['format']}`",
        f"- Valid: `{str(backlog.get('valid')).lower()}`",
        f"- Reviews: {backlog.get('review_count')}",
        "",
        "| Priority | Owner | Subsystem | Action | Risk | Blocked Until |",
        "| ---: | --- | --- | --- | --- | --- |",
    ]
    for item in backlog.get("entries", []):
        if not isinstance(item, dict):
            continue
        blocked_until = item.get("blocked_until", [])
        blocked_text = ", ".join(str(value) for value in blocked_until) if isinstance(blocked_until, list) else ""
        lines.append(
            f"| {item.get('priority')} | {item.get('owner')} | {item.get('subsystem_id')} | "
            f"{item.get('review_action')} | {item.get('risk_level')} | {blocked_text} |"
        )
    lines.append("")
    return "\n".join(lines)


def main() -> None:
    args = parse_args()
    backlog = export_license_review_backlog(args.dependency_decisions)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(backlog, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    args.markdown.parent.mkdir(parents=True, exist_ok=True)
    args.markdown.write_text(render_markdown(backlog), encoding="utf-8")
    print(f"wrote {args.out}")
    print(f"wrote {args.markdown}")


if __name__ == "__main__":
    main()
