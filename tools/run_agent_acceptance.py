from __future__ import annotations

import argparse
import json
import os
import shlex
import subprocess
import time
from pathlib import Path
from typing import Any

ALLOWED_EXECUTABLES = {"python", "py", "pytest"}
FORBIDDEN_SHELL_TOKENS = {";", "&&", "||", "|", ">", "<", "`"}
ALLOWED_PYTHON_MODULES = {"pytest"}
ALLOWED_PYTHON_SCRIPT_PREFIXES = ("tools/",)
ALLOWED_PYTHON_SCRIPTS = {"record_observations.py"}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Plan or run acceptance commands from agent work packages.")
    parser.add_argument("--input", type=Path, default=Path("work_packages.json"))
    parser.add_argument(
        "--agent", action="append", default=None, help="Agent id to include, e.g. A10. Can be repeated."
    )
    parser.add_argument("--execute", action="store_true", help="Actually run commands. Default only prints the plan.")
    parser.add_argument("--out", type=Path, default=None)
    return parser.parse_args()


def load_work_packages(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict) or data.get("format") != "agent_work_packages_v1":
        raise ValueError(f"{path} must be an agent_work_packages_v1 manifest.")
    packages = data.get("packages")
    if not isinstance(packages, list):
        raise ValueError(f"{path} must contain a packages list.")
    return data


def split_command(command: str) -> list[str]:
    return shlex.split(command, posix=os.name != "nt")


def is_safe_acceptance_command(command: str) -> bool:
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
    if executable == "pytest":
        return True
    if executable not in {"python", "py"} or len(parts) < 2:
        return False
    if parts[1] == "-m":
        return len(parts) >= 3 and parts[2] in ALLOWED_PYTHON_MODULES
    script = parts[1].replace("\\", "/").lstrip("./").lower()
    return script in ALLOWED_PYTHON_SCRIPTS or script.startswith(ALLOWED_PYTHON_SCRIPT_PREFIXES)


def selected_packages(data: dict[str, Any], agent_ids: list[str] | None) -> list[dict[str, Any]]:
    packages = [item for item in data["packages"] if isinstance(item, dict)]
    if not agent_ids:
        return packages
    requested = set(agent_ids)
    known = {str(package.get("id")) for package in packages}
    missing = sorted(requested - known)
    if missing:
        raise ValueError(f"unknown agent id(s): {', '.join(missing)}")
    return [package for package in packages if str(package.get("id")) in requested]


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


def build_agent_acceptance(
    input_path: Path, agent_ids: list[str] | None = None, execute: bool = False
) -> dict[str, Any]:
    data = load_work_packages(input_path)
    root = input_path.resolve().parent
    packages = selected_packages(data, agent_ids)
    results: list[dict[str, Any]] = []

    for package in packages:
        package_id = str(package.get("id"))
        commands = package.get("acceptance_commands")
        if not isinstance(commands, list):
            commands = []
        for command in commands:
            if not isinstance(command, str):
                continue
            safe = is_safe_acceptance_command(command)
            result: dict[str, Any] = {
                "agent_id": package_id,
                "agent_name": str(package.get("name", "")),
                "command": command,
                "safe_to_execute": safe,
                "status": "planned",
            }
            if execute:
                if safe:
                    run = run_command(command, root)
                    result.update(run)
                    result["status"] = "passed" if run["exit_code"] == 0 else "failed"
                else:
                    result["status"] = "unsafe"
                    result["exit_code"] = None
            results.append(result)

    failed = [item for item in results if item["status"] in {"failed", "unsafe"}]
    return {
        "format": "agent_acceptance_plan_v1",
        "source": input_path.as_posix(),
        "execute": execute,
        "agent_count": len(packages),
        "command_count": len(results),
        "valid": not failed,
        "results": results,
    }


def main() -> None:
    args = parse_args()
    summary = build_agent_acceptance(args.input, args.agent, args.execute)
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
