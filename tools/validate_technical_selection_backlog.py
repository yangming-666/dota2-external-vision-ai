from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.export_technical_selection_backlog import (
    TECHNICAL_SELECTION_FORMAT,
    export_technical_selection_backlog,
    render_markdown,
)

TECHNICAL_SELECTION_VALIDATION_FORMAT = "technical_selection_backlog_validation_v1"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Validate technical_selection_backlog_v1 against dependency matrix.")
    parser.add_argument("--backlog", type=Path, default=Path("docs/technical_selection_backlog.json"))
    parser.add_argument("--markdown", type=Path, default=Path("docs/technical_selection_backlog.md"))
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


def validate_technical_selection_backlog(
    *,
    backlog_path: Path,
    markdown_path: Path | None = Path("docs/technical_selection_backlog.md"),
    matrix_path: Path = Path("dependency_matrix.json"),
) -> dict[str, Any]:
    issues: list[dict[str, Any]] = []
    if not backlog_path.exists():
        issues.append(issue("missing_technical_selection_backlog", f"{backlog_path} does not exist."))
        actual: dict[str, Any] = {}
    else:
        actual = load_json(backlog_path)

    expected = export_technical_selection_backlog(comparable_path(matrix_path))
    if actual.get("format") != TECHNICAL_SELECTION_FORMAT:
        issues.append(issue("invalid_format", f"technical selection format must be {TECHNICAL_SELECTION_FORMAT}."))
    for field in ("source_dependency_matrix", "valid", "entry_count", "owner_counts", "state_counts", "entries"):
        if actual.get(field) != expected.get(field):
            issues.append(
                issue(
                    f"technical_selection_{field}_mismatch",
                    f"technical selection backlog {field} does not match current generated backlog.",
                    expected.get(field),
                    actual.get(field),
                )
            )

    entries = actual.get("entries")
    if isinstance(entries, list):
        for entry in entries:
            if not isinstance(entry, dict):
                continue
            subsystem_id = entry.get("subsystem_id")
            for field in ("recommended_first_tool", "recommended_first_role", "selection_reason"):
                if not isinstance(entry.get(field), str) or not entry.get(field):
                    issues.append(
                        issue(
                            "technical_selection_missing_required_field",
                            f"{subsystem_id} must include {field}.",
                        )
                    )
            verification = entry.get("verification")
            if not isinstance(verification, list) or not verification:
                issues.append(
                    issue(
                        "technical_selection_missing_verification",
                        f"{subsystem_id} must include verification criteria.",
                    )
                )

    if markdown_path is not None:
        if not markdown_path.exists():
            issues.append(issue("missing_technical_selection_markdown", f"{markdown_path} does not exist."))
        elif markdown_path.read_text(encoding="utf-8") != render_markdown(expected):
            issues.append(issue("technical_selection_markdown_mismatch", "technical selection markdown is stale."))

    error_count = len(issues)
    return {
        "format": TECHNICAL_SELECTION_VALIDATION_FORMAT,
        "valid": error_count == 0,
        "source_technical_selection_backlog": backlog_path.as_posix(),
        "source_technical_selection_markdown": markdown_path.as_posix() if markdown_path is not None else None,
        "error_count": error_count,
        "warning_count": 0,
        "issues": issues,
    }


def main() -> None:
    args = parse_args()
    summary = validate_technical_selection_backlog(
        backlog_path=args.backlog,
        markdown_path=args.markdown,
        matrix_path=args.matrix,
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
