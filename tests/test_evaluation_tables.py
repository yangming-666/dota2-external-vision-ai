from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tests.test_evaluate_observations import observation  # noqa: E402
from tools.evaluate_observations import evaluate_records  # noqa: E402
from tools.evaluation_tables import (  # noqa: E402
    duckdb_action_counts,
    duckdb_available,
    observations_to_polars,
    polars_available,
)

pytestmark = pytest.mark.skipif(not (polars_available() and duckdb_available()), reason="polars/duckdb unavailable")


def test_observation_table_uses_polars_and_duckdb_action_counts() -> None:
    records = [
        observation(0, 0.8, 0.7, 0.95, "MOVE_CAMERA"),
        observation(1, 0.2, 0.6, 0.95, "RETREAT"),
        observation(2, 0.2, 0.6, 0.2, "RETREAT"),
    ]

    frame = observations_to_polars(records)

    assert frame.height == 3
    assert set(frame.columns) >= {"action_kind", "hud_detected", "visible_enemy_count"}
    assert duckdb_action_counts(frame) == {"MOVE_CAMERA": 1, "RETREAT": 2}


def test_evaluate_records_reports_polars_duckdb_backend_when_available() -> None:
    summary = evaluate_records([observation(0, 0.8, 0.7, 0.95, "MOVE_CAMERA")])

    assert summary["evaluation_backend"]["table_engine"] == "polars"
    assert summary["evaluation_backend"]["query_engine"] == "duckdb"
    assert summary["evaluation_backend"]["action_counts"] == {"MOVE_CAMERA": 1}
