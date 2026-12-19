"""Persisted window-to-screen assignments used for crash recovery and resume."""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from pathlib import Path

from .storage import atomic_write_json

log = logging.getLogger(__name__)

STATE_VERSION = 1


@dataclass(frozen=True)
class StateEntry:
    hwnd: int
    pid: int
    cls: str
    screen: int
    hidden: bool


@dataclass(frozen=True)
class SessionState:
    active_screen: int
    screen_count: int
    entries: tuple[StateEntry, ...]


def save_state(path: Path, state: SessionState) -> None:
    payload = {
        "version": STATE_VERSION,
        "active_screen": state.active_screen,
        "screen_count": state.screen_count,
        "entries": [
            {
                "hwnd": entry.hwnd,
                "pid": entry.pid,
                "cls": entry.cls,
                "screen": entry.screen,
                "hidden": entry.hidden,
            }
            for entry in state.entries
        ],
    }
    atomic_write_json(path, payload)


def load_state(path: Path) -> SessionState | None:
    """Read a state file; return ``None`` if missing, stale or malformed."""
    try:
        raw = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return None
    except OSError:
        log.warning("Could not read state file %s", path, exc_info=True)
        return None
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        log.warning("State file %s is not valid JSON; ignoring it", path)
        return None
    if not isinstance(data, dict):
        return None
    if data.get("version") != STATE_VERSION:
        return None

    entries: list[StateEntry] = []
    raw_entries = data.get("entries")
    if isinstance(raw_entries, list):
        for item in raw_entries:
            entry = _parse_entry(item)
            if entry is not None:
                entries.append(entry)

    try:
        active_screen = int(data.get("active_screen", 0))
        screen_count = int(data.get("screen_count", 0))
    except (TypeError, ValueError):
        return None
    if screen_count < 1:
        return None
    return SessionState(
        active_screen=active_screen,
        screen_count=screen_count,
        entries=tuple(entries),
    )


def _parse_entry(item: object) -> StateEntry | None:
    if not isinstance(item, dict):
        return None
    try:
        hwnd = int(item["hwnd"])
        pid = int(item["pid"])
        cls = str(item["cls"])
        screen = int(item["screen"])
        hidden = bool(item.get("hidden", False))
    except (KeyError, TypeError, ValueError):
        return None
    if hwnd <= 0 or pid <= 0 or not cls:
        return None
    return StateEntry(hwnd=hwnd, pid=pid, cls=cls, screen=screen, hidden=hidden)
