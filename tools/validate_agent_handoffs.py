from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

REQUIRED_GLOBAL_SAFETY = {
    "no_process_memory_read",
    "no_packet_or_realtime_game_data",
    "no_dll_injection",
    "no_hooks",
    "no_anti_cheat_bypass",
    "no_network_match_automation",
    "dry_run_by_default",
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Validate agent_handoff_v1 bundle contents.")
    parser.add_argument("--manifest", type=Path, default=Path("docs/agent_handoffs/manifest.json"))
    parser.add_argument("--out", type=Path, default=None)
    return parser.parse_args()


def load_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict):
        raise ValueError(f"{path} must contain a JSON object.")
    return data


def issue(severity: str, code: str, message: str, agent_id: str | None = None) -> dict[str, Any]:
    result: dict[str, Any] = {"severity": severity, "code": code, "message": message}
    if agent_id is not None:
        result["agent_id"] = agent_id
    return result


def non_empty_string(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def non_empty_list(value: Any) -> bool:
    return isinstance(value, list) and bool(value)


def validate_dependency_install_actions(actions: Any, agent_id: str | None) -> list[dict[str, Any]]:
    issues: list[dict[str, Any]] = []
    if not isinstance(actions, list):
        return [
            issue(
                "error",
                "missing_dependency_install_actions",
                "briefing must include dependency_install_actions",
                agent_id,
            )
        ]
    for index, action in enumerate(actions):
        if not isinstance(action, dict):
            issues.append(
                issue(
                    "error",
                    "invalid_dependency_install_action",
                    f"dependency_install_actions[{index}] must be an object",
                    agent_id,
                )
            )
            continue
        action_kind = action.get("action")
        command = action.get("command")
        if not non_empty_string(action.get("subsystem_id")):
            issues.append(
                issue(
                    "error",
                    "dependency_install_action_without_subsystem",
                    "install action must include subsystem_id",
                    agent_id,
                )
            )
        if not non_empty_string(action_kind):
            issues.append(
                issue("error", "dependency_install_action_without_kind", "install action must include action", agent_id)
            )
            continue
        if action_kind == "install_python_modules":
            if not (isinstance(command, str) and command.startswith("pip install ")):
                issues.append(
                    issue(
                        "error",
                        "install_action_without_pip_command",
                        "install_python_modules action must include a pip install command",
                        agent_id,
                    )
                )
        elif action_kind in {"license_review", "satisfy_project_inputs", "defer", "none"}:
            if command not in (None, ""):
                issues.append(
                    issue(
                        "error",
                        "non_install_action_has_command",
                        f"{action_kind} action must not include an install command",
                        agent_id,
                    )
                )
        elif action_kind == "manual_dependency_mapping_required":
            if command not in (None, ""):
                issues.append(
                    issue(
                        "error",
                        "manual_mapping_action_has_command",
                        "manual mapping action must not include a command",
                        agent_id,
                    )
                )
        else:
            issues.append(
                issue(
                    "error",
                    "unknown_dependency_install_action",
                    f"unknown dependency install action: {action_kind}",
                    agent_id,
                )
            )
    return issues


def validate_tool_selection_decisions(decisions: Any, agent_id: str | None) -> list[dict[str, Any]]:
    issues: list[dict[str, Any]] = []
    if not isinstance(decisions, list):
        return [
            issue(
                "error",
                "missing_tool_selection_decisions",
                "briefing must include final tool_selection_decisions",
                agent_id,
            )
        ]
    for index, decision in enumerate(decisions):
        if not isinstance(decision, dict):
            issues.append(
                issue(
                    "error",
                    "invalid_tool_selection_decision",
                    f"tool_selection_decisions[{index}] must be an object",
                    agent_id,
                )
            )
            continue
        if not non_empty_string(decision.get("subsystem_id")):
            issues.append(
                issue(
                    "error",
                    "tool_decision_without_subsystem",
                    "tool selection decision must include subsystem_id",
                    agent_id,
                )
            )
        if not non_empty_string(decision.get("selected_tool")):
            issues.append(
                issue(
                    "error",
                    "tool_decision_without_selected_tool",
                    "tool selection decision must include selected_tool",
                    agent_id,
                )
            )
        if decision.get("license_influence") != "none_advisory_only":
            issues.append(
                issue(
                    "error",
                    "tool_decision_license_influence_not_advisory",
                    "tool selection decision license_influence must remain none_advisory_only",
                    agent_id,
                )
            )
        adoption_gate = decision.get("adoption_gate")
        if not isinstance(adoption_gate, dict) or not non_empty_string(adoption_gate.get("status")):
            issues.append(
                issue(
                    "error",
                    "tool_decision_missing_adoption_gate",
                    "tool selection decision must include adoption_gate.status",
                    agent_id,
                )
            )
        if not isinstance(decision.get("verification"), list):
            issues.append(
                issue(
                    "error",
                    "tool_decision_missing_verification",
                    "tool selection decision must include verification criteria",
                    agent_id,
                )
            )
        if not isinstance(decision.get("fallback_triggers"), list):
            issues.append(
                issue(
                    "error",
                    "tool_decision_missing_fallback_triggers",
                    "tool selection decision must include fallback_triggers",
                    agent_id,
                )
            )
    return issues


def resolve_handoff_path(manifest_path: Path, path_value: str) -> Path:
    path = Path(path_value)
    if path.is_absolute():
        return path
    return manifest_path.parent.parent.parent / path


def validate_handoff(path: Path, manifest_agent_id: str | None = None) -> list[dict[str, Any]]:
    handoff = load_json(path)
    agent = handoff.get("agent") if isinstance(handoff.get("agent"), dict) else {}
    agent_id = agent.get("id") if isinstance(agent.get("id"), str) else manifest_agent_id
    issues: list[dict[str, Any]] = []

    if handoff.get("format") != "agent_handoff_v1":
        issues.append(issue("error", "invalid_handoff_format", "handoff format must be agent_handoff_v1", agent_id))
    if not non_empty_string(agent_id):
        issues.append(issue("error", "missing_agent_id", "handoff agent.id must be a non-empty string", agent_id))
    if manifest_agent_id is not None and agent_id != manifest_agent_id:
        issues.append(
            issue("error", "agent_id_mismatch", "handoff agent.id does not match manifest entry", manifest_agent_id)
        )

    task_card = handoff.get("task_card")
    if not isinstance(task_card, dict) or not non_empty_string(task_card.get("markdown")):
        issues.append(issue("error", "missing_task_card_markdown", "handoff must include task_card.markdown", agent_id))

    briefing = handoff.get("briefing")
    if not isinstance(briefing, dict) or briefing.get("format") != "agent_briefing_v1":
        issues.append(issue("error", "missing_briefing", "handoff must include an agent_briefing_v1", agent_id))
    else:
        owned_paths = briefing.get("owned_paths")
        if not non_empty_list(owned_paths):
            issues.append(issue("error", "missing_owned_paths", "briefing must include owned_paths", agent_id))
        safety = set(item for item in briefing.get("global_safety_boundary", []) if isinstance(item, str))
        for missing in sorted(REQUIRED_GLOBAL_SAFETY - safety):
            issues.append(
                issue("error", "missing_global_safety", f"missing global safety boundary: {missing}", agent_id)
            )
        if not isinstance(briefing.get("dependency_capabilities"), list):
            issues.append(
                issue(
                    "error",
                    "missing_dependency_capabilities",
                    "briefing must include dependency_capabilities",
                    agent_id,
                )
            )
        if not isinstance(briefing.get("dependency_state_counts"), dict):
            issues.append(
                issue(
                    "error",
                    "missing_dependency_state_counts",
                    "briefing must include dependency_state_counts",
                    agent_id,
                )
            )
        if not isinstance(briefing.get("dependency_install_action_counts"), dict):
            issues.append(
                issue(
                    "error",
                    "missing_dependency_install_action_counts",
                    "briefing must include dependency_install_action_counts",
                    agent_id,
                )
            )
        if not isinstance(briefing.get("tool_selection_scorecards"), list):
            issues.append(
                issue(
                    "error",
                    "missing_tool_selection_scorecards",
                    "briefing must include tool_selection_scorecards",
                    agent_id,
                )
            )
        if not isinstance(briefing.get("agent_execution_units"), list):
            issues.append(
                issue(
                    "error",
                    "missing_agent_execution_units",
                    "briefing must include agent_execution_units",
                    agent_id,
                )
            )
        issues.extend(validate_dependency_install_actions(briefing.get("dependency_install_actions"), agent_id))
        issues.extend(validate_tool_selection_decisions(briefing.get("tool_selection_decisions"), agent_id))

    dispatch = handoff.get("dispatch")
    if not isinstance(dispatch, dict):
        issues.append(issue("error", "missing_dispatch", "handoff must include dispatch entry", agent_id))
    else:
        dispatch_status = dispatch.get("dispatch_status")
        if dispatch_status == "ready" and not non_empty_list(dispatch.get("ready_pipeline_steps")):
            issues.append(
                issue(
                    "error", "ready_without_pipeline_step", "ready handoff must include ready_pipeline_steps", agent_id
                )
            )
        acceptance = dispatch.get("acceptance") if isinstance(dispatch.get("acceptance"), dict) else {}
        if acceptance.get("safe_command_count", 0) != acceptance.get("command_count", 0):
            issues.append(
                issue("error", "unsafe_acceptance_command", "all handoff acceptance commands must be safe", agent_id)
            )

    dependency_decisions = handoff.get("dependency_decisions")
    if not non_empty_list(dependency_decisions):
        issues.append(
            issue("warning", "missing_dependency_decisions", "handoff has no related dependency decisions", agent_id)
        )

    next_action = handoff.get("recommended_next_action")
    if not isinstance(next_action, dict) or not non_empty_string(next_action.get("kind")):
        issues.append(issue("error", "missing_next_action", "handoff must include recommended_next_action", agent_id))
    elif next_action.get("kind") in {"pipeline_step", "acceptance"} and not non_empty_string(
        next_action.get("command")
    ):
        issues.append(
            issue("error", "next_action_without_command", "recommended action must include command", agent_id)
        )
    elif next_action.get("kind") == "pipeline_step" and next_action.get("id") == "check_recording_readiness":
        command = str(next_action.get("command") or "").replace("\\", "/")
        required_fragments = [
            "tools/run_live_readiness.py",
            "--launch-window",
            "--auto-configure-out",
            "--execute-recording",
            "--max-reconfigurations",
        ]
        if any(fragment not in command for fragment in required_fragments):
            issues.append(
                issue(
                    "error",
                    "handoff_readiness_missing_auto_configure",
                    "check_recording_readiness handoff action must use auto-configure + wait + recording command",
                    agent_id,
                )
            )

    checklist = handoff.get("handoff_checklist")
    if not non_empty_list(checklist):
        issues.append(issue("error", "missing_handoff_checklist", "handoff must include handoff_checklist", agent_id))
    elif not any(isinstance(item, str) and "memory reads" in item for item in checklist):
        issues.append(
            issue(
                "error", "missing_safety_checklist", "handoff checklist must mention memory-read prohibition", agent_id
            )
        )

    return issues


def validate_agent_handoffs(manifest_path: Path) -> dict[str, Any]:
    manifest = load_json(manifest_path)
    issues: list[dict[str, Any]] = []
    if manifest.get("format") != "agent_handoffs_manifest_v1":
        issues.append(issue("error", "invalid_manifest_format", "manifest format must be agent_handoffs_manifest_v1"))
    handoffs = manifest.get("handoffs")
    if not isinstance(handoffs, list):
        handoffs = []
        issues.append(issue("error", "invalid_handoffs", "manifest handoffs must be a list"))

    seen_ids: set[str] = set()
    for entry in handoffs:
        if not isinstance(entry, dict):
            issues.append(issue("error", "invalid_handoff_entry", "handoff manifest entry must be an object"))
            continue
        agent_id = entry.get("id") if isinstance(entry.get("id"), str) else None
        path_value = entry.get("path")
        if agent_id in seen_ids:
            issues.append(issue("error", "duplicate_handoff_id", f"duplicate handoff id: {agent_id}", agent_id))
        elif agent_id is not None:
            seen_ids.add(agent_id)
        if not isinstance(path_value, str) or not path_value:
            issues.append(issue("error", "missing_handoff_path", "handoff manifest entry must include path", agent_id))
            continue
        handoff_path = resolve_handoff_path(manifest_path, path_value)
        if not handoff_path.exists():
            issues.append(
                issue("error", "handoff_file_missing", f"handoff file does not exist: {path_value}", agent_id)
            )
            continue
        issues.extend(validate_handoff(handoff_path, agent_id))

    if isinstance(manifest.get("handoff_count"), int) and manifest["handoff_count"] != len(handoffs):
        issues.append(issue("error", "handoff_count_mismatch", "handoff_count does not match handoffs length"))

    error_count = sum(1 for item in issues if item["severity"] == "error")
    warning_count = sum(1 for item in issues if item["severity"] == "warning")
    return {
        "format": "agent_handoffs_validation_v1",
        "valid": error_count == 0,
        "handoff_count": len(handoffs),
        "error_count": error_count,
        "warning_count": warning_count,
        "issues": issues,
    }


def main() -> None:
    args = parse_args()
    summary = validate_agent_handoffs(args.manifest)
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
