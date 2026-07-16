from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.next_project_action import build_next_action, render_markdown
from tools.plan_offline_pipeline import PipelinePaths

NEXT_ACTION_VALIDATION_FORMAT = "project_next_action_validation_v1"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Validate generated project_next_action_v1 against live inputs.")
    parser.add_argument("--project-next-action", type=Path, default=Path("docs/project_next_action.json"))
    parser.add_argument("--project-next-action-markdown", type=Path, default=Path("docs/project_next_action.md"))
    parser.add_argument("--work-packages", type=Path, default=Path("work_packages.json"))
    parser.add_argument("--agent-execution-queue", type=Path, default=Path("docs/agent_execution_queue.json"))
    parser.add_argument("--live-readiness-status", type=Path, default=Path("live_readiness_status.json"))
    parser.add_argument("--acceptance-run", type=Path, default=Path("agent_acceptance_validation_run.json"))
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


def load_json(path: Path) -> dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path} must contain a JSON object.")
    return data


def issue(code: str, message: str, expected: Any = None, actual: Any = None) -> dict[str, Any]:
    item: dict[str, Any] = {"severity": "error", "code": code, "message": message}
    if expected is not None:
        item["expected"] = expected
    if actual is not None:
        item["actual"] = actual
    return item


def recommended(summary: dict[str, Any]) -> dict[str, Any]:
    value = summary.get("recommended")
    return value if isinstance(value, dict) else {}


def waiting_action_ids(summary: dict[str, Any]) -> list[str]:
    actions = recommended(summary).get("while_waiting_actions")
    if not isinstance(actions, list):
        return []
    return sorted(str(item.get("id")) for item in actions if isinstance(item, dict) and item.get("id"))


def latest_acceptance(summary: dict[str, Any]) -> dict[str, Any]:
    value = recommended(summary).get("latest_acceptance_validation")
    return value if isinstance(value, dict) else {}


def live_readiness(summary: dict[str, Any]) -> dict[str, Any]:
    value = recommended(summary).get("live_readiness")
    return value if isinstance(value, dict) else {}


def validate_project_next_action(
    *,
    project_next_action_path: Path,
    project_next_action_markdown_path: Path | None = Path("docs/project_next_action.md"),
    work_packages_path: Path,
    pipeline_paths: PipelinePaths,
    live_readiness_status_path: Path,
    agent_execution_queue_path: Path,
    acceptance_run_path: Path,
) -> dict[str, Any]:
    issues: list[dict[str, Any]] = []
    if not project_next_action_path.exists():
        issues.append(issue("missing_project_next_action", f"{project_next_action_path} does not exist."))
        generated = {}
    else:
        generated = load_json(project_next_action_path)

    expected = build_next_action(
        work_packages_path,
        pipeline_paths,
        live_readiness_status_path,
        agent_execution_queue_path,
        acceptance_run_path,
    )
    expected_markdown = render_markdown(expected)
    if generated.get("format") != "project_next_action_v1":
        issues.append(issue("invalid_format", "project_next_action format must be project_next_action_v1."))

    generated_recommended = recommended(generated)
    expected_recommended = recommended(expected)
    for field in ("kind", "id", "owner", "command", "safe_to_execute"):
        if generated_recommended.get(field) != expected_recommended.get(field):
            issues.append(
                issue(
                    f"recommended_{field}_mismatch",
                    f"recommended.{field} does not match the current computed next action.",
                    expected_recommended.get(field),
                    generated_recommended.get(field),
                )
            )

    if generated.get("ready_step_count") != expected.get("ready_step_count"):
        issues.append(
            issue(
                "ready_step_count_mismatch",
                "ready_step_count does not match current pipeline state.",
                expected.get("ready_step_count"),
                generated.get("ready_step_count"),
            )
        )
    if generated.get("blocked_step_count") != expected.get("blocked_step_count"):
        issues.append(
            issue(
                "blocked_step_count_mismatch",
                "blocked_step_count does not match current pipeline state.",
                expected.get("blocked_step_count"),
                generated.get("blocked_step_count"),
            )
        )

    if waiting_action_ids(generated) != waiting_action_ids(expected):
        issues.append(
            issue(
                "while_waiting_actions_mismatch",
                "while_waiting_actions do not match the current execution queue.",
                waiting_action_ids(expected),
                waiting_action_ids(generated),
            )
        )

    for field in ("valid", "selected_count", "passed_agent_count", "failed_agent_count", "command_count"):
        if latest_acceptance(generated).get(field) != latest_acceptance(expected).get(field):
            issues.append(
                issue(
                    f"latest_acceptance_{field}_mismatch",
                    f"latest_acceptance_validation.{field} does not match current acceptance run.",
                    latest_acceptance(expected).get(field),
                    latest_acceptance(generated).get(field),
                )
            )

    for field in ("phase", "operator_next_action", "monitor_count", "hud_detected"):
        if live_readiness(generated).get(field) != live_readiness(expected).get(field):
            issues.append(
                issue(
                    f"live_readiness_{field}_mismatch",
                    f"live_readiness.{field} does not match current readiness status.",
                    live_readiness(expected).get(field),
                    live_readiness(generated).get(field),
                )
            )
    if live_readiness(generated).get("screen_phase") != live_readiness(expected).get("screen_phase"):
        issues.append(
            issue(
                "live_readiness_screen_phase_mismatch",
                "live_readiness.screen_phase does not match current readiness status.",
                live_readiness(expected).get("screen_phase"),
                live_readiness(generated).get("screen_phase"),
            )
        )

    if project_next_action_markdown_path is not None:
        if not project_next_action_markdown_path.exists():
            issues.append(
                issue(
                    "missing_project_next_action_markdown",
                    f"{project_next_action_markdown_path} does not exist.",
                )
            )
        else:
            actual_markdown = project_next_action_markdown_path.read_text(encoding="utf-8")
            if actual_markdown != expected_markdown:
                issues.append(
                    issue(
                        "project_next_action_markdown_mismatch",
                        "project_next_action markdown does not match the current rendered next action.",
                    )
                )

    error_count = len(issues)
    return {
        "format": NEXT_ACTION_VALIDATION_FORMAT,
        "valid": error_count == 0,
        "source_project_next_action": project_next_action_path.as_posix(),
        "source_project_next_action_markdown": project_next_action_markdown_path.as_posix()
        if project_next_action_markdown_path is not None
        else None,
        "source_work_packages": work_packages_path.as_posix(),
        "source_live_readiness_status": live_readiness_status_path.as_posix(),
        "source_agent_execution_queue": agent_execution_queue_path.as_posix(),
        "source_acceptance_run": acceptance_run_path.as_posix(),
        "error_count": error_count,
        "warning_count": 0,
        "issues": issues,
    }


def main() -> None:
    args = parse_args()
    summary = validate_project_next_action(
        project_next_action_path=args.project_next_action,
        project_next_action_markdown_path=args.project_next_action_markdown,
        work_packages_path=args.work_packages,
        pipeline_paths=paths_from_args(args),
        live_readiness_status_path=args.live_readiness_status,
        agent_execution_queue_path=args.agent_execution_queue,
        acceptance_run_path=args.acceptance_run,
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
