from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.export_goal_completion_audit import AUDIT_FORMAT, export_goal_completion_audit, render_markdown

GOAL_AUDIT_VALIDATION_FORMAT = "goal_completion_audit_validation_v1"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Validate goal_completion_audit_v1 against current project artifacts.")
    parser.add_argument("--audit", type=Path, default=Path("docs/goal_completion_audit.json"))
    parser.add_argument("--markdown", type=Path, default=Path("docs/goal_completion_audit.md"))
    parser.add_argument("--architecture-map", type=Path, default=Path("docs/architecture_execution_map.json"))
    parser.add_argument("--tool-scorecard", type=Path, default=Path("docs/tool_selection_scorecard.json"))
    parser.add_argument("--work-packages", type=Path, default=Path("work_packages.json"))
    parser.add_argument("--execution-queue", type=Path, default=Path("docs/agent_execution_queue.json"))
    parser.add_argument("--project-input-plan", type=Path, default=Path("docs/project_input_plan.json"))
    parser.add_argument("--project-contracts", type=Path, default=Path("project_contracts_validation.json"))
    parser.add_argument("--out", type=Path, default=None)
    return parser.parse_args()


def load_json(path: Path) -> dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path} must contain a JSON object.")
    return data


def issue(code: str, message: str, expected: Any = None, actual: Any = None) -> dict[str, Any]:
    item: dict[str, Any] = {"severity": "error", "code": code, "message": message}
    if expected is not None:
        item["expected"] = expected
    if actual is not None:
        item["actual"] = actual
    return item


def requirement_by_id(audit: dict[str, Any]) -> dict[str, dict[str, Any]]:
    requirements = audit.get("requirements")
    if not isinstance(requirements, list):
        return {}
    return {
        str(item["id"]): item for item in requirements if isinstance(item, dict) and isinstance(item.get("id"), str)
    }


def comparable_path(path: Path) -> Path:
    try:
        return path.resolve().relative_to(Path.cwd().resolve())
    except ValueError:
        return path


def validate_goal_completion_audit_data(
    *,
    generated: dict[str, Any],
    markdown_text: str | None,
    expected: dict[str, Any],
) -> list[dict[str, Any]]:
    issues: list[dict[str, Any]] = []
    if generated.get("format") != AUDIT_FORMAT:
        issues.append(issue("invalid_format", f"goal completion audit format must be {AUDIT_FORMAT}."))

    for field in (
        "valid",
        "goal_complete",
        "requirement_count",
        "proven_count",
        "incomplete_count",
        "next_recommended_actions",
    ):
        if generated.get(field) != expected.get(field):
            issues.append(
                issue(
                    f"top_level_{field}_mismatch",
                    f"{field} does not match the current computed goal completion audit.",
                    expected.get(field),
                    generated.get(field),
                )
            )

    generated_requirements = requirement_by_id(generated)
    expected_requirements = requirement_by_id(expected)
    if sorted(generated_requirements) != sorted(expected_requirements):
        issues.append(
            issue(
                "requirement_ids_mismatch",
                "requirement ids do not match the current computed goal completion audit.",
                sorted(expected_requirements),
                sorted(generated_requirements),
            )
        )

    for requirement_id, expected_item in expected_requirements.items():
        generated_item = generated_requirements.get(requirement_id)
        if generated_item is None:
            continue
        for field in ("status", "evidence", "gaps", "next_actions"):
            if generated_item.get(field) != expected_item.get(field):
                issues.append(
                    issue(
                        f"requirement_{field}_mismatch",
                        f"requirement {requirement_id}.{field} does not match current evidence.",
                        expected_item.get(field),
                        generated_item.get(field),
                    )
                )

    if markdown_text is not None and markdown_text != render_markdown(expected):
        issues.append(
            issue(
                "goal_completion_audit_markdown_mismatch",
                "goal completion audit markdown does not match the current rendered audit.",
            )
        )
    return issues


def validate_goal_completion_audit(
    *,
    audit_path: Path,
    markdown_path: Path | None = Path("docs/goal_completion_audit.md"),
    architecture_map_path: Path = Path("docs/architecture_execution_map.json"),
    tool_scorecard_path: Path = Path("docs/tool_selection_scorecard.json"),
    work_packages_path: Path = Path("work_packages.json"),
    execution_queue_path: Path = Path("docs/agent_execution_queue.json"),
    project_input_plan_path: Path = Path("docs/project_input_plan.json"),
    project_contracts_path: Path = Path("project_contracts_validation.json"),
) -> dict[str, Any]:
    issues: list[dict[str, Any]] = []
    if not audit_path.exists():
        issues.append(issue("missing_goal_completion_audit", f"{audit_path} does not exist."))
        generated: dict[str, Any] = {}
    else:
        generated = load_json(audit_path)

    expected = export_goal_completion_audit(
        architecture_map_path=comparable_path(architecture_map_path),
        tool_scorecard_path=comparable_path(tool_scorecard_path),
        work_packages_path=comparable_path(work_packages_path),
        execution_queue_path=comparable_path(execution_queue_path),
        project_input_plan_path=comparable_path(project_input_plan_path),
        project_contracts_path=comparable_path(project_contracts_path),
    )

    if markdown_path is not None:
        actual_markdown: str | None = None
        if not markdown_path.exists():
            issues.append(issue("missing_goal_completion_audit_markdown", f"{markdown_path} does not exist."))
        else:
            actual_markdown = markdown_path.read_text(encoding="utf-8")
        issues.extend(
            validate_goal_completion_audit_data(
                generated=generated,
                markdown_text=actual_markdown,
                expected=expected,
            )
        )
    else:
        issues.extend(
            validate_goal_completion_audit_data(
                generated=generated,
                markdown_text=None,
                expected=expected,
            )
        )

    error_count = len(issues)
    return {
        "format": GOAL_AUDIT_VALIDATION_FORMAT,
        "valid": error_count == 0,
        "source_goal_completion_audit": audit_path.as_posix(),
        "source_goal_completion_audit_markdown": markdown_path.as_posix() if markdown_path is not None else None,
        "source_architecture_map": architecture_map_path.as_posix(),
        "source_tool_scorecard": tool_scorecard_path.as_posix(),
        "source_work_packages": work_packages_path.as_posix(),
        "source_execution_queue": execution_queue_path.as_posix(),
        "source_project_input_plan": project_input_plan_path.as_posix(),
        "source_project_contracts": project_contracts_path.as_posix(),
        "error_count": error_count,
        "warning_count": 0,
        "issues": issues,
    }


def main() -> None:
    args = parse_args()
    summary = validate_goal_completion_audit(
        audit_path=args.audit,
        markdown_path=args.markdown,
        architecture_map_path=args.architecture_map,
        tool_scorecard_path=args.tool_scorecard,
        work_packages_path=args.work_packages,
        execution_queue_path=args.execution_queue,
        project_input_plan_path=args.project_input_plan,
        project_contracts_path=args.project_contracts,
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
