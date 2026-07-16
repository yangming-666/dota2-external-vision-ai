from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.export_dependency_install_plan import export_dependency_install_plan_from_matrix, install_command
from tools.export_dependency_matrix import export_dependency_matrix
from tools.export_technical_selection_backlog import export_technical_selection_backlog_from_matrix

ADOPTION_PLAN_FORMAT = "agent_technical_adoption_plan_v1"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Export per-agent technical adoption actions from dependency planning artifacts."
    )
    parser.add_argument("--matrix", type=Path, default=Path("dependency_matrix.json"))
    parser.add_argument("--open-source-stack", type=Path, default=Path("open_source_stack.json"))
    parser.add_argument("--dependency-decisions", type=Path, default=Path("dependency_decisions.json"))
    parser.add_argument("--agent", action="append", default=None, help="Agent id filter, e.g. A3. Can be repeated.")
    parser.add_argument("--out", type=Path, default=Path("docs/agent_technical_adoption_plan.json"))
    parser.add_argument("--markdown", type=Path, default=Path("docs/agent_technical_adoption_plan.md"))
    return parser.parse_args()


def load_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict):
        raise ValueError(f"{path} must contain a JSON object.")
    return data


def load_or_build_matrix(
    matrix_path: Path, open_source_stack_path: Path, dependency_decisions_path: Path
) -> tuple[dict[str, Any], str]:
    if matrix_path.exists():
        return load_json(matrix_path), matrix_path.as_posix()
    return export_dependency_matrix(open_source_stack_path, dependency_decisions_path), "generated"


def install_actions_by_subsystem(install_plan: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {
        str(entry.get("subsystem_id")): entry
        for entry in install_plan.get("entries", [])
        if isinstance(entry, dict) and isinstance(entry.get("subsystem_id"), str)
    }


def action_status(selection: dict[str, Any], install: dict[str, Any] | None) -> str:
    role = str(selection.get("recommended_first_role") or "")
    if role.endswith("_later") or "_later_" in role or role == "event_bus_later":
        return "deferred"
    install_action = str((install or {}).get("action") or "none")
    blocked_until = selection.get("blocked_until", [])
    has_project_blocker = isinstance(blocked_until, list) and bool(blocked_until)
    if install_action == "install_python_modules":
        return "install_then_verify_when_inputs_ready" if has_project_blocker else "install_then_verify"
    if install_action == "manual_dependency_mapping_required":
        return "map_dependency_before_adoption"
    if install_action == "satisfy_project_inputs":
        return "waiting_for_project_inputs"
    if install_action == "defer":
        return "deferred"
    if has_project_blocker:
        return "waiting_for_project_inputs"
    if selection.get("recommended_first_tool"):
        return "evaluate_candidate"
    return "none"


def first_candidate_install_command(selection: dict[str, Any]) -> str | None:
    candidates = selection.get("candidates", [])
    if not isinstance(candidates, list):
        return None
    for candidate in candidates:
        if not isinstance(candidate, dict):
            continue
        if candidate.get("tool") != selection.get("recommended_first_tool"):
            continue
        module = candidate.get("module")
        if candidate.get("kind") == "python_module" and isinstance(module, str) and candidate.get("available") is False:
            return install_command([module])
    return None


def verification_commands(agent_id: str, subsystem_id: str) -> list[str]:
    if agent_id == "A8":
        return [
            "python tools/check_code_quality.py --out code_quality.json",
            "python tools/run_agent_acceptance.py --agent A8 --execute",
        ]
    if agent_id == "A10":
        return [
            "python tools/export_ocr_predictions.py --allow-missing-engine",
            "python tools/evaluate_ocr_samples.py",
            "python tools/summarize_ocr_technical_eval.py",
        ]
    if agent_id == "A3":
        if subsystem_id == "tracking":
            return ["python -m pytest tests/test_detection_tracking.py tests/test_detector_adapters.py"]
        return [
            "python tools/export_detection_predictions.py --allow-missing-engine",
            "python tools/evaluate_detection_predictions.py",
            "python tools/summarize_detection_technical_eval.py",
        ]
    if agent_id == "A6":
        return ["python tools/evaluate_observations.py", "python tools/summarize_quality_gates.py"]
    if agent_id == "A4":
        return ["python -m pytest tests/test_policy_rules.py tests/test_strategy.py"]
    if agent_id == "A5":
        return ["python -m pytest tests/test_actions.py"]
    if agent_id == "A1":
        return [
            "python tools/check_recording_readiness.py --config config.local.json --out recording_readiness.json --debug-dir readiness_debug"
        ]
    if agent_id == "A2":
        return ["python tools/validate_detection_dataset.py", "python tools/export_coco_detection.py"]
    if agent_id == "A9":
        return ["python -m pytest tests/test_state_fusion.py"]
    return []


def adoption_action(selection: dict[str, Any], install: dict[str, Any] | None) -> dict[str, Any]:
    owner = str(selection.get("owner"))
    subsystem_id = str(selection.get("subsystem_id"))
    install = install or {}
    status = action_status(selection, install)
    command = (
        None
        if status in {"deferred", "waiting_for_project_inputs"}
        else first_candidate_install_command(selection) or install.get("command")
    )
    return {
        "owner": owner,
        "subsystem_id": subsystem_id,
        "state": selection.get("state"),
        "priority": selection.get("priority"),
        "status": status,
        "recommended_first_tool": selection.get("recommended_first_tool"),
        "recommended_first_role": selection.get("recommended_first_role"),
        "selection_reason": selection.get("selection_reason"),
        "install_action": install.get("action", "none"),
        "install_command": command,
        "blocked_until": selection.get("blocked_until", []),
        "verification": selection.get("verification", []),
        "verification_commands": verification_commands(owner, subsystem_id),
    }


def export_agent_technical_adoption_plan_from_artifacts(
    technical_selection_backlog: dict[str, Any],
    dependency_install_plan: dict[str, Any],
    *,
    source_technical_selection: str,
    source_dependency_install_plan: str,
    agent_ids: list[str] | None = None,
) -> dict[str, Any]:
    if technical_selection_backlog.get("format") != "technical_selection_backlog_v1":
        raise ValueError(f"{source_technical_selection} must be a technical_selection_backlog_v1 manifest.")
    if dependency_install_plan.get("format") != "dependency_install_plan_v1":
        raise ValueError(f"{source_dependency_install_plan} must be a dependency_install_plan_v1 manifest.")
    requested = set(agent_ids or [])
    selections = [entry for entry in technical_selection_backlog.get("entries", []) if isinstance(entry, dict)]
    known_agents = {str(entry.get("owner")) for entry in selections if isinstance(entry.get("owner"), str)}
    missing_agents = sorted(requested - known_agents)
    if missing_agents:
        raise ValueError(f"unknown agent id(s): {', '.join(missing_agents)}")

    install_by_subsystem = install_actions_by_subsystem(dependency_install_plan)
    actions = [
        adoption_action(selection, install_by_subsystem.get(str(selection.get("subsystem_id"))))
        for selection in selections
    ]
    if requested:
        actions = [action for action in actions if action["owner"] in requested]
    actions.sort(
        key=lambda item: (-int(item.get("priority") or 0), str(item.get("owner")), str(item.get("subsystem_id")))
    )
    owners = sorted({str(action["owner"]) for action in actions})
    status_values = sorted({str(action["status"]) for action in actions})
    return {
        "format": ADOPTION_PLAN_FORMAT,
        "valid": True,
        "source_technical_selection": source_technical_selection,
        "source_dependency_install_plan": source_dependency_install_plan,
        "agent_filter": sorted(requested),
        "agent_count": len(owners),
        "action_count": len(actions),
        "owner_counts": {owner: sum(1 for item in actions if item["owner"] == owner) for owner in owners},
        "status_counts": {status: sum(1 for item in actions if item["status"] == status) for status in status_values},
        "actions": actions,
    }


def export_agent_technical_adoption_plan(
    matrix_path: Path,
    open_source_stack_path: Path = Path("open_source_stack.json"),
    dependency_decisions_path: Path = Path("dependency_decisions.json"),
    agent_ids: list[str] | None = None,
) -> dict[str, Any]:
    matrix, matrix_source = load_or_build_matrix(matrix_path, open_source_stack_path, dependency_decisions_path)
    technical_selection = export_technical_selection_backlog_from_matrix(matrix, matrix_source)
    install_plan = export_dependency_install_plan_from_matrix(matrix, matrix_source)
    return export_agent_technical_adoption_plan_from_artifacts(
        technical_selection,
        install_plan,
        source_technical_selection="generated",
        source_dependency_install_plan="generated",
        agent_ids=agent_ids,
    )


def render_markdown(plan: dict[str, Any]) -> str:
    lines = [
        "# Agent Technical Adoption Plan",
        "",
        f"- Format: `{plan['format']}`",
        f"- Valid: `{str(plan.get('valid')).lower()}`",
        f"- Actions: {plan.get('action_count')}",
        "",
        "| Priority | Agent | Subsystem | Tool | Status | Install | Verification |",
        "| ---: | --- | --- | --- | --- | --- | --- |",
    ]
    for item in plan.get("actions", []):
        if not isinstance(item, dict):
            continue
        install = item.get("install_command") or item.get("install_action") or ""
        verification = item.get("verification", [])
        verification_text = (
            ", ".join(str(value) for value in verification[:3]) if isinstance(verification, list) else ""
        )
        lines.append(
            f"| {item.get('priority')} | {item.get('owner')} | {item.get('subsystem_id')} | "
            f"{item.get('recommended_first_tool') or ''} | {item.get('status')} | {install} | {verification_text} |"
        )
    lines.append("")
    return "\n".join(lines)


def main() -> None:
    args = parse_args()
    plan = export_agent_technical_adoption_plan(
        args.matrix,
        args.open_source_stack,
        args.dependency_decisions,
        args.agent,
    )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(plan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    args.markdown.parent.mkdir(parents=True, exist_ok=True)
    args.markdown.write_text(render_markdown(plan), encoding="utf-8")
    print(f"wrote {args.out}")
    print(f"wrote {args.markdown}")


if __name__ == "__main__":
    main()
