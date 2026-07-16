from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.validate_dependency_decisions import validate_dependency_decisions


def write_json(path: Path, data: dict) -> Path:
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def minimal_stack() -> dict:
    return {
        "format": "open_source_stack_v1",
        "subsystems": [{"id": "capture"}],
    }


def minimal_decisions(decision: dict | None = None) -> dict:
    return {
        "format": "dependency_decisions_v1",
        "policy": {
            "evidence_required": True,
            "technical_fit_required": True,
            "license_review_advisory_only": True,
            "no_heavy_framework_in_main_loop": True,
            "thin_adapters_only": True,
        },
        "decisions": [
            decision
            or {
                "subsystem_id": "capture",
                "owner": "A1",
                "phase": "integrated",
                "recommended_tools": ["mss"],
                "fallback_tools": ["Pillow ImageGrab"],
                "license_review": "needs_review",
                "risk_level": "medium",
                "rationale": "Keep capture behind a swappable backend boundary.",
                "evidence_urls": ["https://github.com/BoboTiG/python-mss"],
                "blocked_until": [],
            }
        ],
    }


def test_validate_repo_dependency_decisions() -> None:
    summary = validate_dependency_decisions(ROOT / "dependency_decisions.json", ROOT / "open_source_stack.json")

    assert summary["valid"] is True
    assert summary["covered_subsystem_count"] == 12
    assert summary["error_count"] == 0


def test_validate_dependency_decisions_accepts_minimal_valid_manifest(tmp_path: Path) -> None:
    stack = write_json(tmp_path / "open_source_stack.json", minimal_stack())
    decisions = write_json(tmp_path / "dependency_decisions.json", minimal_decisions())

    summary = validate_dependency_decisions(decisions, stack)

    assert summary["valid"] is True
    assert summary["decision_count"] == 1


def test_validate_dependency_decisions_requires_all_stack_subsystems(tmp_path: Path) -> None:
    stack_data = minimal_stack()
    stack_data["subsystems"].append({"id": "hud_ocr"})
    stack = write_json(tmp_path / "open_source_stack.json", stack_data)
    decisions = write_json(tmp_path / "dependency_decisions.json", minimal_decisions())

    summary = validate_dependency_decisions(decisions, stack)
    codes = {item["code"] for item in summary["issues"]}

    assert summary["valid"] is False
    assert "missing_subsystem_decision" in codes


def test_validate_dependency_decisions_treats_license_review_as_advisory(tmp_path: Path) -> None:
    stack = write_json(tmp_path / "open_source_stack.json", minimal_stack())
    decision = minimal_decisions()["decisions"][0]
    decision["license_review"] = "restrictive_requires_approval"
    decisions = write_json(tmp_path / "dependency_decisions.json", minimal_decisions(decision))

    summary = validate_dependency_decisions(decisions, stack)

    assert summary["valid"] is True


def test_validate_dependency_decisions_rejects_license_blockers(tmp_path: Path) -> None:
    stack = write_json(tmp_path / "open_source_stack.json", minimal_stack())
    decision = minimal_decisions()["decisions"][0]
    decision["blocked_until"] = ["explicit license acceptance"]
    decisions = write_json(tmp_path / "dependency_decisions.json", minimal_decisions(decision))

    summary = validate_dependency_decisions(decisions, stack)
    codes = {item["code"] for item in summary["issues"]}

    assert summary["valid"] is False
    assert "license_blocker_not_allowed" in codes


def test_validate_dependency_decisions_requires_high_risk_blocker(tmp_path: Path) -> None:
    stack = write_json(tmp_path / "open_source_stack.json", minimal_stack())
    decision = minimal_decisions()["decisions"][0]
    decision["risk_level"] = "high"
    decision["blocked_until"] = []
    decisions = write_json(tmp_path / "dependency_decisions.json", minimal_decisions(decision))

    summary = validate_dependency_decisions(decisions, stack)
    codes = {item["code"] for item in summary["issues"]}

    assert summary["valid"] is False
    assert "high_risk_without_blocker" in codes
