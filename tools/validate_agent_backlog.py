from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.export_agent_backlog import BACKLOG_FORMAT, export_agent_backlog, render_markdown
from tools.plan_offline_pipeline import PipelinePaths

BACKLOG_VALIDATION_FORMAT = "agent_backlog_validation_v1"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Validate agent_backlog_v1 against current project artifacts.")
    parser.add_argument("--backlog", type=Path, default=Path("docs/agent_backlog.json"))
    parser.add_argument("--markdown", type=Path, default=Path("docs/agent_backlog.md"))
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


def validate_agent_backlog(
    *,
    backlog_path: Path,
    markdown_path: Path | None = Path("docs/agent_backlog.md"),
    work_packages_path: Path = Path("work_packages.json"),
    open_source_stack_path: Path = Path("open_source_stack.json"),
    dependency_decisions_path: Path = Path("dependency_decisions.json"),
    pipeline_paths: PipelinePaths | None = None,
) -> dict[str, Any]:
    issues: list[dict[str, Any]] = []
    if not backlog_path.exists():
        issues.append(issue("missing_agent_backlog", f"{backlog_path} does not exist."))
        actual: dict[str, Any] = {}
    else:
        actual = load_json(backlog_path)

    paths = pipeline_paths or PipelinePaths()
    expected = export_agent_backlog(
        comparable_path(work_packages_path),
        comparable_path(open_source_stack_path),
        comparable_path(dependency_decisions_path),
        paths,
    )

    if actual.get("format") != BACKLOG_FORMAT:
        issues.append(issue("invalid_format", f"agent backlog format must be {BACKLOG_FORMAT}."))
    for field in (
        "valid",
        "agent_count",
        "task_count",
        "ready_task_count",
        "blocked_task_count",
        "agents",
    ):
        if actual.get(field) != expected.get(field):
            issues.append(
                issue(
                    f"backlog_{field}_mismatch",
                    f"agent backlog {field} does not match current generated backlog.",
                    expected.get(field),
                    actual.get(field),
                )
            )

    if markdown_path is not None:
        expected_markdown = render_markdown(expected)
        if not markdown_path.exists():
            issues.append(issue("missing_agent_backlog_markdown", f"{markdown_path} does not exist."))
        elif markdown_path.read_text(encoding="utf-8") != expected_markdown:
            issues.append(issue("agent_backlog_markdown_mismatch", "agent backlog markdown is stale."))

    error_count = len(issues)
    return {
        "format": BACKLOG_VALIDATION_FORMAT,
        "valid": error_count == 0,
        "source_agent_backlog": backlog_path.as_posix(),
        "source_agent_backlog_markdown": markdown_path.as_posix() if markdown_path is not None else None,
        "error_count": error_count,
        "warning_count": 0,
        "issues": issues,
    }


def main() -> None:
    args = parse_args()
    summary = validate_agent_backlog(
        backlog_path=args.backlog,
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
