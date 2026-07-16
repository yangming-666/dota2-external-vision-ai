from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.export_agent_runbook import load_json
from tools.export_project_input_plan import wait_for_recording_readiness_command
from tools.next_project_action import LIVE_READINESS_PROBE_COMMAND, LIVE_READINESS_QUEUE_COMMAND

AUDIT_FORMAT = "goal_completion_audit_v1"
REQUIRED_CONTRACT_CHECKS = {
    "open_source_stack",
    "detection_annotation_input_prep",
    "ocr_annotation_input_prep",
    "dependency_decisions",
    "dependency_install_plan",
    "work_packages",
    "agent_briefings",
    "agent_dispatch",
    "agent_handoffs",
    "agent_status_report",
    "agent_runbook",
    "agent_backlog",
    "agent_execution_queue",
    "agent_acceptance_run",
    "project_progress_audit",
    "project_input_prepare",
    "project_input_plan",
    "remaining_input_gaps",
    "project_next_action",
    "quality_gates",
    "project_entrypoints",
    "tool_selection_scorecard",
    "agent_tool_coverage",
    "license_review_backlog",
    "live_readiness_probe_run",
    "live_readiness_run",
    "live_readiness_status",
    "technical_selection_backlog",
    "subsystem_tool_coverage",
    "dependency_decision_tool_coverage",
    "technical_adoption_alignment",
    "architecture_contracts",
    "agent_acceptance_safety",
    "tool_selection_decisions",
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Audit progress against the high-level multi-agent project goal.")
    parser.add_argument("--architecture-map", type=Path, default=Path("docs/architecture_execution_map.json"))
    parser.add_argument("--tool-scorecard", type=Path, default=Path("docs/tool_selection_scorecard.json"))
    parser.add_argument("--work-packages", type=Path, default=Path("work_packages.json"))
    parser.add_argument("--execution-queue", type=Path, default=Path("docs/agent_execution_queue.json"))
    parser.add_argument("--project-input-plan", type=Path, default=Path("docs/project_input_plan.json"))
    parser.add_argument("--project-contracts", type=Path, default=Path("project_contracts_validation.json"))
    parser.add_argument("--out", type=Path, default=Path("docs/goal_completion_audit.json"))
    parser.add_argument("--markdown", type=Path, default=Path("docs/goal_completion_audit.md"))
    return parser.parse_args()


def status(proven: bool, incomplete: bool = False) -> str:
    if proven:
        return "proven"
    if incomplete:
        return "incomplete"
    return "missing_or_weak_evidence"


def requirement(
    requirement_id: str,
    title: str,
    result: str,
    evidence: list[str],
    gaps: list[str] | None = None,
    next_actions: list[str] | None = None,
) -> dict[str, Any]:
    return {
        "id": requirement_id,
        "title": title,
        "status": result,
        "evidence": evidence,
        "gaps": gaps or [],
        "next_actions": next_actions or [],
    }


def package_count(work_packages: dict[str, Any]) -> int:
    packages = work_packages.get("packages")
    return len([item for item in packages if isinstance(item, dict)]) if isinstance(packages, list) else 0


def safety_boundary_proven(work_packages: dict[str, Any]) -> bool:
    boundary = work_packages.get("safety_boundary")
    required = {
        "no_process_memory_read",
        "no_packet_or_realtime_game_data",
        "no_dll_injection",
        "no_hooks",
        "no_anti_cheat_bypass",
        "dry_run_by_default",
    }
    return isinstance(boundary, list) and required <= {str(item) for item in boundary}


def missing_inputs(plan: dict[str, Any]) -> list[str]:
    missing: list[str] = []
    for item in plan.get("inputs", []):
        if not isinstance(item, dict):
            continue
        for value in item.get("missing_inputs", []):
            if isinstance(value, str):
                missing.append(value)
    return sorted(set(missing))


def group_has_agents(execution_queue: dict[str, Any], group_id: str) -> bool:
    for group in execution_queue.get("parallel_groups", []):
        if isinstance(group, dict) and group.get("id") == group_id:
            agents = group.get("agents")
            return isinstance(agents, list) and bool(agents)
    return False


def contract_check(project_contracts: dict[str, Any], name: str) -> dict[str, Any]:
    checks = project_contracts.get("checks")
    if not isinstance(checks, list):
        return {}
    for check in checks:
        if isinstance(check, dict) and check.get("name") == name:
            return check
    return {}


def valid_contract_check_names(project_contracts: dict[str, Any]) -> set[str]:
    checks = project_contracts.get("checks")
    if not isinstance(checks, list):
        return set()
    return {
        str(check["name"])
        for check in checks
        if isinstance(check, dict) and isinstance(check.get("name"), str) and check.get("valid") is True
    }


def export_goal_completion_audit(
    *,
    architecture_map_path: Path,
    tool_scorecard_path: Path,
    work_packages_path: Path,
    execution_queue_path: Path,
    project_input_plan_path: Path,
    project_contracts_path: Path,
) -> dict[str, Any]:
    architecture_map = load_json(architecture_map_path)
    tool_scorecard = load_json(tool_scorecard_path)
    work_packages = load_json(work_packages_path)
    execution_queue = load_json(execution_queue_path)
    project_input_plan = load_json(project_input_plan_path)
    project_contracts = load_json(project_contracts_path)

    return export_goal_completion_audit_from_artifacts(
        architecture_map=architecture_map,
        tool_scorecard=tool_scorecard,
        work_packages=work_packages,
        execution_queue=execution_queue,
        project_input_plan=project_input_plan,
        project_contracts=project_contracts,
        source_architecture_map=architecture_map_path.as_posix(),
        source_tool_scorecard=tool_scorecard_path.as_posix(),
        source_work_packages=work_packages_path.as_posix(),
        source_execution_queue=execution_queue_path.as_posix(),
        source_project_input_plan=project_input_plan_path.as_posix(),
        source_project_contracts=project_contracts_path.as_posix(),
    )


def export_goal_completion_audit_from_artifacts(
    *,
    architecture_map: dict[str, Any],
    tool_scorecard: dict[str, Any],
    work_packages: dict[str, Any],
    execution_queue: dict[str, Any],
    project_input_plan: dict[str, Any],
    project_contracts: dict[str, Any],
    source_architecture_map: str,
    source_tool_scorecard: str,
    source_work_packages: str,
    source_execution_queue: str,
    source_project_input_plan: str,
    source_project_contracts: str,
) -> dict[str, Any]:
    subsystem_count = int(architecture_map.get("subsystem_count", 0))
    agent_count = package_count(work_packages)
    scorecard_count = int(tool_scorecard.get("subsystem_count", 0))
    tool_selection_contract = contract_check(project_contracts, "tool_selection_scorecard")
    tool_selection_decisions_contract = contract_check(project_contracts, "tool_selection_decisions")
    open_source_contract = contract_check(project_contracts, "open_source_stack")
    dependency_decisions_contract = contract_check(project_contracts, "dependency_decisions")
    subsystem_tool_coverage_contract = contract_check(project_contracts, "subsystem_tool_coverage")
    dependency_decision_tool_coverage_contract = contract_check(
        project_contracts,
        "dependency_decision_tool_coverage",
    )
    work_packages_contract = contract_check(project_contracts, "work_packages")
    briefings_contract = contract_check(project_contracts, "agent_briefings")
    dispatch_contract = contract_check(project_contracts, "agent_dispatch")
    handoffs_contract = contract_check(project_contracts, "agent_handoffs")
    runbook_contract = contract_check(project_contracts, "agent_runbook")
    architecture_contract = contract_check(project_contracts, "architecture_contracts")
    execution_queue_contract = contract_check(project_contracts, "agent_execution_queue")
    acceptance_run_contract = contract_check(project_contracts, "agent_acceptance_run")
    project_next_action_contract = contract_check(project_contracts, "project_next_action")
    entrypoints_contract = contract_check(project_contracts, "project_entrypoints")
    acceptance_safety_contract = contract_check(project_contracts, "agent_acceptance_safety")
    valid_contracts = valid_contract_check_names(project_contracts)
    required_contracts_present = REQUIRED_CONTRACT_CHECKS <= valid_contracts
    queue_ready = int(execution_queue.get("ready_count", 0))
    missing = missing_inputs(project_input_plan)
    has_dependency_prepare = group_has_agents(execution_queue, "dependency_prepare")
    live_wait_command = wait_for_recording_readiness_command()
    prepare_inputs_command = (
        "python tools/prepare_project_inputs.py --execute --all-ready --out project_input_prepare.json"
    )
    next_recommended_actions = [LIVE_READINESS_QUEUE_COMMAND, LIVE_READINESS_PROBE_COMMAND, prepare_inputs_command]
    if has_dependency_prepare:
        next_recommended_actions.append(
            "python tools/run_agent_execution_queue.py --group dependency_prepare --execute --refresh"
        )

    requirements = [
        requirement(
            "subfunction_decomposition",
            "拆分出各个子功能",
            status(
                architecture_map.get("valid") is True
                and subsystem_count >= 10
                and open_source_contract.get("valid") is True
                and dependency_decisions_contract.get("valid") is True
                and architecture_contract.get("valid") is True
                and subsystem_tool_coverage_contract.get("valid") is True
                and dependency_decision_tool_coverage_contract.get("valid") is True
            ),
            [
                f"{source_architecture_map}: format={architecture_map.get('format')}",
                f"subsystem_count={subsystem_count}",
                f"{source_project_contracts}: open_source_stack_valid={open_source_contract.get('valid')}",
                f"dependency_decisions_valid={dependency_decisions_contract.get('valid')}",
                f"architecture_contracts_valid={architecture_contract.get('valid')}",
                f"subsystem_tool_coverage_valid={subsystem_tool_coverage_contract.get('valid')}",
                f"dependency_decision_tool_coverage_valid={dependency_decision_tool_coverage_contract.get('valid')}",
            ],
        ),
        requirement(
            "open_source_tool_selection",
            "每个子功能找现成开源项目、库或工具并评分",
            status(
                tool_scorecard.get("valid") is True
                and scorecard_count == subsystem_count
                and tool_selection_contract.get("valid") is True
                and tool_selection_decisions_contract.get("valid") is True
            ),
            [
                f"{source_tool_scorecard}: format={tool_scorecard.get('format')}",
                f"scorecard_subsystem_count={scorecard_count}",
                f"{source_project_contracts}: tool_selection_scorecard_valid={tool_selection_contract.get('valid')}",
                f"tool_selection_scorecard_errors={tool_selection_contract.get('error_count')}",
                f"tool_selection_decisions_valid={tool_selection_decisions_contract.get('valid')}",
            ],
        ),
        requirement(
            "multi_agent_split",
            "拆分多个 agent 来完成",
            status(
                work_packages.get("format") == "agent_work_packages_v1"
                and agent_count >= 8
                and work_packages_contract.get("valid") is True
                and briefings_contract.get("valid") is True
                and dispatch_contract.get("valid") is True
                and handoffs_contract.get("valid") is True
                and runbook_contract.get("valid") is True
                and architecture_contract.get("valid") is True
            ),
            [
                f"{source_work_packages}: format={work_packages.get('format')}",
                f"agent_package_count={agent_count}",
                f"{source_project_contracts}: work_packages_valid={work_packages_contract.get('valid')}",
                f"agent_briefings_valid={briefings_contract.get('valid')}",
                f"agent_dispatch_valid={dispatch_contract.get('valid')}",
                f"agent_handoffs_valid={handoffs_contract.get('valid')}",
                f"agent_runbook_valid={runbook_contract.get('valid')}",
                f"architecture_contracts_valid={architecture_contract.get('valid')}",
            ],
        ),
        requirement(
            "execution_queue",
            "多个 agent 有机器可读的可执行队列",
            status(
                execution_queue.get("valid") is True
                and queue_ready > 0
                and execution_queue_contract.get("valid") is True
                and acceptance_run_contract.get("valid") is True
                and project_next_action_contract.get("valid") is True
                and entrypoints_contract.get("valid") is True
            ),
            [
                f"{source_execution_queue}: format={execution_queue.get('format')}",
                f"ready_count={queue_ready}",
                f"default_command={execution_queue.get('recommended_default_command')}",
                f"{source_project_contracts}: agent_execution_queue_valid={execution_queue_contract.get('valid')}",
                f"agent_acceptance_run_valid={acceptance_run_contract.get('valid')}",
                f"project_next_action_valid={project_next_action_contract.get('valid')}",
                f"project_entrypoints_valid={entrypoints_contract.get('valid')}",
            ],
        ),
        requirement(
            "project_contracts",
            "关键拆分、交接和队列有自动契约验证",
            status(
                project_contracts.get("valid") is True
                and int(project_contracts.get("check_count", 0)) >= len(REQUIRED_CONTRACT_CHECKS)
                and required_contracts_present
            ),
            [
                f"{source_project_contracts}: format={project_contracts.get('format')}",
                f"check_count={project_contracts.get('check_count')}",
                f"error_count={project_contracts.get('error_count')}",
                f"required_contract_checks={','.join(sorted(REQUIRED_CONTRACT_CHECKS))}",
                f"required_contract_checks_valid={required_contracts_present}",
            ],
        ),
        requirement(
            "safety_boundaries",
            "技术验证保持外部视觉/本地 dry-run 安全边界",
            status(
                safety_boundary_proven(work_packages)
                and open_source_contract.get("valid") is True
                and work_packages_contract.get("valid") is True
                and architecture_contract.get("valid") is True
                and acceptance_safety_contract.get("valid") is True
            ),
            [
                f"{source_work_packages}: safety_boundary={work_packages.get('safety_boundary')}",
                f"{source_project_contracts}: open_source_stack_valid={open_source_contract.get('valid')}",
                f"work_packages_valid={work_packages_contract.get('valid')}",
                f"architecture_contracts_valid={architecture_contract.get('valid')}",
                f"agent_acceptance_safety_valid={acceptance_safety_contract.get('valid')}",
            ],
        ),
        requirement(
            "live_project_inputs",
            "真实 Dota2 HUD readiness 与观察数据已采集",
            status(False, incomplete=True),
            [
                f"{source_project_input_plan}: live_required_count={project_input_plan.get('live_required_count')}",
                f"missing_input_count={len(missing)}",
            ],
            gaps=[
                "recording_readiness.json:ready 尚未证明为 true",
                "observations/observations.jsonl 尚未形成非平凡观察语料",
            ],
            next_actions=[
                "python tools/run_agent_execution_queue.py --group live_readiness --execute --refresh",
                LIVE_READINESS_PROBE_COMMAND,
                live_wait_command,
                "python tools/prepare_project_inputs.py --execute --all-ready --include-live --out project_input_prepare.json",
                "python record_observations.py --config config.local.json --out observations --seconds 300 --fps 1",
            ],
        ),
        requirement(
            "offline_quality_gates",
            "检测、OCR、策略回放和质量门禁已用真实样本闭环",
            status(False, incomplete=True),
            [
                f"{source_project_input_plan}: manual_required_count={project_input_plan.get('manual_required_count')}",
                f"missing_inputs={missing[:8]}",
            ],
            gaps=[
                "缺 detection_manifest / detection_predictions / ocr_samples / eval summaries",
                "质量门禁需要真实 observations 和人工标注后才能证明",
            ],
            next_actions=(
                ["python tools/run_agent_execution_queue.py --group dependency_prepare --execute --refresh"]
                if has_dependency_prepare
                else []
            )
            + [
                prepare_inputs_command,
                "按 docs/project_input_plan.json 的 wave 继续采集 observations、CVAT frames、OCR labels",
            ],
        ),
    ]

    incomplete = [item for item in requirements if item["status"] != "proven"]
    return {
        "format": AUDIT_FORMAT,
        "valid": True,
        "requirement_count": len(requirements),
        "proven_count": sum(1 for item in requirements if item["status"] == "proven"),
        "incomplete_count": len(incomplete),
        "goal_complete": not incomplete,
        "requirements": requirements,
        "next_recommended_actions": next_recommended_actions,
    }


def render_markdown(audit: dict[str, Any]) -> str:
    lines = [
        "# Goal Completion Audit",
        "",
        f"- Format: `{audit['format']}`",
        f"- Goal complete: `{str(audit.get('goal_complete')).lower()}`",
        f"- Proven: {audit.get('proven_count')}/{audit.get('requirement_count')}",
        "",
    ]
    next_actions = [value for value in audit.get("next_recommended_actions", []) if isinstance(value, str)]
    if next_actions:
        lines.extend(["## Next Recommended Actions", ""])
        for action in next_actions:
            lines.extend(["```powershell", action, "```", ""])
    lines.extend(["| Requirement | Status | Evidence | Gaps |", "| --- | --- | --- | --- |"])
    for item in audit.get("requirements", []):
        if not isinstance(item, dict):
            continue
        evidence = "<br>".join(str(value) for value in item.get("evidence", []))
        gaps = "<br>".join(str(value) for value in item.get("gaps", []))
        lines.append(f"| {item.get('title')} | {item.get('status')} | {evidence} | {gaps} |")
    lines.append("")
    return "\n".join(lines)


def main() -> None:
    args = parse_args()
    audit = export_goal_completion_audit(
        architecture_map_path=args.architecture_map,
        tool_scorecard_path=args.tool_scorecard,
        work_packages_path=args.work_packages,
        execution_queue_path=args.execution_queue,
        project_input_plan_path=args.project_input_plan,
        project_contracts_path=args.project_contracts,
    )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(audit, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    args.markdown.parent.mkdir(parents=True, exist_ok=True)
    args.markdown.write_text(render_markdown(audit), encoding="utf-8")
    print(f"wrote {args.out}")
    print(f"wrote {args.markdown}")


if __name__ == "__main__":
    main()
