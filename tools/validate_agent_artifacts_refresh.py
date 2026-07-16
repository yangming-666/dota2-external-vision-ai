from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

REFRESH_VALIDATION_FORMAT = "agent_artifacts_refresh_validation_v1"
REQUIRED_OUTPUTS = {
    "agent_tasks_manifest",
    "agent_briefings_manifest",
    "agent_dispatch",
    "agent_handoffs_manifest",
    "agent_status_report",
    "project_progress_audit",
    "agent_backlog",
    "dependency_matrix",
    "dependency_install_plan",
    "technical_selection_backlog",
    "tool_selection_scorecard",
    "tool_selection_decisions",
    "technical_adoption_plan",
    "project_input_plan",
    "remaining_input_gaps",
    "architecture_execution_map",
    "agent_execution_plan",
    "agent_execution_queue",
    "project_next_action",
    "agent_runbook",
    "goal_completion_audit",
    "goal_completion_markdown",
}
REQUIRED_VALIDATION_CHECKS = {
    "agent_briefings",
    "agent_dispatch",
    "agent_execution_queue",
    "agent_handoffs",
    "agent_runbook",
    "agent_acceptance_run",
    "project_next_action",
    "remaining_input_gaps",
    "live_readiness_run",
    "project_entrypoints",
    "tool_selection_decisions",
    "technical_adoption_alignment",
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Validate agent_artifacts_refresh_v1 summary output.")
    parser.add_argument("--input", type=Path, default=Path("refresh_summary.json"))
    parser.add_argument("--out", type=Path, default=None)
    return parser.parse_args()


def load_json(path: Path) -> dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path} must contain a JSON object.")
    return data


def issue(code: str, message: str, **extra: Any) -> dict[str, Any]:
    item = {"severity": "error", "code": code, "message": message}
    item.update({key: value for key, value in extra.items() if value is not None})
    return item


def validation_check_names(summary: dict[str, Any]) -> set[str]:
    checks = summary.get("validation", {}).get("checks")
    if not isinstance(checks, list):
        return set()
    return {
        str(check["name"])
        for check in checks
        if isinstance(check, dict) and isinstance(check.get("name"), str) and check.get("valid") is True
    }


def validate_agent_artifacts_refresh(path: Path) -> dict[str, Any]:
    issues: list[dict[str, Any]] = []
    if not path.exists():
        issues.append(issue("missing_refresh_summary", f"{path} does not exist."))
        summary: dict[str, Any] = {}
    else:
        summary = load_json(path)

    if summary.get("format") != "agent_artifacts_refresh_v1":
        issues.append(issue("invalid_format", "refresh summary format must be agent_artifacts_refresh_v1."))
    if summary.get("valid") is not True:
        issues.append(issue("refresh_summary_not_valid", "refresh summary top-level valid must be true."))

    artifacts = summary.get("artifacts")
    if not isinstance(artifacts, dict):
        issues.append(issue("missing_artifacts", "refresh summary must contain artifacts object."))
        artifacts = {}
    else:
        expected_positive_counts = (
            "task_card_count",
            "briefing_count",
            "dispatch_agent_count",
            "handoff_count",
            "tool_selection_subsystem_count",
            "tool_selection_decision_count",
            "agent_runbook_agent_count",
            "agent_execution_queue_ready_count",
        )
        for field in expected_positive_counts:
            if not isinstance(artifacts.get(field), int) or artifacts.get(field, 0) <= 0:
                issues.append(issue("artifact_count_not_positive", f"artifacts.{field} must be a positive integer."))
        if artifacts.get("goal_completion_audit_valid") is not True:
            issues.append(issue("goal_completion_audit_not_valid", "goal completion audit validation must be true."))
        if artifacts.get("goal_complete") is True and artifacts.get("goal_completion_incomplete_count", 0) != 0:
            issues.append(
                issue(
                    "goal_complete_with_incomplete_requirements",
                    "goal_complete cannot be true while incomplete requirements remain.",
                )
            )

    outputs = summary.get("outputs")
    if not isinstance(outputs, dict):
        issues.append(issue("missing_outputs", "refresh summary must contain outputs object."))
        outputs = {}
    missing_outputs = sorted(REQUIRED_OUTPUTS - set(outputs))
    for name in missing_outputs:
        issues.append(issue("missing_output_reference", f"outputs.{name} is required.", output=name))
    for name, value in outputs.items():
        if not isinstance(value, str) or not value:
            issues.append(issue("invalid_output_reference", f"outputs.{name} must be a non-empty path string."))
            continue
        output_path = Path(value)
        if not output_path.is_absolute():
            output_path = path.parent / output_path
        if not output_path.exists():
            issues.append(issue("output_path_missing", f"referenced output does not exist: {value}", output=name))

    validation = summary.get("validation")
    if not isinstance(validation, dict):
        issues.append(issue("missing_project_contract_validation", "refresh summary must embed project contracts."))
        validation = {}
    if validation.get("format") != "project_contracts_validation_v1":
        issues.append(issue("invalid_project_contract_validation_format", "embedded validation has wrong format."))
    if validation.get("valid") is not True or int(validation.get("error_count", 0)) != 0:
        issues.append(issue("project_contract_validation_not_valid", "embedded project contracts must be valid."))
    missing_checks = sorted(REQUIRED_VALIDATION_CHECKS - validation_check_names(summary))
    for name in missing_checks:
        issues.append(issue("missing_project_contract_check", f"embedded validation missing valid check: {name}", check=name))

    goal_validation = summary.get("goal_completion_audit_validation")
    if not isinstance(goal_validation, dict):
        issues.append(
            issue(
                "missing_goal_completion_audit_validation",
                "refresh summary must embed goal completion audit validation.",
            )
        )
        goal_validation = {}
    if goal_validation.get("format") != "goal_completion_audit_validation_v1":
        issues.append(issue("invalid_goal_completion_audit_validation_format", "goal audit validation has wrong format."))
    if goal_validation.get("valid") is not True or int(goal_validation.get("error_count", 0)) != 0:
        issues.append(issue("goal_completion_audit_validation_not_valid", "goal audit validation must be valid."))

    error_count = len(issues)
    return {
        "format": REFRESH_VALIDATION_FORMAT,
        "valid": error_count == 0,
        "source_refresh_summary": path.as_posix(),
        "error_count": error_count,
        "warning_count": 0,
        "issues": issues,
    }


def main() -> None:
    args = parse_args()
    summary = validate_agent_artifacts_refresh(args.input)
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
