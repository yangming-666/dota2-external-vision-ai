from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.export_agent_status_report import export_agent_status_report, render_markdown

STATUS_REPORT_FORMAT = "agent_status_report_v1"
STATUS_REPORT_VALIDATION_FORMAT = "agent_status_report_validation_v1"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Validate agent_status_report_v1 against current agent artifacts.")
    parser.add_argument("--report", type=Path, default=Path("docs/agent_status_report.json"))
    parser.add_argument("--markdown", type=Path, default=Path("docs/agent_status_report.md"))
    parser.add_argument("--dispatch", type=Path, default=Path("docs/agent_dispatch.json"))
    parser.add_argument("--briefings", type=Path, default=Path("docs/agent_briefings/manifest.json"))
    parser.add_argument("--handoffs", type=Path, default=Path("docs/agent_handoffs/manifest.json"))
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


def validate_agent_status_report(
    *,
    report_path: Path,
    markdown_path: Path | None = Path("docs/agent_status_report.md"),
    dispatch_path: Path = Path("docs/agent_dispatch.json"),
    briefings_path: Path = Path("docs/agent_briefings/manifest.json"),
    handoffs_path: Path = Path("docs/agent_handoffs/manifest.json"),
) -> dict[str, Any]:
    issues: list[dict[str, Any]] = []
    if not report_path.exists():
        issues.append(issue("missing_agent_status_report", f"{report_path} does not exist."))
        actual: dict[str, Any] = {}
    else:
        actual = load_json(report_path)

    expected = export_agent_status_report(
        comparable_path(dispatch_path),
        comparable_path(briefings_path),
        comparable_path(handoffs_path),
    )
    if actual.get("format") != STATUS_REPORT_FORMAT:
        issues.append(issue("invalid_format", f"agent status report format must be {STATUS_REPORT_FORMAT}."))

    for field in (
        "source_dispatch",
        "source_briefings",
        "source_handoffs",
        "agent_count",
        "status_counts",
        "next_ready_agents",
        "dependency_install_action_counts",
        "agents",
    ):
        if actual.get(field) != expected.get(field):
            issues.append(
                issue(
                    f"status_report_{field}_mismatch",
                    f"agent status report {field} does not match current generated report.",
                    expected.get(field),
                    actual.get(field),
                )
            )

    if markdown_path is not None:
        if not markdown_path.exists():
            issues.append(issue("missing_agent_status_report_markdown", f"{markdown_path} does not exist."))
        elif markdown_path.read_text(encoding="utf-8") != render_markdown(expected):
            issues.append(issue("agent_status_report_markdown_mismatch", "agent status report markdown is stale."))

    error_count = len(issues)
    return {
        "format": STATUS_REPORT_VALIDATION_FORMAT,
        "valid": error_count == 0,
        "source_agent_status_report": report_path.as_posix(),
        "source_agent_status_report_markdown": markdown_path.as_posix() if markdown_path is not None else None,
        "error_count": error_count,
        "warning_count": 0,
        "issues": issues,
    }


def main() -> None:
    args = parse_args()
    summary = validate_agent_status_report(
        report_path=args.report,
        markdown_path=args.markdown,
        dispatch_path=args.dispatch,
        briefings_path=args.briefings,
        handoffs_path=args.handoffs,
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
