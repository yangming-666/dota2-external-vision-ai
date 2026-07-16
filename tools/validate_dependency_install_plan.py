from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.export_dependency_install_plan import export_dependency_install_plan

DEPENDENCY_INSTALL_PLAN_VALIDATION_FORMAT = "dependency_install_plan_validation_v1"
DEPENDENCY_INSTALL_PLAN_FORMAT = "dependency_install_plan_v1"
ALLOWED_ACTIONS = {
    "defer",
    "install_python_modules",
    "manual_dependency_mapping_required",
    "none",
    "satisfy_project_inputs",
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Validate dependency_install_plan_v1 against dependency_matrix.json.")
    parser.add_argument("--plan", type=Path, default=Path("dependency_install_plan.json"))
    parser.add_argument("--matrix", type=Path, default=Path("dependency_matrix.json"))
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


def comparable_path(path: Path) -> Path:
    try:
        return path.resolve().relative_to(Path.cwd().resolve())
    except ValueError:
        return path


def validate_dependency_install_plan(
    *,
    plan_path: Path = Path("dependency_install_plan.json"),
    matrix_path: Path = Path("dependency_matrix.json"),
) -> dict[str, Any]:
    issues: list[dict[str, Any]] = []
    if not plan_path.exists():
        issues.append(issue("missing_dependency_install_plan", f"{plan_path} does not exist."))
        actual: dict[str, Any] = {}
    else:
        actual = load_json(plan_path)

    expected = export_dependency_install_plan(comparable_path(matrix_path))
    if actual.get("format") != DEPENDENCY_INSTALL_PLAN_FORMAT:
        issues.append(issue("invalid_format", f"dependency install plan format must be {DEPENDENCY_INSTALL_PLAN_FORMAT}."))
    for field in ("source_dependency_matrix", "agent_filter", "entry_count", "action_counts", "entries"):
        if actual.get(field) != expected.get(field):
            issues.append(
                issue(
                    f"dependency_install_plan_{field}_mismatch",
                    f"dependency install plan {field} does not match current generated plan.",
                    expected.get(field),
                    actual.get(field),
                )
            )

    entries = actual.get("entries")
    if isinstance(entries, list):
        for entry in entries:
            if not isinstance(entry, dict):
                issues.append(issue("dependency_install_plan_invalid_entry", "install plan entries must be objects."))
                continue
            subsystem_id = entry.get("subsystem_id")
            action = entry.get("action")
            command = entry.get("command")
            if action not in ALLOWED_ACTIONS:
                issues.append(
                    issue(
                        "dependency_install_plan_unknown_action",
                        f"{subsystem_id} has an unknown dependency action.",
                        sorted(ALLOWED_ACTIONS),
                        action,
                    )
                )
            if action == "install_python_modules":
                if not isinstance(command, str) or not command.startswith("pip install "):
                    issues.append(
                        issue(
                            "dependency_install_plan_missing_install_command",
                            f"{subsystem_id} install action must include a safe pip install command.",
                        )
                    )
                if not entry.get("recommended_missing_python_modules"):
                    issues.append(
                        issue(
                            "dependency_install_plan_install_without_missing_modules",
                            f"{subsystem_id} install action must name recommended missing modules.",
                        )
                    )
            elif command is not None:
                issues.append(
                    issue(
                        "dependency_install_plan_unexpected_command",
                        f"{subsystem_id} action {action} must not carry an install command.",
                    )
                )
            if not isinstance(entry.get("reason"), str) or not entry.get("reason"):
                issues.append(
                    issue("dependency_install_plan_missing_reason", f"{subsystem_id} must include an action reason.")
                )
    else:
        issues.append(issue("dependency_install_plan_entries_not_list", "entries must be a list."))

    error_count = len(issues)
    return {
        "format": DEPENDENCY_INSTALL_PLAN_VALIDATION_FORMAT,
        "valid": error_count == 0,
        "source_dependency_install_plan": plan_path.as_posix(),
        "source_dependency_matrix": matrix_path.as_posix(),
        "error_count": error_count,
        "warning_count": 0,
        "issues": issues,
    }


def main() -> None:
    args = parse_args()
    summary = validate_dependency_install_plan(plan_path=args.plan, matrix_path=args.matrix)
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
