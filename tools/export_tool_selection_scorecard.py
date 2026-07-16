from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.export_technical_selection_backlog import profile_for

SCORECARD_FORMAT = "tool_selection_scorecard_v1"

STATE_TIMING_SCORE = {
    "ready": 100,
    "blocked_by_project_inputs": 65,
    "blocked_by_missing_python_modules": 55,
    "deferred": 20,
}

RISK_SCORE = {
    "low": 90,
    "medium": 70,
    "high": 40,
}

SOURCE_SCORE = {
    "recommended": 100,
    "fallback": 40,
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Export ranked tool-fit scorecards for subsystem dependency choices.")
    parser.add_argument("--matrix", type=Path, default=Path("dependency_matrix.json"))
    parser.add_argument("--out", type=Path, default=Path("docs/tool_selection_scorecard.json"))
    parser.add_argument("--markdown", type=Path, default=Path("docs/tool_selection_scorecard.md"))
    return parser.parse_args()


def load_json(path: Path) -> dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path} must contain a JSON object.")
    return data


def availability_score(tool: dict[str, Any]) -> int:
    kind = tool.get("kind")
    available = tool.get("available")
    if available is True:
        return 100
    if kind in {"internal_or_stdlib", "external_service_or_format"}:
        return 85
    if kind == "unmapped":
        return 45
    if available is None:
        return 65
    return 35


def weighted_score(
    technical_fit: int,
    availability: int,
    timing: int,
    risk: int,
    source: int,
) -> int:
    return round(technical_fit * 0.35 + availability * 0.15 + timing * 0.20 + risk * 0.15 + source * 0.15)


def recommendation_status(entry: dict[str, Any], tool: dict[str, Any]) -> str:
    state = str(entry.get("state"))
    if state == "deferred":
        return "defer"
    if entry.get("blocked_until"):
        return "wait_for_project_inputs"
    if tool.get("available") is False:
        return "install_or_adapter_eval"
    if tool.get("source") == "fallback":
        return "fallback_candidate"
    return "adopt_or_keep"


def score_candidate(entry: dict[str, Any], tool: dict[str, Any], source: str, source_index: int) -> dict[str, Any]:
    profile = profile_for(str(tool.get("tool")))
    technical_fit = int(profile.get("priority", 50))
    availability = availability_score(tool)
    timing = STATE_TIMING_SCORE.get(str(entry.get("state")), 50)
    risk = RISK_SCORE.get(str(entry.get("risk_level")), 60)
    source_fit = SOURCE_SCORE[source]
    candidate = {
        "tool": tool.get("tool"),
        "source": source,
        "source_index": source_index,
        "kind": tool.get("kind"),
        "module": tool.get("module"),
        "available": tool.get("available"),
        "role": profile.get("role"),
        "why": profile.get("why"),
        "verification": profile.get("verification", []),
        "scores": {
            "technical_fit": technical_fit,
            "availability": availability,
            "project_timing": timing,
            "risk_fit": risk,
            "source_fit": source_fit,
        },
        "final_score": weighted_score(technical_fit, availability, timing, risk, source_fit),
    }
    candidate["recommendation_status"] = recommendation_status(entry, candidate)
    return candidate


def scorecard_entry(entry: dict[str, Any]) -> dict[str, Any]:
    candidates: list[dict[str, Any]] = []
    for source in ("recommended", "fallback"):
        for source_index, tool in enumerate(entry.get(source, [])):
            if isinstance(tool, dict):
                candidates.append(score_candidate(entry, tool, source, source_index))
    candidates.sort(
        key=lambda item: (
            -int(item["final_score"]),
            0 if item.get("source") == "recommended" else 1,
            int(item.get("source_index", 0)),
            str(item.get("tool")),
        )
    )
    selected = candidates[0] if candidates else None
    return {
        "subsystem_id": entry.get("subsystem_id"),
        "owner": entry.get("owner"),
        "name": entry.get("name"),
        "state": entry.get("state"),
        "phase": entry.get("phase"),
        "risk_level": entry.get("risk_level"),
        "blocked_until": entry.get("blocked_until", []),
        "selected_tool": selected.get("tool") if selected else None,
        "selected_score": selected.get("final_score") if selected else None,
        "selected_status": selected.get("recommendation_status") if selected else None,
        "candidates": candidates,
    }


def export_tool_selection_scorecard_from_matrix(matrix: dict[str, Any], source: str) -> dict[str, Any]:
    if matrix.get("format") != "dependency_capability_matrix_v1":
        raise ValueError(f"{source} must be a dependency_capability_matrix_v1 manifest.")
    entries = [scorecard_entry(entry) for entry in matrix.get("entries", []) if isinstance(entry, dict)]
    entries.sort(key=lambda item: (str(item.get("owner")), str(item.get("subsystem_id"))))
    return {
        "format": SCORECARD_FORMAT,
        "valid": True,
        "source_dependency_matrix": source,
        "subsystem_count": len(entries),
        "entries": entries,
    }


def export_tool_selection_scorecard(matrix_path: Path) -> dict[str, Any]:
    matrix = load_json(matrix_path)
    return export_tool_selection_scorecard_from_matrix(matrix, matrix_path.as_posix())


def render_markdown(summary: dict[str, Any]) -> str:
    lines = [
        "# Tool Selection Scorecard",
        "",
        f"- Format: `{summary['format']}`",
        f"- Subsystems: {summary.get('subsystem_count')}",
        "",
        "| Owner | Subsystem | Selected Tool | Score | Status | Top Alternatives |",
        "| --- | --- | --- | ---: | --- | --- |",
    ]
    for entry in summary.get("entries", []):
        if not isinstance(entry, dict):
            continue
        alternatives = [
            str(candidate.get("tool")) for candidate in entry.get("candidates", [])[1:4] if isinstance(candidate, dict)
        ]
        lines.append(
            f"| {entry.get('owner')} | {entry.get('subsystem_id')} | {entry.get('selected_tool') or ''} | "
            f"{entry.get('selected_score') or ''} | {entry.get('selected_status') or ''} | "
            f"{', '.join(alternatives)} |"
        )
    lines.append("")
    return "\n".join(lines)


def main() -> None:
    args = parse_args()
    summary = export_tool_selection_scorecard(args.matrix)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    args.markdown.parent.mkdir(parents=True, exist_ok=True)
    args.markdown.write_text(render_markdown(summary), encoding="utf-8")
    print(f"wrote {args.out}")
    print(f"wrote {args.markdown}")


if __name__ == "__main__":
    main()
