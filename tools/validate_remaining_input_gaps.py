from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.export_remaining_input_gaps import REMAINING_INPUT_GAPS_FORMAT, export_remaining_input_gaps, render_markdown

VALIDATION_FORMAT = "remaining_input_gaps_validation_v1"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Validate remaining_input_gaps_v1.")
    parser.add_argument("--input", type=Path, default=Path("docs/remaining_input_gaps.json"))
    parser.add_argument("--markdown", type=Path, default=Path("docs/remaining_input_gaps.md"))
    parser.add_argument("--project-input-plan", type=Path, default=Path("docs/project_input_plan.json"))
    parser.add_argument("--quality-gates", type=Path, default=Path("quality_gates.json"))
    parser.add_argument("--live-readiness-status", type=Path, default=Path("live_readiness_status.json"))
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


def validate_remaining_input_gaps(
    *,
    input_path: Path = Path("docs/remaining_input_gaps.json"),
    markdown_path: Path = Path("docs/remaining_input_gaps.md"),
    project_input_plan_path: Path = Path("docs/project_input_plan.json"),
    quality_gates_path: Path = Path("quality_gates.json"),
    live_readiness_status_path: Path = Path("live_readiness_status.json"),
) -> dict[str, Any]:
    issues: list[dict[str, Any]] = []
    if not input_path.exists():
        issues.append(issue("missing_remaining_input_gaps", f"{input_path} does not exist."))
        actual: dict[str, Any] = {}
    else:
        actual = load_json(input_path)
    expected = export_remaining_input_gaps(
        project_input_plan_path=project_input_plan_path,
        quality_gates_path=quality_gates_path,
        live_readiness_status_path=live_readiness_status_path,
    )
    if actual.get("format") != REMAINING_INPUT_GAPS_FORMAT:
        issues.append(issue("invalid_format", f"format must be {REMAINING_INPUT_GAPS_FORMAT}."))
    for field in (
        "valid",
        "gap_count",
        "unblocked_gap_count",
        "live_required_count",
        "manual_required_count",
        "next_gap",
        "live_wait_summary",
        "quality_gate_status",
        "quality_gate_missing_inputs",
        "gaps",
        "sources",
    ):
        if actual.get(field) != expected.get(field):
            issues.append(
                issue(
                    f"remaining_input_gaps_{field}_mismatch",
                    f"remaining input gaps {field} does not match generated value.",
                    expected.get(field),
                    actual.get(field),
                )
            )
    expected_markdown = render_markdown(expected)
    if not markdown_path.exists():
        issues.append(issue("missing_remaining_input_gaps_markdown", f"{markdown_path} does not exist."))
    elif markdown_path.read_text(encoding="utf-8") != expected_markdown:
        issues.append(issue("remaining_input_gaps_markdown_mismatch", "remaining input gaps markdown is stale."))
    error_count = len(issues)
    return {
        "format": VALIDATION_FORMAT,
        "valid": error_count == 0,
        "source_remaining_input_gaps": input_path.as_posix(),
        "error_count": error_count,
        "warning_count": 0,
        "issues": issues,
    }


def main() -> None:
    args = parse_args()
    summary = validate_remaining_input_gaps(
        input_path=args.input,
        markdown_path=args.markdown,
        project_input_plan_path=args.project_input_plan,
        quality_gates_path=args.quality_gates,
        live_readiness_status_path=args.live_readiness_status,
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
