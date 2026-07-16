from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

VALIDATION_FORMAT = "tool_selection_scorecard_validation_v1"
REQUIRED_SCORE_KEYS = {"technical_fit", "availability", "project_timing", "risk_fit", "source_fit"}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Validate tool_selection_scorecard_v1 quality and ranking contracts.")
    parser.add_argument("--scorecard", type=Path, default=Path("docs/tool_selection_scorecard.json"))
    parser.add_argument("--out", type=Path, default=None)
    return parser.parse_args()


def load_json(path: Path) -> dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path} must contain a JSON object.")
    return data


def issue(
    severity: str,
    code: str,
    message: str,
    *,
    subsystem_id: str | None = None,
    tool: str | None = None,
) -> dict[str, Any]:
    result: dict[str, Any] = {"severity": severity, "code": code, "message": message}
    if subsystem_id is not None:
        result["subsystem_id"] = subsystem_id
    if tool is not None:
        result["tool"] = tool
    return result


def validate_candidate(candidate: dict[str, Any], subsystem_id: str) -> list[dict[str, Any]]:
    issues: list[dict[str, Any]] = []
    tool = candidate.get("tool") if isinstance(candidate.get("tool"), str) else None
    if tool is None:
        issues.append(
            issue("error", "candidate_missing_tool", "candidate must include a tool name", subsystem_id=subsystem_id)
        )
    for field in ("role", "why", "recommendation_status", "source"):
        if not isinstance(candidate.get(field), str) or not candidate.get(field):
            issues.append(
                issue(
                    "error",
                    "candidate_missing_field",
                    f"candidate must include non-empty {field}",
                    subsystem_id=subsystem_id,
                    tool=tool,
                )
            )
    verification = candidate.get("verification")
    if not isinstance(verification, list) or len([item for item in verification if isinstance(item, str) and item]) < 2:
        issues.append(
            issue(
                "error",
                "candidate_missing_verification",
                "candidate must include at least two verification criteria",
                subsystem_id=subsystem_id,
                tool=tool,
            )
        )
    scores = candidate.get("scores")
    if not isinstance(scores, dict):
        issues.append(
            issue(
                "error",
                "candidate_missing_scores",
                "candidate must include scores",
                subsystem_id=subsystem_id,
                tool=tool,
            )
        )
    else:
        missing = sorted(REQUIRED_SCORE_KEYS - {str(key) for key in scores})
        if missing:
            issues.append(
                issue(
                    "error",
                    "candidate_missing_score_keys",
                    f"candidate scores missing keys: {', '.join(missing)}",
                    subsystem_id=subsystem_id,
                    tool=tool,
                )
            )
        for key in REQUIRED_SCORE_KEYS:
            value = scores.get(key)
            if not isinstance(value, int) or value < 0 or value > 100:
                issues.append(
                    issue(
                        "error",
                        "candidate_score_out_of_range",
                        f"candidate score {key} must be an integer from 0 to 100",
                        subsystem_id=subsystem_id,
                        tool=tool,
                    )
                )
    final_score = candidate.get("final_score")
    if not isinstance(final_score, int) or final_score < 0 or final_score > 100:
        issues.append(
            issue(
                "error",
                "candidate_final_score_out_of_range",
                "candidate final_score must be an integer from 0 to 100",
                subsystem_id=subsystem_id,
                tool=tool,
            )
        )
    return issues


def validate_entry(entry: dict[str, Any]) -> list[dict[str, Any]]:
    issues: list[dict[str, Any]] = []
    subsystem_id = str(entry.get("subsystem_id") or "")
    candidates = entry.get("candidates")
    if not isinstance(candidates, list) or len(candidates) < 2:
        issues.append(
            issue(
                "error",
                "entry_needs_candidate_comparison",
                "each subsystem scorecard must compare at least two candidates",
                subsystem_id=subsystem_id,
            )
        )
        candidates = [] if not isinstance(candidates, list) else candidates
    for candidate in candidates:
        if isinstance(candidate, dict):
            issues.extend(validate_candidate(candidate, subsystem_id))
        else:
            issues.append(issue("error", "invalid_candidate", "candidate must be an object", subsystem_id=subsystem_id))
    selected_tool = entry.get("selected_tool")
    selected_score = entry.get("selected_score")
    if not isinstance(selected_tool, str) or not selected_tool:
        issues.append(
            issue("error", "entry_missing_selected_tool", "entry must include selected_tool", subsystem_id=subsystem_id)
        )
        return issues
    selected_candidates = [
        candidate for candidate in candidates if isinstance(candidate, dict) and candidate.get("tool") == selected_tool
    ]
    if not selected_candidates:
        issues.append(
            issue(
                "error",
                "selected_tool_missing_from_candidates",
                "selected_tool must exist in candidates",
                subsystem_id=subsystem_id,
                tool=selected_tool,
            )
        )
        return issues
    selected_candidate = selected_candidates[0]
    if selected_score != selected_candidate.get("final_score"):
        issues.append(
            issue(
                "error",
                "selected_score_mismatch",
                "selected_score must match the selected candidate final_score",
                subsystem_id=subsystem_id,
                tool=selected_tool,
            )
        )
    candidate_scores = [candidate.get("final_score") for candidate in candidates if isinstance(candidate, dict)]
    numeric_scores = [score for score in candidate_scores if isinstance(score, int)]
    if numeric_scores and selected_candidate.get("final_score") != max(numeric_scores):
        issues.append(
            issue(
                "error",
                "selected_tool_not_top_ranked",
                "selected_tool must be the highest-scored candidate",
                subsystem_id=subsystem_id,
                tool=selected_tool,
            )
        )
    return issues


def validate_tool_selection_scorecard(scorecard_path: Path) -> dict[str, Any]:
    scorecard = load_json(scorecard_path)
    issues: list[dict[str, Any]] = []
    if scorecard.get("format") != "tool_selection_scorecard_v1":
        issues.append(issue("error", "invalid_scorecard_format", "scorecard must be tool_selection_scorecard_v1"))
    if scorecard.get("valid") is not True:
        issues.append(issue("error", "scorecard_not_marked_valid", "scorecard.valid must be true"))
    entries = scorecard.get("entries")
    if not isinstance(entries, list):
        entries = []
        issues.append(issue("error", "invalid_entries", "scorecard entries must be a list"))
    for entry in entries:
        if isinstance(entry, dict):
            issues.extend(validate_entry(entry))
        else:
            issues.append(issue("error", "invalid_entry", "scorecard entry must be an object"))
    if isinstance(scorecard.get("subsystem_count"), int) and scorecard["subsystem_count"] != len(entries):
        issues.append(issue("error", "subsystem_count_mismatch", "subsystem_count must match entries length"))
    error_count = sum(1 for item in issues if item["severity"] == "error")
    warning_count = sum(1 for item in issues if item["severity"] == "warning")
    return {
        "format": VALIDATION_FORMAT,
        "valid": error_count == 0,
        "entry_count": len(entries),
        "error_count": error_count,
        "warning_count": warning_count,
        "issues": issues,
    }


def main() -> None:
    args = parse_args()
    summary = validate_tool_selection_scorecard(args.scorecard)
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
