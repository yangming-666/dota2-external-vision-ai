from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

MODULE_INSTALLS = {
    "rapidocr": {"packages": ["rapidocr>=3.0.0", "onnxruntime>=1.18.0"], "extra": "rapidocr"},
    "ruff": {"packages": ["ruff>=0.5.0"], "extra": "dev"},
    "serial": {"packages": ["pyserial>=3.5"], "extra": "serial-hid"},
    "dxcam": {"packages": ["dxcam>=0.3.0"], "extra": "capture-fast"},
    "windows_capture": {"packages": ["windows-capture"], "extra": None},
    "paddleocr": {"packages": ["paddleocr"], "extra": None},
    "pytesseract": {"packages": ["pytesseract"], "extra": None},
    "supervision": {"packages": ["supervision>=0.25.0"], "extra": "annotation-utils"},
    "polars": {"packages": ["polars>=1.0.0"], "extra": "evaluation"},
    "duckdb": {"packages": ["duckdb>=1.0.0"], "extra": "evaluation"},
    "rerun": {"packages": ["rerun-sdk"], "extra": None},
    "mlflow": {"packages": ["mlflow"], "extra": None},
    "nats": {"packages": ["nats-py"], "extra": None},
    "redis": {"packages": ["redis"], "extra": None},
    "prefect": {"packages": ["prefect"], "extra": None},
    "py_trees": {"packages": ["py-trees>=2.4.0"], "extra": "policy"},
    "rule_engine": {"packages": ["rule-engine"], "extra": None},
    "norfair": {"packages": ["norfair>=2.3.0"], "extra": "tracking"},
    "mmdet": {"packages": ["mmdet"], "extra": None},
    "rfdetr": {"packages": ["rfdetr"], "extra": None},
    "yolox": {"packages": ["yolox"], "extra": None},
    "hydra": {"packages": ["hydra-core"], "extra": None},
    "structlog": {"packages": ["structlog"], "extra": None},
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Export safe dependency install/review plan from dependency_matrix.json."
    )
    parser.add_argument("--matrix", type=Path, default=Path("dependency_matrix.json"))
    parser.add_argument("--agent", action="append", default=None, help="Agent id filter, e.g. A10. Can be repeated.")
    parser.add_argument("--out", type=Path, default=None)
    return parser.parse_args()


def load_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict):
        raise ValueError(f"{path} must contain a JSON object.")
    return data


def install_command(modules: list[str]) -> str | None:
    packages: list[str] = []
    extras: list[str] = []
    for module in modules:
        info = MODULE_INSTALLS.get(module)
        if info is None:
            return None
        extra = info.get("extra")
        if isinstance(extra, str) and extra:
            extras.append(extra)
        else:
            packages.extend(str(package) for package in info.get("packages", []))
    if extras:
        return f"pip install -e .[{','.join(sorted(set(extras)))}]"
    if packages:
        return "pip install " + " ".join(sorted(set(packages)))
    return None


def missing_recommended_modules(entry: dict[str, Any]) -> list[str]:
    modules: list[str] = []
    for item in entry.get("recommended", []):
        if isinstance(item, dict) and item.get("kind") == "python_module" and item.get("available") is False:
            module = item.get("module")
            if isinstance(module, str):
                modules.append(module)
    return sorted(set(modules))


def plan_entry(entry: dict[str, Any]) -> dict[str, Any]:
    subsystem_id = str(entry.get("subsystem_id"))
    state = str(entry.get("state"))
    owner = str(entry.get("owner"))
    recommended_missing = missing_recommended_modules(entry)
    missing_all = [item for item in entry.get("missing_python_modules", []) if isinstance(item, str)]
    result: dict[str, Any] = {
        "subsystem_id": subsystem_id,
        "owner": owner,
        "state": state,
        "license_review": entry.get("license_review"),
        "risk_level": entry.get("risk_level"),
        "recommended_missing_python_modules": recommended_missing,
        "missing_python_modules": sorted(set(missing_all)),
        "blocked_until": entry.get("blocked_until", []),
        "action": "none",
        "command": None,
        "reason": "No install action is required.",
    }
    if state == "blocked_by_missing_python_modules" and recommended_missing:
        command = install_command(recommended_missing)
        result["action"] = "install_python_modules" if command else "manual_dependency_mapping_required"
        result["command"] = command
        result["reason"] = (
            "Recommended Python modules are missing."
            if command
            else "Missing modules are not mapped to safe install commands yet."
        )
    elif state == "blocked_by_project_inputs":
        result["action"] = "satisfy_project_inputs"
        result["reason"] = "Project inputs or quality gates must be completed before dependency adoption."
    elif state == "deferred":
        result["action"] = "defer"
        result["reason"] = "Dependency is intentionally deferred by architecture decision."
    return result


def export_dependency_install_plan_from_matrix(
    matrix: dict[str, Any],
    source: str,
    agent_ids: list[str] | None = None,
) -> dict[str, Any]:
    if matrix.get("format") != "dependency_capability_matrix_v1":
        raise ValueError(f"{source} must be a dependency_capability_matrix_v1 manifest.")
    requested = set(agent_ids or [])
    entries = [entry for entry in matrix.get("entries", []) if isinstance(entry, dict)]
    known_agents = {str(entry.get("owner")) for entry in entries if isinstance(entry.get("owner"), str)}
    missing_agents = sorted(requested - known_agents)
    if missing_agents:
        raise ValueError(f"unknown agent id(s): {', '.join(missing_agents)}")
    if requested:
        entries = [entry for entry in entries if str(entry.get("owner")) in requested]
    actions = [plan_entry(entry) for entry in entries]
    action_types = sorted({item["action"] for item in actions})
    return {
        "format": "dependency_install_plan_v1",
        "source_dependency_matrix": source,
        "agent_filter": sorted(requested),
        "entry_count": len(actions),
        "action_counts": {action: sum(1 for item in actions if item["action"] == action) for action in action_types},
        "entries": actions,
    }


def export_dependency_install_plan(matrix_path: Path, agent_ids: list[str] | None = None) -> dict[str, Any]:
    return export_dependency_install_plan_from_matrix(load_json(matrix_path), matrix_path.as_posix(), agent_ids)


def main() -> None:
    args = parse_args()
    plan = export_dependency_install_plan(args.matrix, args.agent)
    text = json.dumps(plan, ensure_ascii=False, indent=2)
    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text + "\n", encoding="utf-8")
        print(f"wrote {args.out}")
    else:
        print(text)


if __name__ == "__main__":
    main()
