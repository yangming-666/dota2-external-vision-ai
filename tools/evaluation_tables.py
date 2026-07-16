from __future__ import annotations

from typing import Any

from tools.evaluate_observations import (
    action_kind,
    health_ratio,
    hero_confidence,
    is_hud_detected,
    mana_ratio,
    visible_enemy_count,
)


def polars_available() -> bool:
    try:
        import polars  # noqa: F401
    except ImportError:
        return False
    return True


def duckdb_available() -> bool:
    try:
        import duckdb  # noqa: F401
    except ImportError:
        return False
    return True


def observation_rows(
    records: list[dict[str, Any]],
    hud_confidence_threshold: float = 0.8,
    game_started_min_bar_ratio: float = 0.05,
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for fallback_index, record in enumerate(records):
        rows.append(
            {
                "index": record.get("index", fallback_index),
                "timestamp": record.get("timestamp"),
                "action_kind": action_kind(record),
                "health_ratio": health_ratio(record),
                "mana_ratio": mana_ratio(record),
                "hero_confidence": hero_confidence(record),
                "hud_detected": is_hud_detected(record, hud_confidence_threshold, game_started_min_bar_ratio),
                "visible_enemy_count": visible_enemy_count(record),
            }
        )
    return rows


def observations_to_polars(
    records: list[dict[str, Any]],
    hud_confidence_threshold: float = 0.8,
    game_started_min_bar_ratio: float = 0.05,
) -> Any:
    try:
        import polars as pl
    except ImportError as exc:
        raise RuntimeError("polars is not installed; install the evaluation extra before using table exports.") from exc
    return pl.DataFrame(observation_rows(records, hud_confidence_threshold, game_started_min_bar_ratio))


def duckdb_action_counts(frame: Any) -> dict[str, int]:
    try:
        import duckdb
    except ImportError as exc:
        raise RuntimeError("duckdb is not installed; install the evaluation extra before using SQL summaries.") from exc
    actions = [(str(value),) for value in frame.get_column("action_kind").to_list()]
    connection = duckdb.connect(":memory:")
    connection.execute("create table actions(action_kind varchar)")
    connection.executemany("insert into actions values (?)", actions)
    rows = connection.execute(
        "select action_kind, count(*) as count from actions group by action_kind order by action_kind"
    ).fetchall()
    connection.close()
    return {str(action): int(count) for action, count in rows}
