from __future__ import annotations

import json
import time
from dataclasses import asdict, is_dataclass
from enum import Enum
from pathlib import Path
from typing import Any, TextIO

EVENT_SCHEMA_VERSION = "vision_ai_event_v1"


def to_jsonable(value: Any) -> Any:
    if is_dataclass(value):
        return {key: to_jsonable(item) for key, item in asdict(value).items()}
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, tuple):
        return [to_jsonable(item) for item in value]
    if isinstance(value, list):
        return [to_jsonable(item) for item in value]
    if isinstance(value, dict):
        return {str(key): to_jsonable(item) for key, item in value.items()}
    return value


class JsonlEventLogger:
    def __init__(self, path: Path | None = None, enabled: bool = True) -> None:
        self.path = path
        self.enabled = enabled and path is not None
        self._file: TextIO | None = None

    def __enter__(self) -> JsonlEventLogger:
        self.open()
        return self

    def __exit__(self, exc_type: object, exc: object, traceback: object) -> None:
        self.close()

    def open(self) -> None:
        if not self.enabled or self.path is None or self._file is not None:
            return
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._file = self.path.open("a", encoding="utf-8")

    def write(self, event_type: str, payload: dict[str, Any] | None = None) -> None:
        if not self.enabled:
            return
        if self._file is None:
            self.open()
        if self._file is None:
            return
        record = {
            "schema": EVENT_SCHEMA_VERSION,
            "event_type": event_type,
            "timestamp": time.time(),
            "monotonic": time.monotonic(),
            "payload": to_jsonable(payload or {}),
        }
        self._file.write(json.dumps(record, ensure_ascii=False) + "\n")
        self._file.flush()

    def close(self) -> None:
        if self._file is not None:
            self._file.close()
            self._file = None
