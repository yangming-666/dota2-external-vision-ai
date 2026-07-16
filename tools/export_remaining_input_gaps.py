from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

REMAINING_INPUT_GAPS_FORMAT = "remaining_input_gaps_v1"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Export the concrete remaining data/input gaps to close the project.")
    parser.add_argument("--project-input-plan", type=Path, default=Path("docs/project_input_plan.json"))
    parser.add_argument("--quality-gates", type=Path, default=Path("quality_gates.json"))
    parser.add_argument("--live-readiness-status", type=Path, default=Path("live_readiness_status.json"))
    parser.add_argument("--out", type=Path, default=Path("docs/remaining_input_gaps.json"))
    parser.add_argument("--markdown", type=Path, default=Path("docs/remaining_input_gaps.md"))
    return parser.parse_args()


def load_optional_json(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path} must contain a JSON object.")
    return data


def command_count(entry: dict[str, Any]) -> int:
    commands = entry.get("commands")
    return len([item for item in commands if isinstance(item, dict) and isinstance(item.get("command"), str)])


def first_command(entry: dict[str, Any]) -> str | None:
    commands = entry.get("commands")
    if not isinstance(commands, list):
        return None
    for item in commands:
        if isinstance(item, dict) and isinstance(item.get("command"), str):
            return str(item["command"])
    return None


def is_unblocked(entry: dict[str, Any], missing_ids: set[str]) -> bool:
    dependencies = entry.get("depends_on")
    if not isinstance(dependencies, list):
        return True
    return not any(isinstance(value, str) and value in missing_ids for value in dependencies)


def gap_from_input(entry: dict[str, Any], missing_ids: set[str], priority: int) -> dict[str, Any]:
    return {
        "id": entry.get("id"),
        "owner": entry.get("owner"),
        "title": entry.get("title"),
        "priority": priority,
        "live_required": entry.get("live_required") is True,
        "manual_required": entry.get("manual_required") is True,
        "depends_on": entry.get("depends_on") if isinstance(entry.get("depends_on"), list) else [],
        "unblocked": is_unblocked(entry, missing_ids),
        "missing_inputs": entry.get("missing_inputs") if isinstance(entry.get("missing_inputs"), list) else [],
        "needed_by": entry.get("needed_by") if isinstance(entry.get("needed_by"), list) else [],
        "command_count": command_count(entry),
        "first_command": first_command(entry),
    }


def export_remaining_input_gaps(
    *,
    project_input_plan_path: Path = Path("docs/project_input_plan.json"),
    quality_gates_path: Path = Path("quality_gates.json"),
    live_readiness_status_path: Path = Path("live_readiness_status.json"),
) -> dict[str, Any]:
    input_plan = load_optional_json(project_input_plan_path)
    quality_gates = load_optional_json(quality_gates_path)
    live_status = load_optional_json(live_readiness_status_path)
    inputs = input_plan.get("inputs") if isinstance(input_plan, dict) else []
    input_entries = [item for item in inputs if isinstance(item, dict) and isinstance(item.get("id"), str)]
    missing_ids = {str(item["id"]) for item in input_entries}
    gaps = [gap_from_input(entry, missing_ids, index) for index, entry in enumerate(input_entries, start=1)]
    unblocked = [gap for gap in gaps if gap.get("unblocked") is True]
    live_wait = live_status.get("wait_summary") if isinstance(live_status, dict) else None
    missing_quality_inputs = (
        quality_gates.get("missing_inputs")
        if isinstance(quality_gates, dict) and isinstance(quality_gates.get("missing_inputs"), list)
        else []
    )
    return {
        "format": REMAINING_INPUT_GAPS_FORMAT,
        "valid": True,
        "gap_count": len(gaps),
        "unblocked_gap_count": len(unblocked),
        "live_required_count": sum(1 for gap in gaps if gap.get("live_required") is True),
        "manual_required_count": sum(1 for gap in gaps if gap.get("manual_required") is True),
        "next_gap": unblocked[0] if unblocked else None,
        "live_wait_summary": live_wait if isinstance(live_wait, dict) else None,
        "quality_gate_status": quality_gates.get("status") if isinstance(quality_gates, dict) else None,
        "quality_gate_missing_inputs": missing_quality_inputs,
        "gaps": gaps,
        "sources": {
            "project_input_plan": project_input_plan_path.as_posix(),
            "quality_gates": quality_gates_path.as_posix(),
            "live_readiness_status": live_readiness_status_path.as_posix(),
        },
    }


def render_markdown(summary: dict[str, Any]) -> str:
    lines = [
        "# Remaining Input Gaps",
        "",
        f"- Format: `{summary['format']}`",
        f"- Gaps: {summary.get('gap_count')}",
        f"- Unblocked: {summary.get('unblocked_gap_count')}",
        f"- Live-required: {summary.get('live_required_count')}",
        f"- Manual-required: {summary.get('manual_required_count')}",
        "",
    ]
    wait = summary.get("live_wait_summary")
    if isinstance(wait, dict):
        lines.extend(
            [
                "## Live Wait",
                "",
                f"- Stage: `{wait.get('stage')}`",
                f"- Phase: `{wait.get('phase')}`",
                f"- Stability: `{wait.get('stability_progress')}`",
                f"- Action: `{wait.get('operator_next_action')}`",
                "",
            ]
        )
    lines.extend(
        [
            "| Priority | Owner | Gap | Unblocked | Live | Manual | Depends On | First Command |",
            "| ---: | --- | --- | --- | --- | --- | --- | --- |",
        ]
    )
    for gap in summary.get("gaps", []):
        if not isinstance(gap, dict):
            continue
        depends_on = ", ".join(str(value) for value in gap.get("depends_on", []) if isinstance(value, str))
        lines.append(
            f"| {gap.get('priority')} | {gap.get('owner')} | {gap.get('id')} | "
            f"{str(gap.get('unblocked')).lower()} | {str(gap.get('live_required')).lower()} | "
            f"{str(gap.get('manual_required')).lower()} | {depends_on} | {gap.get('first_command') or ''} |"
        )
    lines.append("")
    return "\n".join(lines)


def main() -> None:
    args = parse_args()
    summary = export_remaining_input_gaps(
        project_input_plan_path=args.project_input_plan,
        quality_gates_path=args.quality_gates,
        live_readiness_status_path=args.live_readiness_status,
    )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    args.markdown.parent.mkdir(parents=True, exist_ok=True)
    args.markdown.write_text(render_markdown(summary), encoding="utf-8")
    print(f"wrote {args.out}")
    print(f"wrote {args.markdown}")


if __name__ == "__main__":
    main()
