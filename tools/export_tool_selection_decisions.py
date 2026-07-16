from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

DECISIONS_FORMAT = "tool_selection_decisions_v1"
TECHNICAL_BASIS = ["technical_fit", "availability", "project_timing", "risk_fit", "source_fit"]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Export agent-ready tool selection decisions from the scorecard.")
    parser.add_argument("--scorecard", type=Path, default=Path("docs/tool_selection_scorecard.json"))
    parser.add_argument("--out", type=Path, default=Path("docs/tool_selection_decisions.json"))
    parser.add_argument("--markdown", type=Path, default=Path("docs/tool_selection_decisions.md"))
    return parser.parse_args()


def load_json(path: Path) -> dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path} must contain a JSON object.")
    return data


def top_alternatives(candidates: list[dict[str, Any]]) -> list[dict[str, Any]]:
    alternatives: list[dict[str, Any]] = []
    for candidate in candidates[1:4]:
        alternatives.append(
            {
                "tool": candidate.get("tool"),
                "score": candidate.get("final_score"),
                "role": candidate.get("role"),
                "status": candidate.get("recommendation_status"),
            }
        )
    return alternatives


def adoption_gate(entry: dict[str, Any], selected: dict[str, Any]) -> dict[str, Any]:
    status = str(selected.get("recommendation_status"))
    blocked_until = [str(item) for item in entry.get("blocked_until", []) if isinstance(item, str)]
    if status == "adopt_or_keep":
        return {"status": status, "ready_to_use": True, "required_before_runtime": []}
    if status == "fallback_candidate":
        return {"status": status, "ready_to_use": False, "required_before_runtime": ["primary tool underperforms"]}
    if status == "install_or_adapter_eval":
        return {"status": status, "ready_to_use": False, "required_before_runtime": ["install optional adapter"]}
    if status == "defer":
        return {"status": status, "ready_to_use": False, "required_before_runtime": blocked_until}
    return {"status": status, "ready_to_use": False, "required_before_runtime": blocked_until}


def fallback_triggers(entry: dict[str, Any], alternatives: list[dict[str, Any]]) -> list[str]:
    if not alternatives:
        return []
    triggers = ["selected tool fails verification criteria"]
    state = str(entry.get("state"))
    if state == "blocked_by_project_inputs":
        triggers.append("project inputs expose accuracy or latency limits")
    if entry.get("risk_level") in {"medium", "high"}:
        triggers.append("risk review finds adapter complexity too high")
    return triggers


def decision_entry(entry: dict[str, Any]) -> dict[str, Any]:
    candidates = [item for item in entry.get("candidates", []) if isinstance(item, dict)]
    selected = candidates[0] if candidates else {}
    alternatives = top_alternatives(candidates)
    selected_score = selected.get("final_score")
    runner_up_score = alternatives[0].get("score") if alternatives else None
    score_margin = selected_score - runner_up_score if isinstance(selected_score, int) and isinstance(runner_up_score, int) else None
    return {
        "subsystem_id": entry.get("subsystem_id"),
        "owner": entry.get("owner"),
        "selected_tool": selected.get("tool"),
        "selected_role": selected.get("role"),
        "selected_score": selected_score,
        "runner_up_score": runner_up_score,
        "score_margin": score_margin,
        "decision_basis": TECHNICAL_BASIS,
        "license_influence": "none_advisory_only",
        "why_selected": selected.get("why"),
        "adoption_gate": adoption_gate(entry, selected),
        "verification": selected.get("verification", []),
        "top_alternatives": alternatives,
        "fallback_triggers": fallback_triggers(entry, alternatives),
    }


def export_tool_selection_decisions_from_scorecard(scorecard: dict[str, Any], source: str) -> dict[str, Any]:
    if scorecard.get("format") != "tool_selection_scorecard_v1":
        raise ValueError(f"{source} must be a tool_selection_scorecard_v1 manifest.")
    entries = [decision_entry(entry) for entry in scorecard.get("entries", []) if isinstance(entry, dict)]
    return {
        "format": DECISIONS_FORMAT,
        "valid": True,
        "source_tool_selection_scorecard": source,
        "decision_count": len(entries),
        "policy": {
            "license_metadata_advisory_only": True,
            "score_dimensions": TECHNICAL_BASIS,
            "selected_candidate_must_be_top_ranked": True,
        },
        "entries": entries,
    }


def export_tool_selection_decisions(scorecard_path: Path) -> dict[str, Any]:
    return export_tool_selection_decisions_from_scorecard(load_json(scorecard_path), scorecard_path.as_posix())


def render_markdown(summary: dict[str, Any]) -> str:
    lines = [
        "# Tool Selection Decisions",
        "",
        f"- Format: `{summary['format']}`",
        f"- Decisions: {summary.get('decision_count')}",
        f"- License influence: `none_advisory_only`",
        "",
        "| Owner | Subsystem | Selected Tool | Score | Margin | Gate | Top Alternatives |",
        "| --- | --- | --- | ---: | ---: | --- | --- |",
    ]
    for entry in summary.get("entries", []):
        if not isinstance(entry, dict):
            continue
        gate = entry.get("adoption_gate", {})
        alternatives = ", ".join(
            str(item.get("tool")) for item in entry.get("top_alternatives", []) if isinstance(item, dict)
        )
        lines.append(
            f"| {entry.get('owner')} | {entry.get('subsystem_id')} | {entry.get('selected_tool')} | "
            f"{entry.get('selected_score')} | {entry.get('score_margin') if entry.get('score_margin') is not None else ''} | "
            f"{gate.get('status') if isinstance(gate, dict) else ''} | {alternatives} |"
        )
    lines.append("")
    return "\n".join(lines)


def main() -> None:
    args = parse_args()
    summary = export_tool_selection_decisions(args.scorecard)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    args.markdown.parent.mkdir(parents=True, exist_ok=True)
    args.markdown.write_text(render_markdown(summary), encoding="utf-8")
    print(f"wrote {args.out}")
    print(f"wrote {args.markdown}")


if __name__ == "__main__":
    main()
