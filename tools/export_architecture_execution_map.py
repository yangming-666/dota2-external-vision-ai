from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

MAP_FORMAT = "architecture_execution_map_v1"

INPUT_SUBSYSTEMS: dict[str, list[str]] = {
    "recording_readiness": ["pipeline_infra"],
    "observations": ["annotation_dataset"],
    "cvat_frames": ["annotation_dataset"],
    "detection_manifest": ["annotation_dataset"],
    "detection_predictions": ["world_detection", "tracking"],
    "ocr_annotations": ["hud_ocr"],
    "ocr_labels": ["hud_ocr"],
    "ocr_samples": ["hud_ocr"],
    "quality_gates": ["evaluation"],
}


def load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Export a subsystem-to-agent execution map from architecture and planning artifacts."
    )
    parser.add_argument("--open-source-stack", type=Path, default=Path("open_source_stack.json"))
    parser.add_argument("--work-packages", type=Path, default=Path("work_packages.json"))
    parser.add_argument("--dependency-decisions", type=Path, default=Path("dependency_decisions.json"))
    parser.add_argument("--project-input-plan", type=Path, default=Path("docs/project_input_plan.json"))
    parser.add_argument("--out", type=Path, default=Path("docs/architecture_execution_map.json"))
    parser.add_argument("--markdown", type=Path, default=Path("docs/architecture_execution_map.md"))
    return parser.parse_args()


def index_by(items: list[dict[str, Any]], key: str) -> dict[str, dict[str, Any]]:
    return {str(item[key]): item for item in items if isinstance(item, dict) and key in item}


def inputs_by_subsystem(project_input_plan: dict[str, Any]) -> dict[str, list[dict[str, Any]]]:
    grouped: dict[str, list[dict[str, Any]]] = {}
    for item in project_input_plan.get("inputs", []):
        if not isinstance(item, dict):
            continue
        input_id = item.get("id")
        if not isinstance(input_id, str):
            continue
        entry = {
            "id": input_id,
            "owner": item.get("owner"),
            "title": item.get("title"),
            "live_required": item.get("live_required"),
            "manual_required": item.get("manual_required"),
            "depends_on": item.get("depends_on", []),
        }
        for subsystem_id in INPUT_SUBSYSTEMS.get(input_id, []):
            grouped.setdefault(subsystem_id, []).append(entry)
    return grouped


def export_architecture_execution_map(
    open_source_stack_path: Path,
    work_packages_path: Path,
    dependency_decisions_path: Path,
    project_input_plan_path: Path,
) -> dict[str, Any]:
    stack = load_json(open_source_stack_path)
    work_packages = load_json(work_packages_path)
    dependency_decisions = load_json(dependency_decisions_path)
    project_input_plan = load_json(project_input_plan_path) if project_input_plan_path.exists() else {"inputs": []}

    packages = index_by(work_packages.get("packages", []), "id")
    decisions = index_by(dependency_decisions.get("decisions", []), "subsystem_id")
    input_groups = inputs_by_subsystem(project_input_plan)

    subsystems: list[dict[str, Any]] = []
    issues: list[dict[str, Any]] = []
    for subsystem in stack.get("subsystems", []):
        if not isinstance(subsystem, dict):
            continue
        owner = subsystem.get("owner")
        subsystem_id = subsystem.get("id")
        package = packages.get(str(owner))
        decision = decisions.get(str(subsystem_id))
        if package is None:
            issues.append(
                {"severity": "error", "subsystem_id": subsystem_id, "message": f"Missing owner package {owner}."}
            )
        if decision is None:
            issues.append(
                {"severity": "error", "subsystem_id": subsystem_id, "message": "Missing dependency decision."}
            )
        subsystems.append(
            {
                "id": subsystem_id,
                "name": subsystem.get("name"),
                "owner": owner,
                "subsystem_status": subsystem.get("status"),
                "agent_name": package.get("name") if package else None,
                "agent_status": package.get("status") if package else None,
                "primary_tools": subsystem.get("primary_tools", []),
                "fallback_tools": subsystem.get("fallback_tools", []),
                "do_not_build": subsystem.get("do_not_build", []),
                "integration_boundary": subsystem.get("integration_boundary"),
                "decision_phase": decision.get("phase") if decision else None,
                "risk_level": decision.get("risk_level") if decision else None,
                "blocked_until": decision.get("blocked_until", []) if decision else [],
                "current_project_inputs": input_groups.get(str(subsystem_id), []),
                "acceptance_commands": package.get("acceptance_commands", []) if package else [],
                "owned_paths": package.get("owned_paths", []) if package else [],
            }
        )

    return {
        "format": MAP_FORMAT,
        "valid": not any(issue["severity"] == "error" for issue in issues),
        "source_formats": {
            "open_source_stack": stack.get("format"),
            "work_packages": work_packages.get("format"),
            "dependency_decisions": dependency_decisions.get("format"),
            "project_input_plan": project_input_plan.get("format"),
        },
        "subsystem_count": len(subsystems),
        "agent_count": len(packages),
        "issue_count": len(issues),
        "issues": issues,
        "subsystems": subsystems,
    }


def render_markdown(summary: dict[str, Any]) -> str:
    lines = [
        "# Architecture Execution Map",
        "",
        f"- Format: `{summary['format']}`",
        f"- Subsystems: {summary.get('subsystem_count')}",
        f"- Agents: {summary.get('agent_count')}",
        f"- Valid: {str(summary.get('valid')).lower()}",
        "",
        "| Subsystem | Owner | Tools | Phase | Risk | Current Inputs | Do Not Build |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for item in summary.get("subsystems", []):
        if not isinstance(item, dict):
            continue
        tools = ", ".join(str(value) for value in item.get("primary_tools", []))
        inputs = ", ".join(str(value.get("id")) for value in item.get("current_project_inputs", []))
        do_not_build = ", ".join(str(value) for value in item.get("do_not_build", []))
        lines.append(
            f"| {item.get('id')} | {item.get('owner')} | {tools} | {item.get('decision_phase')} | "
            f"{item.get('risk_level')} | {inputs} | {do_not_build} |"
        )
    if summary.get("issues"):
        lines.extend(["", "## Issues", ""])
        for issue in summary["issues"]:
            lines.append(f"- {issue.get('severity')}: {issue.get('subsystem_id')}: {issue.get('message')}")
    lines.append("")
    return "\n".join(lines)


def main() -> None:
    args = parse_args()
    summary = export_architecture_execution_map(
        args.open_source_stack,
        args.work_packages,
        args.dependency_decisions,
        args.project_input_plan,
    )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    args.markdown.parent.mkdir(parents=True, exist_ok=True)
    args.markdown.write_text(render_markdown(summary), encoding="utf-8")
    print(f"wrote {args.out}")
    print(f"wrote {args.markdown}")
    raise SystemExit(0 if summary["valid"] else 1)


if __name__ == "__main__":
    main()
