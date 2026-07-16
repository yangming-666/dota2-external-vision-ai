from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.export_agent_technical_adoption_plan import export_agent_technical_adoption_plan, load_json

NEXT_TECHNICAL_ACTION_FORMAT = "technical_adoption_next_action_v1"
ACTIONABLE_STATUSES = {"install_then_verify", "evaluate_candidate"}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Show the next non-live technical adoption action for an agent or project."
    )
    parser.add_argument("--plan", type=Path, default=Path("docs/agent_technical_adoption_plan.json"))
    parser.add_argument("--matrix", type=Path, default=Path("dependency_matrix.json"))
    parser.add_argument("--open-source-stack", type=Path, default=Path("open_source_stack.json"))
    parser.add_argument("--dependency-decisions", type=Path, default=Path("dependency_decisions.json"))
    parser.add_argument("--agent", action="append", default=None, help="Agent id filter, e.g. A8. Can be repeated.")
    parser.add_argument(
        "--include-blocked", action="store_true", help="Include actions waiting for project inputs as alternatives."
    )
    parser.add_argument("--out", type=Path, default=None)
    parser.add_argument("--markdown", action="store_true", help="Print a short human-readable summary.")
    return parser.parse_args()


def load_or_build_plan(
    plan_path: Path,
    matrix_path: Path,
    open_source_stack_path: Path,
    dependency_decisions_path: Path,
    agent_ids: list[str] | None = None,
) -> dict[str, Any]:
    if plan_path.exists():
        plan = load_json(plan_path)
        if plan.get("format") != "agent_technical_adoption_plan_v1":
            raise ValueError(f"{plan_path} must be an agent_technical_adoption_plan_v1 manifest.")
        return plan
    return export_agent_technical_adoption_plan(
        matrix_path, open_source_stack_path, dependency_decisions_path, agent_ids
    )


def filter_actions(plan: dict[str, Any], agent_ids: list[str] | None = None) -> list[dict[str, Any]]:
    requested = set(agent_ids or [])
    actions = [action for action in plan.get("actions", []) if isinstance(action, dict)]
    known_agents = {str(action.get("owner")) for action in actions if isinstance(action.get("owner"), str)}
    missing_agents = sorted(requested - known_agents)
    if missing_agents:
        raise ValueError(f"unknown agent id(s): {', '.join(missing_agents)}")
    if requested:
        actions = [action for action in actions if action.get("owner") in requested]
    return actions


def action_rank(action: dict[str, Any]) -> tuple[int, str, str]:
    return (int(action.get("priority") or 0), str(action.get("owner") or ""), str(action.get("subsystem_id") or ""))


def summarize_action(action: dict[str, Any] | None) -> dict[str, Any]:
    if action is None:
        return {"kind": "none", "reason": "No non-live technical adoption action is ready."}
    command = action.get("install_command")
    verification_commands = action.get("verification_commands", [])
    return {
        "kind": "technical_adoption",
        "owner": action.get("owner"),
        "subsystem_id": action.get("subsystem_id"),
        "tool": action.get("recommended_first_tool"),
        "status": action.get("status"),
        "install_command": command,
        "verification_commands": verification_commands if isinstance(verification_commands, list) else [],
        "verification": action.get("verification", []),
        "reason": action.get("selection_reason"),
    }


def next_technical_adoption_action(
    plan: dict[str, Any],
    *,
    agent_ids: list[str] | None = None,
    include_blocked: bool = False,
) -> dict[str, Any]:
    if plan.get("format") != "agent_technical_adoption_plan_v1":
        raise ValueError("plan must be an agent_technical_adoption_plan_v1 manifest.")
    actions = filter_actions(plan, agent_ids)
    ready = [action for action in actions if action.get("status") in ACTIONABLE_STATUSES]
    blocked = [action for action in actions if action.get("status") not in ACTIONABLE_STATUSES]
    ready.sort(key=action_rank, reverse=True)
    blocked.sort(key=action_rank, reverse=True)
    recommended = ready[0] if ready else None
    alternatives = ready[1:8] if recommended is not None else []
    if include_blocked:
        alternatives = (alternatives + blocked)[:8]
    return {
        "format": NEXT_TECHNICAL_ACTION_FORMAT,
        "valid": True,
        "source_plan": plan.get("format"),
        "agent_filter": sorted(set(agent_ids or [])),
        "ready_action_count": len(ready),
        "blocked_action_count": len(blocked),
        "recommended": summarize_action(recommended),
        "ready_alternatives": [summarize_action(action) for action in alternatives],
        "blocked": [summarize_action(action) for action in blocked[:8]],
    }


def render_markdown(summary: dict[str, Any]) -> str:
    recommended = summary.get("recommended", {})
    lines = [
        "# Next Technical Adoption Action",
        "",
        f"- Ready actions: {summary.get('ready_action_count')}",
        f"- Blocked actions: {summary.get('blocked_action_count')}",
        f"- Recommended: `{recommended.get('owner') or ''}:{recommended.get('subsystem_id') or recommended.get('kind')}`",
    ]
    command = recommended.get("install_command")
    if isinstance(command, str) and command:
        lines.extend(["", "```powershell", command, "```"])
    verification = recommended.get("verification_commands")
    if isinstance(verification, list) and verification:
        lines.extend(["", "Verification:", ""])
        lines.extend(f"- `{item}`" for item in verification if isinstance(item, str))
    reason = recommended.get("reason")
    if isinstance(reason, str) and reason:
        lines.extend(["", reason])
    return "\n".join(lines) + "\n"


def main() -> None:
    args = parse_args()
    plan = load_or_build_plan(args.plan, args.matrix, args.open_source_stack, args.dependency_decisions, args.agent)
    summary = next_technical_adoption_action(plan, agent_ids=args.agent, include_blocked=args.include_blocked)
    text = render_markdown(summary) if args.markdown else json.dumps(summary, ensure_ascii=False, indent=2) + "\n"
    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text, encoding="utf-8")
        print(f"wrote {args.out}")
    else:
        print(text, end="")


if __name__ == "__main__":
    main()
