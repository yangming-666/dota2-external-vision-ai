from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Validate cross-file architecture contracts.")
    parser.add_argument("--work-packages", type=Path, default=Path("work_packages.json"))
    parser.add_argument("--open-source-stack", type=Path, default=Path("open_source_stack.json"))
    parser.add_argument("--task-cards", type=Path, default=Path("docs/agent_tasks/manifest.json"))
    parser.add_argument("--agent-briefings", type=Path, default=Path("docs/agent_briefings/manifest.json"))
    parser.add_argument("--agent-handoffs", type=Path, default=Path("docs/agent_handoffs/manifest.json"))
    parser.add_argument("--dependency-decisions", type=Path, default=Path("dependency_decisions.json"))
    parser.add_argument("--out", type=Path, default=None)
    return parser.parse_args()


def load_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict):
        raise ValueError(f"{path} must contain a JSON object.")
    return data


def issue(
    severity: str,
    code: str,
    message: str,
    *,
    package_id: str | None = None,
    subsystem_id: str | None = None,
) -> dict[str, Any]:
    result: dict[str, Any] = {"severity": severity, "code": code, "message": message}
    if package_id is not None:
        result["package_id"] = package_id
    if subsystem_id is not None:
        result["subsystem_id"] = subsystem_id
    return result


def string_ids(items: Any, field: str) -> set[str]:
    if not isinstance(items, list):
        return set()
    return {item[field] for item in items if isinstance(item, dict) and isinstance(item.get(field), str)}


def validate_architecture_contracts(
    work_packages_path: Path,
    open_source_stack_path: Path,
    task_cards_path: Path | None = None,
    agent_briefings_path: Path | None = None,
    agent_handoffs_path: Path | None = None,
    dependency_decisions_path: Path | None = None,
) -> dict[str, Any]:
    work_packages = load_json(work_packages_path)
    open_source_stack = load_json(open_source_stack_path)
    task_cards = load_json(task_cards_path) if task_cards_path is not None and task_cards_path.exists() else None
    agent_briefings = (
        load_json(agent_briefings_path) if agent_briefings_path is not None and agent_briefings_path.exists() else None
    )
    agent_handoffs = (
        load_json(agent_handoffs_path) if agent_handoffs_path is not None and agent_handoffs_path.exists() else None
    )
    dependency_decisions = (
        load_json(dependency_decisions_path)
        if dependency_decisions_path is not None and dependency_decisions_path.exists()
        else None
    )

    issues: list[dict[str, Any]] = []

    if work_packages.get("format") != "agent_work_packages_v1":
        issues.append(
            issue("error", "invalid_work_package_format", "work package format must be agent_work_packages_v1")
        )
    if open_source_stack.get("format") != "open_source_stack_v1":
        issues.append(
            issue("error", "invalid_open_source_format", "open source stack format must be open_source_stack_v1")
        )
    if task_cards_path is not None and task_cards is None:
        issues.append(
            issue("warning", "missing_task_cards_manifest", f"task card manifest not found: {task_cards_path}")
        )
    elif task_cards is not None and task_cards.get("format") != "agent_task_cards_v1":
        issues.append(
            issue("error", "invalid_task_cards_format", "task card manifest format must be agent_task_cards_v1")
        )
    if agent_briefings_path is not None and agent_briefings is None:
        issues.append(
            issue(
                "warning",
                "missing_agent_briefings_manifest",
                f"agent briefings manifest not found: {agent_briefings_path}",
            )
        )
    elif agent_briefings is not None and agent_briefings.get("format") != "agent_briefings_manifest_v1":
        issues.append(
            issue(
                "error",
                "invalid_agent_briefings_format",
                "agent briefings manifest format must be agent_briefings_manifest_v1",
            )
        )
    if agent_handoffs_path is not None and agent_handoffs is None:
        issues.append(
            issue(
                "warning",
                "missing_agent_handoffs_manifest",
                f"agent handoffs manifest not found: {agent_handoffs_path}",
            )
        )
    elif agent_handoffs is not None and agent_handoffs.get("format") != "agent_handoffs_manifest_v1":
        issues.append(
            issue(
                "error",
                "invalid_agent_handoffs_format",
                "agent handoffs manifest format must be agent_handoffs_manifest_v1",
            )
        )
    if dependency_decisions_path is not None and dependency_decisions is None:
        issues.append(
            issue(
                "warning",
                "missing_dependency_decisions",
                f"dependency decisions manifest not found: {dependency_decisions_path}",
            )
        )
    elif dependency_decisions is not None and dependency_decisions.get("format") != "dependency_decisions_v1":
        issues.append(
            issue(
                "error",
                "invalid_dependency_decisions_format",
                "dependency decisions format must be dependency_decisions_v1",
            )
        )

    packages = work_packages.get("packages")
    if not isinstance(packages, list):
        packages = []
        issues.append(issue("error", "invalid_packages", "work package packages must be a list"))
    subsystems = open_source_stack.get("subsystems")
    if not isinstance(subsystems, list):
        subsystems = []
        issues.append(issue("error", "invalid_subsystems", "open source stack subsystems must be a list"))
    cards = task_cards.get("cards") if isinstance(task_cards, dict) else []
    if task_cards is not None and not isinstance(cards, list):
        cards = []
        issues.append(issue("error", "invalid_cards", "task card manifest cards must be a list"))
    briefings = agent_briefings.get("briefings") if isinstance(agent_briefings, dict) else []
    if agent_briefings is not None and not isinstance(briefings, list):
        briefings = []
        issues.append(issue("error", "invalid_briefings", "agent briefings manifest briefings must be a list"))
    handoffs = agent_handoffs.get("handoffs") if isinstance(agent_handoffs, dict) else []
    if agent_handoffs is not None and not isinstance(handoffs, list):
        handoffs = []
        issues.append(issue("error", "invalid_handoffs", "agent handoffs manifest handoffs must be a list"))
    decisions = dependency_decisions.get("decisions") if isinstance(dependency_decisions, dict) else []
    if dependency_decisions is not None and not isinstance(decisions, list):
        decisions = []
        issues.append(
            issue("error", "invalid_dependency_decisions", "dependency decisions must contain a decisions list")
        )

    package_ids = string_ids(packages, "id")
    subsystem_ids = string_ids(subsystems, "id")
    card_ids = string_ids(cards, "id")
    briefing_ids = string_ids(briefings, "id")
    handoff_ids = string_ids(handoffs, "id")
    decision_subsystem_ids = string_ids(decisions, "subsystem_id")
    subsystem_owners = {
        item["owner"] for item in subsystems if isinstance(item, dict) and isinstance(item.get("owner"), str)
    }

    for subsystem in subsystems:
        if not isinstance(subsystem, dict):
            continue
        owner = subsystem.get("owner")
        subsystem_id = subsystem.get("id") if isinstance(subsystem.get("id"), str) else None
        if isinstance(owner, str) and owner not in package_ids:
            issues.append(
                issue(
                    "error",
                    "unknown_subsystem_owner",
                    f"subsystem owner does not match any work package: {owner}",
                    package_id=owner,
                    subsystem_id=subsystem_id,
                )
            )

    for package in packages:
        if not isinstance(package, dict) or not isinstance(package.get("id"), str):
            continue
        package_id = package["id"]
        if package_id not in subsystem_owners:
            issues.append(
                issue(
                    "warning",
                    "package_without_subsystem_owner",
                    "work package is not the owner of any open-source subsystem",
                    package_id=package_id,
                )
            )
        stack = package.get("open_source_stack")
        if not isinstance(stack, list) or not stack:
            issues.append(
                issue(
                    "error",
                    "package_without_open_source_stack",
                    "work package must list an open-source stack",
                    package_id=package_id,
                )
            )

    if task_cards is not None:
        for package_id in sorted(package_ids - card_ids):
            issues.append(
                issue("error", "missing_task_card", "work package has no generated task card", package_id=package_id)
            )
        for card_id in sorted(card_ids - package_ids):
            issues.append(
                issue("error", "unknown_task_card", "task card id does not match any work package", package_id=card_id)
            )
        if isinstance(task_cards.get("card_count"), int) and task_cards["card_count"] != len(cards):
            issues.append(issue("error", "card_count_mismatch", "task card count does not match cards list length"))

    if agent_briefings is not None:
        for field in (
            "source_dependency_matrix",
            "source_dependency_install_plan",
            "source_tool_selection_scorecard",
            "source_tool_selection_decisions",
            "source_project_input_plan",
        ):
            if not isinstance(agent_briefings.get(field), str) or not agent_briefings.get(field):
                issues.append(
                    issue(
                        "error",
                        "agent_briefings_missing_dependency_source",
                        f"agent briefings manifest must include {field}",
                    )
                )
        for package_id in sorted(package_ids - briefing_ids):
            issues.append(
                issue(
                    "error",
                    "missing_agent_briefing",
                    "work package has no generated agent briefing",
                    package_id=package_id,
                )
            )
        for briefing_id in sorted(briefing_ids - package_ids):
            issues.append(
                issue(
                    "error",
                    "unknown_agent_briefing",
                    "agent briefing id does not match any work package",
                    package_id=briefing_id,
                )
            )
        for briefing in briefings:
            if not isinstance(briefing, dict):
                continue
            briefing_id = briefing.get("id") if isinstance(briefing.get("id"), str) else None
            if not isinstance(briefing.get("dependency_capability_count"), int):
                issues.append(
                    issue(
                        "error",
                        "agent_briefing_missing_dependency_capability_count",
                        "agent briefing manifest entry must include dependency_capability_count",
                        package_id=briefing_id,
                    )
                )
            if not isinstance(briefing.get("dependency_install_action_count"), int):
                issues.append(
                    issue(
                        "error",
                        "agent_briefing_missing_dependency_install_action_count",
                        "agent briefing manifest entry must include dependency_install_action_count",
                        package_id=briefing_id,
                    )
                )
            if not isinstance(briefing.get("tool_selection_scorecard_count"), int):
                issues.append(
                    issue(
                        "error",
                        "agent_briefing_missing_tool_selection_scorecard_count",
                        "agent briefing manifest entry must include tool_selection_scorecard_count",
                        package_id=briefing_id,
                    )
                )
            if not isinstance(briefing.get("tool_selection_decision_count"), int):
                issues.append(
                    issue(
                        "error",
                        "agent_briefing_missing_tool_selection_decision_count",
                        "agent briefing manifest entry must include tool_selection_decision_count",
                        package_id=briefing_id,
                    )
                )
            if not isinstance(briefing.get("agent_execution_unit_count"), int):
                issues.append(
                    issue(
                        "error",
                        "agent_briefing_missing_execution_unit_count",
                        "agent briefing manifest entry must include agent_execution_unit_count",
                        package_id=briefing_id,
                    )
                )
        if isinstance(agent_briefings.get("briefing_count"), int) and agent_briefings["briefing_count"] != len(
            briefings
        ):
            issues.append(
                issue("error", "briefing_count_mismatch", "agent briefing count does not match briefings list length")
            )

    if agent_handoffs is not None:
        for package_id in sorted(package_ids - handoff_ids):
            issues.append(
                issue(
                    "error",
                    "missing_agent_handoff",
                    "work package has no generated agent handoff",
                    package_id=package_id,
                )
            )
        for handoff_id in sorted(handoff_ids - package_ids):
            issues.append(
                issue(
                    "error",
                    "unknown_agent_handoff",
                    "agent handoff id does not match any work package",
                    package_id=handoff_id,
                )
            )
        if isinstance(agent_handoffs.get("handoff_count"), int) and agent_handoffs["handoff_count"] != len(handoffs):
            issues.append(
                issue("error", "handoff_count_mismatch", "agent handoff count does not match handoffs list length")
            )

    if dependency_decisions is not None:
        for subsystem_id in sorted(subsystem_ids - decision_subsystem_ids):
            issues.append(
                issue(
                    "error",
                    "missing_dependency_decision",
                    "open-source subsystem has no dependency decision",
                    subsystem_id=subsystem_id,
                )
            )
        for decision_id in sorted(decision_subsystem_ids - subsystem_ids):
            if not decision_id.endswith("_fallback"):
                issues.append(
                    issue(
                        "error",
                        "unknown_dependency_decision",
                        "dependency decision subsystem_id must match an open-source subsystem or be an explicit *_fallback decision",
                        subsystem_id=decision_id,
                    )
                )

    global_safety = work_packages.get("safety_boundary")
    policy = open_source_stack.get("policy")
    stack_safety = policy.get("safety_boundary") if isinstance(policy, dict) else None
    if isinstance(global_safety, list) and isinstance(stack_safety, list):
        global_safety_set = {item for item in global_safety if isinstance(item, str)}
        stack_safety_text = "\n".join(item for item in stack_safety if isinstance(item, str))
        for required in ("no_process_memory_read", "no_anti_cheat_bypass", "no_network_match_automation"):
            if required in global_safety_set and required not in stack_safety_text:
                issues.append(
                    issue(
                        "error",
                        "safety_boundary_not_mirrored",
                        f"open source policy must mirror safety boundary: {required}",
                    )
                )

    error_count = sum(1 for item in issues if item["severity"] == "error")
    warning_count = sum(1 for item in issues if item["severity"] == "warning")
    return {
        "format": "architecture_contracts_validation_v1",
        "valid": error_count == 0,
        "work_package_count": len(package_ids),
        "open_source_subsystem_count": len(subsystem_ids),
        "task_card_count": len(card_ids) if task_cards is not None else None,
        "agent_briefing_count": len(briefing_ids) if agent_briefings is not None else None,
        "agent_handoff_count": len(handoff_ids) if agent_handoffs is not None else None,
        "dependency_decision_count": len(decision_subsystem_ids) if dependency_decisions is not None else None,
        "error_count": error_count,
        "warning_count": warning_count,
        "issues": issues,
    }


def main() -> None:
    args = parse_args()
    summary = validate_architecture_contracts(
        args.work_packages,
        args.open_source_stack,
        args.task_cards,
        args.agent_briefings,
        args.agent_handoffs,
        args.dependency_decisions,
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
