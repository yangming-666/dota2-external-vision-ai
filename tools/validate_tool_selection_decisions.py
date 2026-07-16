from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.export_tool_selection_decisions import (
    DECISIONS_FORMAT,
    export_tool_selection_decisions,
    render_markdown,
)
from tools.validate_project_next_action import load_json

VALIDATION_FORMAT = "tool_selection_decisions_validation_v1"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Validate tool_selection_decisions_v1 against the scorecard.")
    parser.add_argument("--decisions", type=Path, default=Path("docs/tool_selection_decisions.json"))
    parser.add_argument("--markdown", type=Path, default=Path("docs/tool_selection_decisions.md"))
    parser.add_argument("--scorecard", type=Path, default=Path("docs/tool_selection_scorecard.json"))
    parser.add_argument("--out", type=Path, default=None)
    return parser.parse_args()


def issue(code: str, message: str, expected: Any = None, actual: Any = None) -> dict[str, Any]:
    item: dict[str, Any] = {"severity": "error", "code": code, "message": message}
    if expected is not None:
        item["expected"] = expected
    if actual is not None:
        item["actual"] = actual
    return item


def entry_by_id(summary: dict[str, Any]) -> dict[str, dict[str, Any]]:
    entries = summary.get("entries")
    if not isinstance(entries, list):
        return {}
    return {
        str(item["subsystem_id"]): item
        for item in entries
        if isinstance(item, dict) and isinstance(item.get("subsystem_id"), str)
    }


def validate_tool_selection_decisions(
    *,
    decisions_path: Path = Path("docs/tool_selection_decisions.json"),
    markdown_path: Path | None = Path("docs/tool_selection_decisions.md"),
    scorecard_path: Path = Path("docs/tool_selection_scorecard.json"),
) -> dict[str, Any]:
    issues: list[dict[str, Any]] = []
    if decisions_path.exists():
        decisions = load_json(decisions_path)
    else:
        decisions = {}
        issues.append(issue("missing_tool_selection_decisions", f"{decisions_path} does not exist."))
    expected = export_tool_selection_decisions(scorecard_path)

    if decisions.get("format") != DECISIONS_FORMAT:
        issues.append(issue("invalid_format", f"format must be {DECISIONS_FORMAT}."))
    if decisions.get("valid") is not True:
        issues.append(issue("decisions_not_marked_valid", "tool selection decisions must be marked valid."))
    if decisions.get("policy", {}).get("license_metadata_advisory_only") is not True:
        issues.append(issue("license_policy_not_advisory", "license metadata must remain advisory only."))
    if decisions.get("policy", {}).get("selected_candidate_must_be_top_ranked") is not True:
        issues.append(issue("missing_top_rank_policy", "selected candidate must be top ranked."))

    for field in ("decision_count", "policy"):
        if decisions.get(field) != expected.get(field):
            issues.append(
                issue(
                    f"{field}_mismatch",
                    f"{field} does not match current scorecard-derived decisions.",
                    expected.get(field),
                    decisions.get(field),
                )
            )

    generated_entries = entry_by_id(decisions)
    expected_entries = entry_by_id(expected)
    if sorted(generated_entries) != sorted(expected_entries):
        issues.append(
            issue(
                "entry_ids_mismatch",
                "decision entry ids do not match current scorecard.",
                sorted(expected_entries),
                sorted(generated_entries),
            )
        )
    for subsystem_id, expected_entry in expected_entries.items():
        generated_entry = generated_entries.get(subsystem_id)
        if generated_entry is None:
            continue
        for field in (
            "selected_tool",
            "selected_score",
            "runner_up_score",
            "score_margin",
            "decision_basis",
            "license_influence",
            "why_selected",
            "adoption_gate",
            "verification",
            "top_alternatives",
            "fallback_triggers",
        ):
            if generated_entry.get(field) != expected_entry.get(field):
                issues.append(
                    issue(
                        f"entry_{field}_mismatch",
                        f"{subsystem_id}.{field} does not match current scorecard.",
                        expected_entry.get(field),
                        generated_entry.get(field),
                    )
                )
        if generated_entry.get("license_influence") != "none_advisory_only":
            issues.append(issue("license_influence_not_none", "license must not influence ranking.", subsystem_id))

    if markdown_path is not None:
        expected_markdown = render_markdown(expected)
        if not markdown_path.exists():
            issues.append(issue("missing_tool_selection_decisions_markdown", f"{markdown_path} does not exist."))
        elif markdown_path.read_text(encoding="utf-8") != expected_markdown:
            issues.append(
                issue(
                    "tool_selection_decisions_markdown_mismatch",
                    "tool selection decisions markdown does not match current scorecard.",
                )
            )

    error_count = len(issues)
    return {
        "format": VALIDATION_FORMAT,
        "valid": error_count == 0,
        "source_tool_selection_decisions": decisions_path.as_posix(),
        "source_tool_selection_decisions_markdown": markdown_path.as_posix() if markdown_path is not None else None,
        "source_tool_selection_scorecard": scorecard_path.as_posix(),
        "error_count": error_count,
        "warning_count": 0,
        "issues": issues,
    }


def main() -> None:
    args = parse_args()
    summary = validate_tool_selection_decisions(
        decisions_path=args.decisions,
        markdown_path=args.markdown,
        scorecard_path=args.scorecard,
    )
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
