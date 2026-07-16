from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.evaluate_observations import evaluate_file, evaluate_records


def observation(index: int, health: float, mana: float, confidence: float, action: str) -> dict:
    return {
        "index": index,
        "timestamp": float(index),
        "screenshot": f"frame_{index:06d}.png",
        "state": {
            "hero": {
                "health_ratio": health,
                "mana_ratio": mana,
                "confidence": confidence,
            },
            "visible_enemies": [{"x": 1, "y": 2}] if index % 2 == 0 else [],
        },
        "suggested_action": {"kind": action, "params": {}},
    }


def test_evaluate_records_counts_hud_detection_and_high_risk_actions() -> None:
    records = [
        observation(0, 0.8, 0.7, 0.95, "MOVE_CAMERA"),
        observation(1, 0.2, 0.6, 0.95, "RETREAT"),
        observation(2, 0.2, 0.6, 0.2, "RETREAT"),
        observation(3, 0.9, 0.8, 0.1, "ATTACK_MOVE"),
    ]

    summary = evaluate_records(records)

    assert summary["frame_count"] == 4
    assert summary["hud"]["detected_count"] == 2
    assert summary["hud"]["detected_rate"] == 0.5
    assert summary["actions"]["counts"] == {"ATTACK_MOVE": 1, "MOVE_CAMERA": 1, "RETREAT": 2}
    assert summary["actions"]["high_risk_when_hud_uncertain_count"] == 2
    assert summary["actions"]["high_risk_when_hud_uncertain_indices"] == [2, 3]
    assert summary["vision"]["frames_with_visible_enemies"] == 2


def test_evaluate_file_reads_jsonl(tmp_path: Path) -> None:
    jsonl_path = tmp_path / "observations.jsonl"
    records = [
        observation(0, 0.8, 0.7, 0.95, "MOVE_CAMERA"),
        observation(1, 0.0, 0.0, 0.25, "MOVE_CAMERA"),
    ]
    jsonl_path.write_text("\n".join(json.dumps(record) for record in records) + "\n", encoding="utf-8")

    summary = evaluate_file(jsonl_path)

    assert summary["frame_count"] == 2
    assert summary["hud"]["detected_count"] == 1
    assert summary["actions"]["high_risk_when_hud_uncertain_count"] == 0
