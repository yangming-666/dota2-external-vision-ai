from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.export_license_review_backlog import (
    LICENSE_REVIEW_FORMAT,
    export_license_review_backlog,
    render_markdown,
)

LICENSE_REVIEW_VALIDATION_FORMAT = "license_review_backlog_validation_v1"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Validate license_review_backlog_v1 against dependency decisions.")
    parser.add_argument("--backlog", type=Path, default=Path("docs/license_review_backlog.json"))
    parser.add_argument("--markdown", type=Path, default=Path("docs/license_review_backlog.md"))
    parser.add_argument("--dependency-decisions", type=Path, default=Path("dependency_decisions.json"))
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


def validate_license_review_backlog(
    *,
    backlog_path: Path,
    markdown_path: Path | None = Path("docs/license_review_backlog.md"),
    dependency_decisions_path: Path = Path("dependency_decisions.json"),
) -> dict[str, Any]:
    issues: list[dict[str, Any]] = []
    if not backlog_path.exists():
        issues.append(issue("missing_license_review_backlog", f"{backlog_path} does not exist."))
        actual: dict[str, Any] = {}
    else:
        actual = load_json(backlog_path)

    expected = export_license_review_backlog(comparable_path(dependency_decisions_path))
    if actual.get("format") != LICENSE_REVIEW_FORMAT:
        issues.append(issue("invalid_format", f"license review backlog format must be {LICENSE_REVIEW_FORMAT}."))
    for field in (
        "source_dependency_decisions",
        "valid",
        "review_count",
        "owner_counts",
        "review_action_counts",
        "risk_counts",
        "entries",
    ):
        if actual.get(field) != expected.get(field):
            issues.append(
                issue(
                    f"license_review_{field}_mismatch",
                    f"license review backlog {field} does not match current generated backlog.",
                    expected.get(field),
                    actual.get(field),
                )
            )

    for entry in actual.get("entries", []) if isinstance(actual.get("entries"), list) else []:
        if not isinstance(entry, dict):
            continue
        if entry.get("advisory_only") is not True:
            issues.append(issue("license_review_not_advisory_only", "license review entries must remain advisory."))
        if entry.get("blocks_runtime_adoption") is not False:
            issues.append(issue("license_review_blocks_runtime", "license metadata must not block local evaluation."))
        if entry.get("runtime_adoption_allowed") is not True:
            issues.append(issue("license_review_runtime_not_allowed", "runtime adoption should remain allowed."))

    if markdown_path is not None:
        if not markdown_path.exists():
            issues.append(issue("missing_license_review_markdown", f"{markdown_path} does not exist."))
        elif markdown_path.read_text(encoding="utf-8") != render_markdown(expected):
            issues.append(issue("license_review_markdown_mismatch", "license review markdown is stale."))

    error_count = len(issues)
    return {
        "format": LICENSE_REVIEW_VALIDATION_FORMAT,
        "valid": error_count == 0,
        "source_license_review_backlog": backlog_path.as_posix(),
        "source_license_review_markdown": markdown_path.as_posix() if markdown_path is not None else None,
        "error_count": error_count,
        "warning_count": 0,
        "issues": issues,
    }


def main() -> None:
    args = parse_args()
    summary = validate_license_review_backlog(
        backlog_path=args.backlog,
        markdown_path=args.markdown,
        dependency_decisions_path=args.dependency_decisions,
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
