from __future__ import annotations

import argparse
import importlib.util
import json
import platform
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from vision_ai.config import load_config

REQUIRED_MODULES = {
    "PIL": "Pillow",
    "mss": "mss",
    "pydantic": "pydantic",
}

OPTIONAL_MODULES = {
    "serial": "pyserial serial_hid backend",
    "rapidocr": "RapidOCR OCR backend",
    "onnxruntime": "RapidOCR ONNXRuntime backend",
    "ruff": "developer lint/format tooling",
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Check local environment for the external vision AI prototype.")
    parser.add_argument("--config", type=Path, default=Path("config.example.json"), help="Config JSON to validate.")
    parser.add_argument("--out", type=Path, default=None, help="Optional JSON report path.")
    parser.add_argument(
        "--check-window", action="store_true", help="Also check whether the configured Dota 2 window exists."
    )
    return parser.parse_args()


def module_available(name: str) -> bool:
    return importlib.util.find_spec(name) is not None


def check_item(name: str, status: str, message: str, details: dict[str, Any] | None = None) -> dict[str, Any]:
    return {"name": name, "status": status, "message": message, "details": details or {}}


def check_python_version() -> dict[str, Any]:
    version = sys.version_info
    ok = version >= (3, 11)
    return check_item(
        "python_version",
        "ok" if ok else "error",
        f"Python {version.major}.{version.minor}.{version.micro}",
        {"requires": ">=3.11", "executable": sys.executable, "platform": platform.platform()},
    )


def check_modules(modules: dict[str, str], required: bool) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    for module, purpose in modules.items():
        available = module_available(module)
        if available:
            results.append(check_item(f"module:{module}", "ok", f"{purpose} is importable"))
        else:
            results.append(
                check_item(
                    f"module:{module}",
                    "error" if required else "warn",
                    f"{purpose} is not installed",
                    {"required": required},
                )
            )
    return results


def check_config(path: Path) -> tuple[dict[str, Any], dict[str, Any] | None]:
    try:
        config = load_config(path).to_runtime_dict()
    except Exception as exc:
        return check_item("config", "error", f"config validation failed: {exc}", {"path": str(path)}), None
    return (
        check_item(
            "config",
            "ok",
            "config validation passed",
            {
                "path": str(path),
                "input_backend": config["input"]["backend"],
                "capture_source": config["capture"]["source"],
                "window_title": config["capture"]["window_title"],
            },
        ),
        config,
    )


def check_dota_window(config: dict[str, Any] | None) -> dict[str, Any]:
    if config is None:
        return check_item("dota_window", "warn", "skipped because config is invalid")
    try:
        from vision_ai.window_utils import find_window_by_title
    except Exception as exc:
        return check_item("dota_window", "warn", f"window helper unavailable: {exc}")
    title = str(config.get("capture", {}).get("window_title", "Dota 2"))
    try:
        window = find_window_by_title(title)
    except Exception as exc:
        return check_item("dota_window", "warn", f"window check failed: {exc}", {"window_title": title})
    if window is None:
        return check_item("dota_window", "warn", "Dota 2 window not found", {"window_title": title})
    return check_item(
        "dota_window",
        "ok",
        "Dota 2 window found",
        {"title": window.title, "left": window.left, "top": window.top, "width": window.width, "height": window.height},
    )


def summarize_checks(checks: list[dict[str, Any]]) -> dict[str, Any]:
    error_count = sum(1 for item in checks if item["status"] == "error")
    warning_count = sum(1 for item in checks if item["status"] == "warn")
    return {
        "format": "environment_check_v1",
        "passed": error_count == 0,
        "error_count": error_count,
        "warning_count": warning_count,
        "checks": checks,
    }


def check_environment(config_path: Path, check_window: bool = False) -> dict[str, Any]:
    checks: list[dict[str, Any]] = [check_python_version()]
    checks.extend(check_modules(REQUIRED_MODULES, required=True))
    checks.extend(check_modules(OPTIONAL_MODULES, required=False))
    config_check, config = check_config(config_path)
    checks.append(config_check)
    if check_window:
        checks.append(check_dota_window(config))
    return summarize_checks(checks)


def main() -> None:
    args = parse_args()
    summary = check_environment(args.config, args.check_window)
    text = json.dumps(summary, ensure_ascii=False, indent=2)
    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text + "\n", encoding="utf-8")
        print(f"wrote {args.out}")
    else:
        print(text)
    raise SystemExit(0 if summary["passed"] else 1)


if __name__ == "__main__":
    main()
