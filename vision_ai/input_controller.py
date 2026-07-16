from __future__ import annotations

import ctypes
import time
from dataclasses import dataclass
from typing import Any, Protocol

from .actions import ActionQueue
from .types import Action, ActionType

try:
    import serial
except ImportError:  # pragma: no cover - optional dependency
    serial = None


class Controller(Protocol):
    def perform(self, action: Action) -> None: ...
    def close(self) -> None: ...


@dataclass
class RateLimiter:
    max_actions_per_second: float
    _last_action_at: float = 0.0

    def allow(self) -> bool:
        now = time.monotonic()
        interval = 1.0 / max(self.max_actions_per_second, 0.1)
        if now - self._last_action_at < interval:
            return False
        self._last_action_at = now
        return True


class SafetyGate:
    def __init__(self, safety: dict[str, Any]) -> None:
        self._enabled = bool(safety.get("enabled", True))
        self._required_title = str(safety.get("require_active_window_title", "")).strip()

    def allow(self) -> bool:
        if not self._enabled or not self._required_title:
            return True
        title = self._active_window_title()
        return self._required_title.lower() in title.lower()

    @staticmethod
    def _active_window_title() -> str:
        user32 = ctypes.windll.user32
        hwnd = user32.GetForegroundWindow()
        length = user32.GetWindowTextLengthW(hwnd)
        if length <= 0:
            return ""
        buffer = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, buffer, length + 1)
        return buffer.value


class DryRunController:
    def __init__(self, safety: dict[str, Any]) -> None:
        self._limiter = RateLimiter(float(safety.get("max_actions_per_second", 2)))
        self._queue = ActionQueue()

    def perform(self, action: Action) -> None:
        if not self._limiter.allow():
            return
        self._queue.enqueue(
            action,
            reason=str(action.params.get("reason", "")),
            source="dry_run_controller",
        )
        queued = self._queue.pop_ready(time.monotonic())
        if queued is None:
            return
        print(f"[dry_run] {queued.action.kind.value} {queued.action.params}")

    def close(self) -> None:
        return


class SerialHidController:
    def __init__(self, config: dict[str, Any], safety: dict[str, Any]) -> None:
        if serial is None:
            raise RuntimeError("pyserial is required for serial_hid backend")
        self._limiter = RateLimiter(float(safety.get("max_actions_per_second", 2)))
        self._safety = SafetyGate(safety)
        self._port = serial.Serial(config["serial_port"], int(config.get("baudrate", 115200)), timeout=0.1)

    def perform(self, action: Action) -> None:
        if not self._limiter.allow() or not self._safety.allow():
            return
        line = f"{action.kind.value} {action.params}\n"
        self._port.write(line.encode("utf-8"))

    def close(self) -> None:
        self._port.close()


class SendInputController:
    def __init__(self, safety: dict[str, Any]) -> None:
        self._limiter = RateLimiter(float(safety.get("max_actions_per_second", 2)))
        self._safety = SafetyGate(safety)

    def perform(self, action: Action) -> None:
        if not self._limiter.allow() or not self._safety.allow():
            return
        if action.kind == ActionType.RETREAT:
            self._tap_key(0x53)  # S placeholder: stop/hold style action for calibration.
        elif action.kind == ActionType.ATTACK_MOVE:
            self._tap_key(0x41)  # A placeholder: attack-move hotkey.
        else:
            return

    def close(self) -> None:
        return

    def _tap_key(self, vk: int) -> None:
        self._key_event(vk, 0)
        time.sleep(0.03)
        self._key_event(vk, 0x0002)

    @staticmethod
    def _key_event(vk: int, flags: int) -> None:
        user32 = ctypes.windll.user32
        user32.keybd_event(vk, 0, flags, 0)


def create_controller(config: dict[str, Any], safety: dict[str, Any]) -> Controller:
    backend = str(config.get("backend", "dry_run")).lower()
    if backend == "dry_run":
        return DryRunController(safety)
    if backend == "serial_hid":
        return SerialHidController(config, safety)
    if backend == "sendinput":
        return SendInputController(safety)
    raise ValueError(f"Unknown input backend: {backend}")
