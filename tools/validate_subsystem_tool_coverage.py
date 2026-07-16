from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

FORMAT = "subsystem_tool_coverage_validation_v1"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Validate selected scorecard tools are listed by subsystem.")
    parser.add_argument("--open-source-stack", type=Path, default=Path("open_source_stack.json"))
    parser.add_argument("--tool-scorecard", type=Path, default=Path("docs/tool_selection_scorecard.json"))
    parser.add_argument("--out", type=Path, default=None)
    return parser.parse_args()


def load_json(path: Path) -> dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path} must contain a JSON object.")
    return data


def issue(
    severity: str,
    code: str,
    message: str,
    *,
    subsystem_id: str | None = None,
    tool: str | None = None,
) -> dict[str, Any]:
    result: dict[str, Any] = {"severity": severity, "code": code, "message": message}
    if subsystem_id is not None:
        result["subsystem_id"] = subsystem_id
    if tool is not None:
        result["tool"] = tool
    return result


def normalize_tool(value: Any) -> str:
    text = str(value).strip().lower()
    if text.startswith("future "):
        text = text[len("future ") :]
    return " ".join(text.replace("_", " ").replace("-", " ").split())


def subsystem_tools(open_source_stack: dict[str, Any]) -> dict[str, set[str]]:
    result: dict[str, set[str]] = {}
    subsystems = open_source_stack.get("subsystems")
    if not isinstance(subsystems, list):
        return result
    for subsystem in subsystems:
        if not isinstance(subsystem, dict) or not isinstance(subsystem.get("id"), str):
            continue
        tools: set[str] = set()
        for field in ("primary_tools", "fallback_tools"):
            values = subsystem.get(field)
            if isinstance(values, list):
                tools.update(normalize_tool(value) for value in values)
        result[subsystem["id"]] = tools
    return result


def validate_subsystem_tool_coverage(open_source_stack_path: Path, tool_scorecard_path: Path) -> dict[str, Any]:
    open_source_stack = load_json(open_source_stack_path)
    scorecard = load_json(tool_scorecard_path)
    issues: list[dict[str, Any]] = []

    if open_source_stack.get("format") != "open_source_stack_v1":
        issues.append(
            issue("error", "invalid_open_source_stack_format", "open source stack must be open_source_stack_v1")
        )
    if scorecard.get("format") != "tool_selection_scorecard_v1":
        issues.append(issue("error", "invalid_scorecard_format", "scorecard must be tool_selection_scorecard_v1"))

    tools_by_subsystem = subsystem_tools(open_source_stack)
    checked_count = 0
    for entry in scorecard.get("entries", []):
        if not isinstance(entry, dict):
            continue
        subsystem_id = entry.get("subsystem_id")
        selected_tool = entry.get("selected_tool")
        if not isinstance(subsystem_id, str) or not isinstance(selected_tool, str):
            continue
        if entry.get("selected_status") == "defer":
            continue
        checked_count += 1
        declared_tools = tools_by_subsystem.get(subsystem_id)
        if declared_tools is None:
            issues.append(
                issue(
                    "error",
                    "scorecard_subsystem_missing",
                    "scorecard subsystem has no matching open-source stack subsystem",
                    subsystem_id=subsystem_id,
                    tool=selected_tool,
                )
            )
            continue
        if normalize_tool(selected_tool) not in declared_tools:
            issues.append(
                issue(
                    "error",
                    "selected_tool_not_in_subsystem_stack",
                    "scorecard selected tool must be listed in subsystem primary_tools or fallback_tools",
                    subsystem_id=subsystem_id,
                    tool=selected_tool,
                )
            )

    error_count = sum(1 for item in issues if item["severity"] == "error")
    warning_count = sum(1 for item in issues if item["severity"] == "warning")
    return {
        "format": FORMAT,
        "valid": error_count == 0,
        "checked_selected_tool_count": checked_count,
        "error_count": error_count,
        "warning_count": warning_count,
        "issues": issues,
    }


def main() -> None:
    args = parse_args()
    summary = validate_subsystem_tool_coverage(args.open_source_stack, args.tool_scorecard)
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
