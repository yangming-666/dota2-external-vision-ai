from __future__ import annotations

import argparse
import importlib.util
import json
from pathlib import Path
from typing import Any

PYTHON_MODULES = {
    "mss": "mss",
    "Pillow ImageGrab": "PIL",
    "Pydantic": "pydantic",
    "pytest": "pytest",
    "ruff": "ruff",
    "DXcam": "dxcam",
    "windows-capture": "windows_capture",
    "RapidOCR": "rapidocr",
    "PaddleOCR": "paddleocr",
    "Tesseract for fixed high-contrast numeric ROIs": "pytesseract",
    "pyserial HID bridge only for isolated hardware tests": "serial",
    "pyserial": "serial",
    "MMDetection": "mmdet",
    "RF-DETR": "rfdetr",
    "YOLOX": "yolox",
    "Norfair": "norfair",
    "Roboflow supervision": "supervision",
    "Roboflow supervision trackers": "supervision",
    "future Polars": "polars",
    "Polars": "polars",
    "future DuckDB": "duckdb",
    "DuckDB": "duckdb",
    "future Rerun": "rerun",
    "future MLflow": "mlflow",
    "future py_trees": "py_trees",
    "py_trees": "py_trees",
    "rule-engine for configurable predicates": "rule_engine",
    "Hydra later for experiment matrices": "hydra",
    "structlog later for richer logging": "structlog",
    "NATS JetStream": "nats",
    "Redis Streams": "redis",
    "Prefect": "prefect",
}

INTERNAL_OR_STDLIB_TOOLS = {
    "dry-run backend",
    "Windows SendInput",
    "Python dataclasses",
    "typed JSON schemas",
    "pure Python rule functions",
    "plain JSON summaries for early prototype",
    "official documentation",
    "official repositories",
    "ADR",
    "asyncio",
}

EXTERNAL_SERVICE_OR_FORMAT_TOOLS = {
    "CVAT",
    "COCO",
    "Label Studio",
    "official repositories",
    "primary project documentation",
    "release notes",
    "license files",
}

MODULE_CONSTRAINTS = {
    "rapidocr": {"numpy": ">=2"},
    "onnxruntime": {"numpy": ">=2"},
    "norfair": {"numpy": "<2"},
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Export dependency capability matrix for agent work planning.")
    parser.add_argument("--open-source-stack", type=Path, default=Path("open_source_stack.json"))
    parser.add_argument("--dependency-decisions", type=Path, default=Path("dependency_decisions.json"))
    parser.add_argument("--out", type=Path, default=None)
    return parser.parse_args()


def load_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict):
        raise ValueError(f"{path} must contain a JSON object.")
    return data


def module_available(name: str) -> bool:
    return importlib.util.find_spec(name) is not None


def installed_version(name: str) -> str | None:
    try:
        from importlib.metadata import PackageNotFoundError, version
    except ImportError:
        return None
    try:
        return version(name)
    except PackageNotFoundError:
        return None


def tool_capability(tool: str) -> dict[str, Any]:
    if tool in INTERNAL_OR_STDLIB_TOOLS:
        return {"tool": tool, "kind": "internal_or_stdlib", "available": True}
    if tool in EXTERNAL_SERVICE_OR_FORMAT_TOOLS:
        return {"tool": tool, "kind": "external_service_or_format", "available": None}
    module = PYTHON_MODULES.get(tool)
    if module is None:
        return {"tool": tool, "kind": "unmapped", "available": None}
    available = module_available(module)
    result = {"tool": tool, "kind": "python_module", "module": module, "available": available}
    constraints = MODULE_CONSTRAINTS.get(module)
    if constraints:
        result["constraints"] = constraints
    version = installed_version(module)
    if version is not None:
        result["version"] = version
    return result


def numpy_major(version: str | None) -> int | None:
    if not version:
        return None
    head = version.split(".", 1)[0]
    return int(head) if head.isdigit() else None


def dependency_conflicts(entries: list[dict[str, Any]]) -> list[dict[str, Any]]:
    numpy_version = installed_version("numpy")
    numpy_major_version = numpy_major(numpy_version)
    conflicts: list[dict[str, Any]] = []
    for entry in entries:
        for item in entry.get("recommended", []) + entry.get("fallback", []):
            if not isinstance(item, dict) or item.get("kind") != "python_module" or item.get("available") is not True:
                continue
            constraints = item.get("constraints")
            numpy_constraint = constraints.get("numpy") if isinstance(constraints, dict) else None
            if numpy_constraint == "<2" and numpy_major_version is not None and numpy_major_version >= 2:
                conflicts.append(
                    {
                        "subsystem_id": entry.get("subsystem_id"),
                        "owner": entry.get("owner"),
                        "tool": item.get("tool"),
                        "module": item.get("module"),
                        "constraint": "numpy<2",
                        "installed_numpy": numpy_version,
                        "severity": "warning",
                        "recommendation": "Keep this tool behind an optional adapter or use an isolated environment.",
                    }
                )
            if numpy_constraint == ">=2" and numpy_major_version is not None and numpy_major_version < 2:
                conflicts.append(
                    {
                        "subsystem_id": entry.get("subsystem_id"),
                        "owner": entry.get("owner"),
                        "tool": item.get("tool"),
                        "module": item.get("module"),
                        "constraint": "numpy>=2",
                        "installed_numpy": numpy_version,
                        "severity": "warning",
                        "recommendation": "Keep this tool behind an optional adapter or use an isolated environment.",
                    }
                )
    return conflicts


def stack_by_id(stack: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {
        str(item["id"]): item
        for item in stack.get("subsystems", [])
        if isinstance(item, dict) and isinstance(item.get("id"), str)
    }


def decision_by_subsystem(decisions: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {
        str(item["subsystem_id"]): item
        for item in decisions.get("decisions", [])
        if isinstance(item, dict) and isinstance(item.get("subsystem_id"), str)
    }


def capability_state(decision: dict[str, Any], recommended: list[dict[str, Any]]) -> str:
    phase = decision.get("phase")
    if phase in {"defer", "fallback_only"}:
        return "deferred"
    if decision.get("install_after_project_inputs") is True and decision.get("blocked_until"):
        return "blocked_by_project_inputs"
    python_modules = [item for item in recommended if item.get("kind") == "python_module"]
    missing_modules = [item for item in python_modules if item.get("available") is False]
    if missing_modules:
        return "blocked_by_missing_python_modules"
    if decision.get("blocked_until"):
        return "blocked_by_project_inputs"
    return "ready"


def export_dependency_matrix(open_source_stack_path: Path, dependency_decisions_path: Path) -> dict[str, Any]:
    stack = load_json(open_source_stack_path)
    decisions = load_json(dependency_decisions_path)
    subsystems = stack_by_id(stack)
    decisions_by_id = decision_by_subsystem(decisions)
    entries: list[dict[str, Any]] = []

    for subsystem_id in sorted(subsystems):
        subsystem = subsystems[subsystem_id]
        decision = decisions_by_id.get(subsystem_id, {})
        recommended_tools = [str(item) for item in decision.get("recommended_tools", []) if isinstance(item, str)]
        fallback_tools = [str(item) for item in decision.get("fallback_tools", []) if isinstance(item, str)]
        recommended = [tool_capability(tool) for tool in recommended_tools]
        fallback = [tool_capability(tool) for tool in fallback_tools]
        missing_python_modules = [
            item["module"]
            for item in recommended + fallback
            if item.get("kind") == "python_module" and item.get("available") is False
        ]
        unmapped_tools = [item["tool"] for item in recommended + fallback if item.get("kind") == "unmapped"]
        entry = {
            "subsystem_id": subsystem_id,
            "owner": subsystem.get("owner"),
            "name": subsystem.get("name"),
            "phase": decision.get("phase"),
            "install_after_project_inputs": decision.get("install_after_project_inputs") is True,
            "license_review": decision.get("license_review"),
            "risk_level": decision.get("risk_level"),
            "state": capability_state(decision, recommended),
            "recommended": recommended,
            "fallback": fallback,
            "blocked_until": decision.get("blocked_until", []),
            "missing_python_modules": sorted(set(missing_python_modules)),
            "unmapped_tools": unmapped_tools,
        }
        entries.append(entry)

    states = sorted({entry["state"] for entry in entries})
    state_counts = {state: sum(1 for entry in entries if entry["state"] == state) for state in states}
    owner_counts: dict[str, dict[str, int]] = {}
    for entry in entries:
        owner = str(entry.get("owner"))
        owner_counts.setdefault(owner, {})
        owner_counts[owner][entry["state"]] = owner_counts[owner].get(entry["state"], 0) + 1

    return {
        "format": "dependency_capability_matrix_v1",
        "source_open_source_stack": open_source_stack_path.as_posix(),
        "source_dependency_decisions": dependency_decisions_path.as_posix(),
        "subsystem_count": len(entries),
        "dependency_conflicts": dependency_conflicts(entries),
        "state_counts": state_counts,
        "owner_counts": owner_counts,
        "entries": entries,
    }


def main() -> None:
    args = parse_args()
    matrix = export_dependency_matrix(args.open_source_stack, args.dependency_decisions)
    text = json.dumps(matrix, ensure_ascii=False, indent=2)
    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text + "\n", encoding="utf-8")
        print(f"wrote {args.out}")
    else:
        print(text)


if __name__ == "__main__":
    main()
