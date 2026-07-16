from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

ALIGNMENT_FORMAT = "technical_adoption_alignment_validation_v1"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Validate that technical backlog/adoption plans stay aligned with the tool scorecard."
    )
    parser.add_argument("--scorecard", type=Path, default=Path("docs/tool_selection_scorecard.json"))
    parser.add_argument("--technical-selection", type=Path, default=Path("docs/technical_selection_backlog.json"))
    parser.add_argument("--technical-adoption", type=Path, default=Path("docs/agent_technical_adoption_plan.json"))
    parser.add_argument("--out", type=Path, default=None)
    return parser.parse_args()


def load_json(path: Path) -> dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path} must contain a JSON object.")
    return data


def issue(severity: str, code: str, message: str, subsystem_id: str | None = None) -> dict[str, Any]:
    result: dict[str, Any] = {"severity": severity, "code": code, "message": message}
    if subsystem_id is not None:
        result["subsystem_id"] = subsystem_id
    return result


def entries_by_subsystem(value: Any) -> dict[str, dict[str, Any]]:
    if not isinstance(value, list):
        return {}
    return {
        str(entry["subsystem_id"]): entry
        for entry in value
        if isinstance(entry, dict) and isinstance(entry.get("subsystem_id"), str)
    }


def required_scorecard_selections(scorecard: dict[str, Any]) -> dict[str, str]:
    required: dict[str, str] = {}
    for entry in scorecard.get("entries", []):
        if not isinstance(entry, dict):
            continue
        subsystem_id = entry.get("subsystem_id")
        selected_tool = entry.get("selected_tool")
        selected_status = entry.get("selected_status")
        if not isinstance(subsystem_id, str) or not isinstance(selected_tool, str):
            continue
        if selected_status == "defer":
            continue
        required[subsystem_id] = selected_tool
    return required


def selected_candidate(entry: dict[str, Any]) -> dict[str, Any] | None:
    selected_tool = entry.get("selected_tool")
    candidates = entry.get("candidates")
    if not isinstance(selected_tool, str) or not isinstance(candidates, list):
        return None
    for candidate in candidates:
        if isinstance(candidate, dict) and candidate.get("tool") == selected_tool:
            return candidate
    return None


def validate_scorecard_profiles(scorecard: dict[str, Any]) -> list[dict[str, Any]]:
    issues: list[dict[str, Any]] = []
    for entry in scorecard.get("entries", []):
        if not isinstance(entry, dict):
            continue
        subsystem_id = entry.get("subsystem_id") if isinstance(entry.get("subsystem_id"), str) else None
        candidate = selected_candidate(entry)
        if candidate is None:
            issues.append(
                issue(
                    "error",
                    "selected_tool_missing_candidate",
                    "scorecard selected_tool must exist in candidates.",
                    subsystem_id,
                )
            )
            continue
        if candidate.get("role") == "unprofiled_candidate":
            issues.append(
                issue(
                    "error",
                    "selected_tool_unprofiled",
                    f"scorecard selected tool {entry.get('selected_tool')!r} must have a technical profile.",
                    subsystem_id,
                )
            )
        candidates = entry.get("candidates")
        if not isinstance(candidates, list):
            continue
        for raw_candidate in candidates:
            if not isinstance(raw_candidate, dict):
                continue
            if raw_candidate.get("role") != "unprofiled_candidate":
                continue
            if (
                raw_candidate.get("source") == "recommended"
                or raw_candidate.get("recommendation_status") == "adopt_or_keep"
            ):
                issues.append(
                    issue(
                        "error",
                        "important_candidate_unprofiled",
                        f"important candidate {raw_candidate.get('tool')!r} must have a technical profile.",
                        subsystem_id,
                    )
                )
    return issues


def compare_plan(
    *,
    plan_name: str,
    entries: dict[str, dict[str, Any]],
    required: dict[str, str],
    tool_field: str,
) -> list[dict[str, Any]]:
    issues: list[dict[str, Any]] = []
    for subsystem_id, entry in sorted(entries.items()):
        expected = required.get(subsystem_id)
        if expected is None:
            continue
        actual = entry.get(tool_field)
        if actual != expected:
            issues.append(
                issue(
                    "error",
                    f"{plan_name}_tool_mismatch",
                    f"{plan_name} recommends {actual!r}, but scorecard selected {expected!r}.",
                    subsystem_id,
                )
            )
    return issues


def validate_adoption_verification_commands(technical_adoption: dict[str, Any]) -> list[dict[str, Any]]:
    issues: list[dict[str, Any]] = []
    actions = technical_adoption.get("actions")
    if not isinstance(actions, list):
        return issues
    for action in actions:
        if not isinstance(action, dict):
            continue
        subsystem_id = action.get("subsystem_id") if isinstance(action.get("subsystem_id"), str) else None
        if action.get("status") == "deferred":
            continue
        commands = action.get("verification_commands")
        if not isinstance(commands, list) or not any(
            isinstance(command, str) and command.strip() for command in commands
        ):
            issues.append(
                issue(
                    "error",
                    "technical_adoption_missing_verification_command",
                    "non-deferred technical adoption actions must include verification_commands.",
                    subsystem_id,
                )
            )
    return issues


def validate_technical_adoption_alignment(
    scorecard_path: Path,
    technical_selection_path: Path,
    technical_adoption_path: Path,
) -> dict[str, Any]:
    scorecard = load_json(scorecard_path)
    technical_selection = load_json(technical_selection_path)
    technical_adoption = load_json(technical_adoption_path)

    issues: list[dict[str, Any]] = []
    if scorecard.get("format") != "tool_selection_scorecard_v1":
        issues.append(issue("error", "invalid_scorecard_format", "scorecard must be tool_selection_scorecard_v1"))
    if technical_selection.get("format") != "technical_selection_backlog_v1":
        issues.append(
            issue(
                "error",
                "invalid_technical_selection_format",
                "technical selection must be technical_selection_backlog_v1",
            )
        )
    if technical_adoption.get("format") != "agent_technical_adoption_plan_v1":
        issues.append(
            issue(
                "error",
                "invalid_technical_adoption_format",
                "technical adoption must be agent_technical_adoption_plan_v1",
            )
        )

    required = required_scorecard_selections(scorecard)
    selection_entries = entries_by_subsystem(technical_selection.get("entries", []))
    adoption_entries = entries_by_subsystem(technical_adoption.get("actions", []))
    issues.extend(validate_scorecard_profiles(scorecard))
    issues.extend(
        compare_plan(
            plan_name="technical_selection",
            entries=selection_entries,
            required=required,
            tool_field="recommended_first_tool",
        )
    )
    issues.extend(
        compare_plan(
            plan_name="technical_adoption",
            entries=adoption_entries,
            required=required,
            tool_field="recommended_first_tool",
        )
    )
    issues.extend(validate_adoption_verification_commands(technical_adoption))

    error_count = sum(1 for item in issues if item["severity"] == "error")
    warning_count = sum(1 for item in issues if item["severity"] == "warning")
    return {
        "format": ALIGNMENT_FORMAT,
        "valid": error_count == 0,
        "scorecard_subsystem_count": len(required),
        "technical_selection_count": len(selection_entries),
        "technical_adoption_count": len(adoption_entries),
        "error_count": error_count,
        "warning_count": warning_count,
        "issues": issues,
    }


def main() -> None:
    args = parse_args()
    summary = validate_technical_adoption_alignment(
        args.scorecard,
        args.technical_selection,
        args.technical_adoption,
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
