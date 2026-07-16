from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.next_project_action import LIVE_READINESS_QUEUE_COMMAND, build_next_action
from tools.plan_offline_pipeline import PipelinePaths

ENTRYPOINT_VALIDATION_FORMAT = "project_entrypoints_validation_v1"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Validate safe project entrypoint recommendations.")
    parser.add_argument("--work-packages", type=Path, default=Path("work_packages.json"))
    parser.add_argument("--project-advance", type=Path, default=Path("docs/project_advance.json"))
    parser.add_argument("--agent-execution-queue", type=Path, default=Path("docs/agent_execution_queue.json"))
    parser.add_argument("--config", type=Path, default=Path("config.local.json"))
    parser.add_argument("--environment-check", type=Path, default=Path("environment_check.json"))
    parser.add_argument("--code-quality", type=Path, default=Path("code_quality.json"))
    parser.add_argument("--recording-readiness", type=Path, default=Path("recording_readiness.json"))
    parser.add_argument("--suggested-config", type=Path, default=Path("config.suggested.json"))
    parser.add_argument("--config-suggestion", type=Path, default=Path("config_suggestion.json"))
    parser.add_argument("--config-backup", type=Path, default=Path("config.local.json.bak"))
    parser.add_argument("--config-apply-summary", type=Path, default=Path("config_apply_summary.json"))
    parser.add_argument("--readiness-auto-configure", type=Path, default=Path("readiness_auto_configure.json"))
    parser.add_argument("--observations", type=Path, default=Path("observations"))
    parser.add_argument("--dataset", type=Path, default=Path("dataset"))
    parser.add_argument("--out", type=Path, default=None)
    return parser.parse_args()


def paths_from_args(args: argparse.Namespace) -> PipelinePaths:
    return PipelinePaths(
        config=args.config,
        environment_check=args.environment_check,
        code_quality=args.code_quality,
        recording_readiness=args.recording_readiness,
        suggested_config=args.suggested_config,
        config_suggestion=args.config_suggestion,
        config_backup=args.config_backup,
        config_apply_summary=args.config_apply_summary,
        readiness_auto_configure=args.readiness_auto_configure,
        observations_dir=args.observations,
        dataset_dir=args.dataset,
    )


def load_optional_json(path: Path | None) -> dict[str, Any] | None:
    if path is None or not path.exists():
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path} must contain a JSON object.")
    return data


def validate_live_queue_recommendation(
    recommended: dict[str, Any],
    issues: list[dict[str, Any]],
    *,
    source: str,
) -> None:
    if recommended.get("kind") != "agent_execution_queue" or recommended.get("command") != LIVE_READINESS_QUEUE_COMMAND:
        issues.append(
            {
                "severity": "error",
                "code": "live_readiness_not_routed_to_queue",
                "source": source,
                "message": "Live Dota 2 HUD readiness entrypoints must use the unified live_readiness queue.",
                "recommended": recommended,
                "expected_command": LIVE_READINESS_QUEUE_COMMAND,
            }
        )


def validate_project_entrypoints(
    work_packages_path: Path,
    pipeline_paths: PipelinePaths,
    project_advance_path: Path | None = Path("docs/project_advance.json"),
    agent_execution_queue_path: Path | None = Path("docs/agent_execution_queue.json"),
) -> dict[str, Any]:
    next_action = build_next_action(
        work_packages_path,
        pipeline_paths,
        agent_execution_queue_path=agent_execution_queue_path,
    )
    recommended = next_action.get("recommended") if isinstance(next_action.get("recommended"), dict) else {}
    command = recommended.get("command")
    project_advance = load_optional_json(project_advance_path)
    agent_execution_queue = load_optional_json(agent_execution_queue_path)
    issues: list[dict[str, Any]] = []

    if recommended.get("safe_to_execute") is not True and recommended.get("kind") != "none":
        issues.append(
            {
                "severity": "error",
                "code": "unsafe_recommended_entrypoint",
                "message": "Recommended next project action is not marked safe to execute.",
                "recommended": recommended,
            }
        )

    ready_ids = {
        str(item.get("id"))
        for item in next_action.get("ready_alternatives", [])
        if isinstance(item, dict) and isinstance(item.get("id"), str)
    }
    if ready_ids & {"auto_configure_readiness", "check_recording_readiness"}:
        if command != LIVE_READINESS_QUEUE_COMMAND:
            issues.append(
                {
                    "severity": "error",
                    "code": "live_readiness_not_routed_to_queue",
                    "source": "next_project_action",
                    "message": "Live Dota 2 HUD readiness entrypoints must use the unified live_readiness queue.",
                    "recommended": recommended,
                    "expected_command": LIVE_READINESS_QUEUE_COMMAND,
                }
            )
        elif recommended.get("kind") != "agent_execution_queue":
            validate_live_queue_recommendation(recommended, issues, source="next_project_action")

        if project_advance is not None:
            advance_recommended = (
                project_advance.get("recommended") if isinstance(project_advance.get("recommended"), dict) else {}
            )
            validate_live_queue_recommendation(advance_recommended, issues, source=str(project_advance_path))

        if agent_execution_queue is not None:
            default_command = agent_execution_queue.get("recommended_default_command")
            if default_command != LIVE_READINESS_QUEUE_COMMAND:
                issues.append(
                    {
                        "severity": "error",
                        "code": "queue_default_not_live_readiness_wrapper",
                        "source": str(agent_execution_queue_path),
                        "message": "Agent execution queue default command must point users at the live readiness wrapper.",
                        "actual_command": default_command,
                        "expected_command": LIVE_READINESS_QUEUE_COMMAND,
                    }
                )

    return {
        "format": ENTRYPOINT_VALIDATION_FORMAT,
        "valid": not issues,
        "error_count": len([item for item in issues if item.get("severity") == "error"]),
        "warning_count": len([item for item in issues if item.get("severity") == "warning"]),
        "recommended": recommended,
        "project_advance_checked": project_advance is not None,
        "agent_execution_queue_checked": agent_execution_queue is not None,
        "issues": issues,
    }


def main() -> None:
    args = parse_args()
    summary = validate_project_entrypoints(
        args.work_packages,
        paths_from_args(args),
        args.project_advance,
        args.agent_execution_queue,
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
