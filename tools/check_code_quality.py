from __future__ import annotations

import argparse
import importlib.util
import json
import subprocess
from pathlib import Path
from typing import Any

QUALITY_FORMAT = "code_quality_check_v1"
DEFAULT_COMMANDS = [
    ["ruff", "check", "."],
    ["ruff", "format", "--check", "."],
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run local code quality checks for multi-agent development.")
    parser.add_argument("--out", type=Path, default=Path("code_quality.json"))
    parser.add_argument("--fail-if-missing", action="store_true", help="Fail when ruff is not installed.")
    return parser.parse_args()


def ruff_available() -> bool:
    return importlib.util.find_spec("ruff") is not None


def tail(text: str, limit: int = 4000) -> str:
    return text[-limit:] if len(text) > limit else text


def run_quality_command(command: list[str], cwd: Path) -> dict[str, Any]:
    completed = subprocess.run(command, cwd=cwd, text=True, capture_output=True, check=False)
    return {
        "command": " ".join(command),
        "exit_code": completed.returncode,
        "status": "passed" if completed.returncode == 0 else "failed",
        "stdout_tail": tail(completed.stdout),
        "stderr_tail": tail(completed.stderr),
    }


def missing_ruff_summary(fail_if_missing: bool) -> dict[str, Any]:
    return {
        "format": QUALITY_FORMAT,
        "valid": not fail_if_missing,
        "status": "missing_tool" if fail_if_missing else "skipped_missing_tool",
        "tool": "ruff",
        "install_command": "pip install -e .[dev]",
        "results": [],
    }


def check_code_quality(root: Path, fail_if_missing: bool = False) -> dict[str, Any]:
    if not ruff_available():
        return missing_ruff_summary(fail_if_missing)
    results = [run_quality_command(command, root) for command in DEFAULT_COMMANDS]
    failed = [item for item in results if item["status"] == "failed"]
    return {
        "format": QUALITY_FORMAT,
        "valid": not failed,
        "status": "passed" if not failed else "failed",
        "tool": "ruff",
        "install_command": None,
        "results": results,
    }


def main() -> None:
    args = parse_args()
    root = Path(__file__).resolve().parents[1]
    summary = check_code_quality(root, args.fail_if_missing)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {args.out}")
    raise SystemExit(0 if summary["valid"] else 1)


if __name__ == "__main__":
    main()
