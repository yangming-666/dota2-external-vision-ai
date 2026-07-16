from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.validate_agent_handoffs import validate_tool_selection_decisions

VALIDATION_FORMAT = "agent_briefings_validation_v1"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Validate agent_briefings_manifest_v1 and briefing file contents.")
    parser.add_argument("--manifest", type=Path, default=Path("docs/agent_briefings/manifest.json"))
    parser.add_argument("--out", type=Path, default=None)
    return parser.parse_args()


def load_json(path: Path) -> dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path} must contain a JSON object.")
    return data


def issue(severity: str, code: str, message: str, agent_id: str | None = None) -> dict[str, Any]:
    item: dict[str, Any] = {"severity": severity, "code": code, "message": message}
    if agent_id is not None:
        item["agent_id"] = agent_id
    return item


def resolve_briefing_path(manifest_path: Path, path_value: str) -> Path:
    path = Path(path_value)
    if path.is_absolute():
        return path
    return manifest_path.parent.parent.parent / path


def validate_briefing_file(path: Path, entry: dict[str, Any]) -> list[dict[str, Any]]:
    agent_id = entry.get("id") if isinstance(entry.get("id"), str) else None
    if not path.exists():
        return [issue("error", "briefing_file_missing", f"briefing file does not exist: {path}", agent_id)]

    briefing = load_json(path)
    issues: list[dict[str, Any]] = []
    if briefing.get("format") != "agent_briefing_v1":
        issues.append(issue("error", "invalid_briefing_format", "briefing format must be agent_briefing_v1", agent_id))
    briefing_agent = briefing.get("agent") if isinstance(briefing.get("agent"), dict) else {}
    if briefing_agent.get("id") != agent_id:
        issues.append(issue("error", "briefing_agent_id_mismatch", "briefing agent.id must match manifest id", agent_id))

    decisions = briefing.get("tool_selection_decisions")
    issues.extend(validate_tool_selection_decisions(decisions, agent_id))
    decision_count = len(decisions) if isinstance(decisions, list) else None
    if entry.get("tool_selection_decision_count") != decision_count:
        issues.append(
            issue(
                "error",
                "briefing_tool_selection_decision_count_mismatch",
                "manifest tool_selection_decision_count must match briefing tool_selection_decisions length",
                agent_id,
            )
        )

    scorecards = briefing.get("tool_selection_scorecards")
    scorecard_count = len(scorecards) if isinstance(scorecards, list) else None
    if entry.get("tool_selection_scorecard_count") != scorecard_count:
        issues.append(
            issue(
                "error",
                "briefing_tool_selection_scorecard_count_mismatch",
                "manifest tool_selection_scorecard_count must match briefing tool_selection_scorecards length",
                agent_id,
            )
        )
    return issues


def validate_agent_briefings(manifest_path: Path) -> dict[str, Any]:
    issues: list[dict[str, Any]] = []
    if not manifest_path.exists():
        issues.append(issue("error", "missing_agent_briefings_manifest", f"{manifest_path} does not exist."))
        return {
            "format": VALIDATION_FORMAT,
            "valid": False,
            "source_manifest": manifest_path.as_posix(),
            "briefing_count": 0,
            "error_count": 1,
            "warning_count": 0,
            "issues": issues,
        }

    manifest = load_json(manifest_path)
    if manifest.get("format") != "agent_briefings_manifest_v1":
        issues.append(issue("error", "invalid_manifest_format", "manifest format must be agent_briefings_manifest_v1"))
    if not isinstance(manifest.get("source_tool_selection_decisions"), str):
        issues.append(
            issue(
                "error",
                "missing_source_tool_selection_decisions",
                "manifest must include source_tool_selection_decisions",
            )
        )

    entries = manifest.get("briefings")
    if not isinstance(entries, list):
        entries = []
        issues.append(issue("error", "invalid_briefings", "manifest briefings must be a list"))
    if isinstance(manifest.get("briefing_count"), int) and manifest["briefing_count"] != len(entries):
        issues.append(issue("error", "briefing_count_mismatch", "briefing_count does not match briefings length"))

    seen: set[str] = set()
    for entry in entries:
        if not isinstance(entry, dict):
            issues.append(issue("error", "invalid_briefing_entry", "briefing manifest entry must be an object"))
            continue
        agent_id = entry.get("id") if isinstance(entry.get("id"), str) else None
        if agent_id is None:
            issues.append(issue("error", "briefing_entry_without_id", "briefing manifest entry must include id"))
            continue
        if agent_id in seen:
            issues.append(issue("error", "duplicate_briefing_id", f"duplicate briefing id: {agent_id}", agent_id))
        seen.add(agent_id)
        path_value = entry.get("path")
        if not isinstance(path_value, str) or not path_value:
            issues.append(issue("error", "briefing_entry_without_path", "briefing entry must include path", agent_id))
            continue
        issues.extend(validate_briefing_file(resolve_briefing_path(manifest_path, path_value), entry))

    error_count = sum(1 for item in issues if item.get("severity") == "error")
    warning_count = sum(1 for item in issues if item.get("severity") == "warning")
    return {
        "format": VALIDATION_FORMAT,
        "valid": error_count == 0,
        "source_manifest": manifest_path.as_posix(),
        "briefing_count": len(entries),
        "error_count": error_count,
        "warning_count": warning_count,
        "issues": issues,
    }


def main() -> None:
    args = parse_args()
    summary = validate_agent_briefings(args.manifest)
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
