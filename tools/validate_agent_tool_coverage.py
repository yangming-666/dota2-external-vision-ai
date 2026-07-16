from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

FORMAT = "agent_tool_coverage_validation_v1"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Validate selected tools are assigned to owning agent packages.")
    parser.add_argument("--work-packages", type=Path, default=Path("work_packages.json"))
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
    agent_id: str | None = None,
    subsystem_id: str | None = None,
    tool: str | None = None,
) -> dict[str, Any]:
    result: dict[str, Any] = {"severity": severity, "code": code, "message": message}
    if agent_id is not None:
        result["agent_id"] = agent_id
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


def package_tools(work_packages: dict[str, Any]) -> dict[str, set[str]]:
    result: dict[str, set[str]] = {}
    packages = work_packages.get("packages")
    if not isinstance(packages, list):
        return result
    for package in packages:
        if not isinstance(package, dict) or not isinstance(package.get("id"), str):
            continue
        tools = package.get("open_source_stack")
        result[package["id"]] = {normalize_tool(tool) for tool in tools} if isinstance(tools, list) else set()
    return result


def validate_agent_tool_coverage(work_packages_path: Path, tool_scorecard_path: Path) -> dict[str, Any]:
    work_packages = load_json(work_packages_path)
    scorecard = load_json(tool_scorecard_path)
    issues: list[dict[str, Any]] = []

    if work_packages.get("format") != "agent_work_packages_v1":
        issues.append(issue("error", "invalid_work_packages_format", "work packages must be agent_work_packages_v1"))
    if scorecard.get("format") != "tool_selection_scorecard_v1":
        issues.append(issue("error", "invalid_scorecard_format", "scorecard must be tool_selection_scorecard_v1"))

    tools_by_agent = package_tools(work_packages)
    checked_count = 0
    for entry in scorecard.get("entries", []):
        if not isinstance(entry, dict):
            continue
        owner = entry.get("owner")
        subsystem_id = entry.get("subsystem_id")
        selected_tool = entry.get("selected_tool")
        if not isinstance(owner, str) or not isinstance(subsystem_id, str) or not isinstance(selected_tool, str):
            continue
        if entry.get("selected_status") == "defer":
            continue
        checked_count += 1
        owner_tools = tools_by_agent.get(owner)
        if owner_tools is None:
            issues.append(
                issue(
                    "error",
                    "selected_tool_owner_missing",
                    "scorecard owner has no matching work package",
                    agent_id=owner,
                    subsystem_id=subsystem_id,
                    tool=selected_tool,
                )
            )
            continue
        if normalize_tool(selected_tool) not in owner_tools:
            issues.append(
                issue(
                    "error",
                    "selected_tool_not_in_agent_stack",
                    "scorecard selected tool must be listed in the owning agent open_source_stack",
                    agent_id=owner,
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
    summary = validate_agent_tool_coverage(args.work_packages, args.tool_scorecard)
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
