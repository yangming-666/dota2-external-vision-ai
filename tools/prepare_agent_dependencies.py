from __future__ import annotations

import argparse
import json
import os
import shlex
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.export_dependency_install_plan import export_dependency_install_plan
from tools.run_agent_acceptance import FORBIDDEN_SHELL_TOKENS

DEPENDENCY_PREPARE_FORMAT = "agent_dependency_prepare_v1"
ALLOWED_INSTALL_EXECUTABLES = {"pip", "python", "py"}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Plan or execute safe dependency preparation actions per agent.")
    parser.add_argument("--plan", type=Path, default=Path("dependency_install_plan.json"))
    parser.add_argument("--matrix", type=Path, default=Path("dependency_matrix.json"))
    parser.add_argument("--agent", action="append", default=None, help="Agent id filter, e.g. A10. Can be repeated.")
    parser.add_argument("--execute", action="store_true", help="Actually run safe install commands.")
    parser.add_argument("--out", type=Path, default=None)
    return parser.parse_args()


def load_json(path: Path) -> dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path} must contain a JSON object.")
    return data


def split_command(command: str) -> list[str]:
    return shlex.split(command, posix=os.name != "nt")


def is_safe_install_command(command: str) -> bool:
    if any(token in command for token in FORBIDDEN_SHELL_TOKENS):
        return False
    try:
        parts = split_command(command)
    except ValueError:
        return False
    if not parts:
        return False
    executable = Path(parts[0]).name.lower()
    if executable.endswith(".exe"):
        executable = executable[:-4]
    if executable == "pip":
        return len(parts) >= 3 and parts[1] == "install"
    if executable in {"python", "py"}:
        return len(parts) >= 5 and parts[1:4] == ["-m", "pip", "install"]
    return False


def run_command(command: str, cwd: Path) -> dict[str, Any]:
    started = time.perf_counter()
    process = subprocess.run(split_command(command), cwd=cwd, text=True, capture_output=True, check=False)
    elapsed = time.perf_counter() - started
    return {
        "exit_code": process.returncode,
        "duration_seconds": round(elapsed, 3),
        "stdout_tail": process.stdout[-4000:],
        "stderr_tail": process.stderr[-4000:],
    }


def source_plan(plan_path: Path, matrix_path: Path, agent_ids: list[str] | None) -> dict[str, Any]:
    if plan_path.exists():
        plan = load_json(plan_path)
        if plan.get("format") != "dependency_install_plan_v1":
            raise ValueError(f"{plan_path} must be a dependency_install_plan_v1 manifest.")
        if agent_ids:
            requested = set(agent_ids)
            entries = [entry for entry in plan.get("entries", []) if isinstance(entry, dict)]
            known_agents = {str(entry.get("owner")) for entry in entries if isinstance(entry.get("owner"), str)}
            missing_agents = sorted(requested - known_agents)
            if missing_agents:
                raise ValueError(f"unknown agent id(s): {', '.join(missing_agents)}")
            plan = dict(plan)
            plan["agent_filter"] = sorted(requested)
            plan["entries"] = [entry for entry in entries if str(entry.get("owner")) in requested]
            plan["entry_count"] = len(plan["entries"])
        return plan
    return export_dependency_install_plan(matrix_path, agent_ids)


def prepare_agent_dependencies(
    *,
    plan_path: Path,
    matrix_path: Path,
    agent_ids: list[str] | None = None,
    execute: bool = False,
    command_runner=run_command,
    cwd: Path | None = None,
) -> dict[str, Any]:
    plan = source_plan(plan_path, matrix_path, agent_ids)
    root = cwd or Path(__file__).resolve().parents[1]
    results: list[dict[str, Any]] = []

    for entry in plan.get("entries", []):
        if not isinstance(entry, dict):
            continue
        action = str(entry.get("action"))
        command = entry.get("command")
        result: dict[str, Any] = {
            "subsystem_id": entry.get("subsystem_id"),
            "owner": entry.get("owner"),
            "action": action,
            "command": command,
            "safe_to_execute": False,
            "status": "skipped",
            "reason": entry.get("reason"),
        }
        if action == "install_python_modules" and isinstance(command, str):
            safe = is_safe_install_command(command)
            result["safe_to_execute"] = safe
            result["status"] = "planned"
            if execute:
                if safe:
                    run = command_runner(command, root)
                    result.update(run)
                    result["status"] = "passed" if run.get("exit_code") == 0 else "failed"
                else:
                    result["status"] = "unsafe"
                    result["exit_code"] = None
        results.append(result)

    failed = [item for item in results if item["status"] in {"failed", "unsafe"}]
    installable = [item for item in results if item["action"] == "install_python_modules"]
    return {
        "format": DEPENDENCY_PREPARE_FORMAT,
        "source_dependency_install_plan": plan_path.as_posix() if plan_path.exists() else None,
        "source_dependency_matrix": matrix_path.as_posix(),
        "agent_filter": sorted(agent_ids or []),
        "execute": execute,
        "valid": not failed,
        "entry_count": len(results),
        "installable_count": len(installable),
        "planned_install_count": sum(1 for item in installable if item["safe_to_execute"] is True),
        "results": results,
    }


def main() -> None:
    args = parse_args()
    summary = prepare_agent_dependencies(
        plan_path=args.plan,
        matrix_path=args.matrix,
        agent_ids=args.agent,
        execute=args.execute,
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
