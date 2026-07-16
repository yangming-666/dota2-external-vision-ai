from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.audit_project_progress import AUDIT_FORMAT, audit_project_progress, render_markdown
from tools.plan_offline_pipeline import PipelinePaths

PROGRESS_AUDIT_VALIDATION_FORMAT = "project_progress_audit_validation_v1"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Validate project_progress_audit_v1 against current project inputs.")
    parser.add_argument("--audit", type=Path, default=Path("docs/project_progress_audit.json"))
    parser.add_argument("--markdown", type=Path, default=Path("docs/project_progress_audit.md"))
    parser.add_argument("--work-packages", type=Path, default=Path("work_packages.json"))
    parser.add_argument("--open-source-stack", type=Path, default=Path("open_source_stack.json"))
    parser.add_argument("--dependency-decisions", type=Path, default=Path("dependency_decisions.json"))
    parser.add_argument("--config", type=Path, default=Path("config.local.json"))
    parser.add_argument("--observations", type=Path, default=Path("observations"))
    parser.add_argument("--dataset", type=Path, default=Path("dataset"))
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


def validate_project_progress_audit(
    *,
    audit_path: Path,
    markdown_path: Path | None = Path("docs/project_progress_audit.md"),
    work_packages_path: Path = Path("work_packages.json"),
    open_source_stack_path: Path = Path("open_source_stack.json"),
    dependency_decisions_path: Path = Path("dependency_decisions.json"),
    pipeline_paths: PipelinePaths | None = None,
) -> dict[str, Any]:
    issues: list[dict[str, Any]] = []
    if not audit_path.exists():
        issues.append(issue("missing_project_progress_audit", f"{audit_path} does not exist."))
        actual: dict[str, Any] = {}
    else:
        actual = load_json(audit_path)

    paths = pipeline_paths or PipelinePaths()
    expected = audit_project_progress(
        comparable_path(work_packages_path),
        comparable_path(open_source_stack_path),
        comparable_path(dependency_decisions_path),
        paths,
    )

    if actual.get("format") != AUDIT_FORMAT:
        issues.append(issue("invalid_format", f"project progress audit format must be {AUDIT_FORMAT}."))
    for field in (
        "valid",
        "source_work_packages",
        "source_open_source_stack",
        "source_dependency_decisions",
        "agent_count",
        "subsystem_count",
        "pipeline_counts",
        "dependency_state_counts",
        "next_ready",
        "error_count",
        "warning_count",
        "issues",
        "agents",
    ):
        if actual.get(field) != expected.get(field):
            issues.append(
                issue(
                    f"project_progress_{field}_mismatch",
                    f"project progress audit {field} does not match current generated audit.",
                    expected.get(field),
                    actual.get(field),
                )
            )

    if markdown_path is not None:
        if not markdown_path.exists():
            issues.append(issue("missing_project_progress_audit_markdown", f"{markdown_path} does not exist."))
        elif markdown_path.read_text(encoding="utf-8") != render_markdown(expected):
            issues.append(issue("project_progress_audit_markdown_mismatch", "project progress audit markdown is stale."))

    error_count = len(issues)
    return {
        "format": PROGRESS_AUDIT_VALIDATION_FORMAT,
        "valid": error_count == 0,
        "source_project_progress_audit": audit_path.as_posix(),
        "source_project_progress_audit_markdown": markdown_path.as_posix() if markdown_path is not None else None,
        "error_count": error_count,
        "warning_count": 0,
        "issues": issues,
    }


def main() -> None:
    args = parse_args()
    summary = validate_project_progress_audit(
        audit_path=args.audit,
        markdown_path=args.markdown,
        work_packages_path=args.work_packages,
        open_source_stack_path=args.open_source_stack,
        dependency_decisions_path=args.dependency_decisions,
        pipeline_paths=PipelinePaths(
            config=args.config,
            observations_dir=args.observations,
            dataset_dir=args.dataset,
        ),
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
