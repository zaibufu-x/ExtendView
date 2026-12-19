"""Persistent user settings for ExtendView."""

from __future__ import annotations

import json
import logging
from dataclasses import asdict, dataclass, fields
from pathlib import Path
from typing import Any

from .i18n import DEFAULT_LANGUAGE, normalize_language
from .storage import atomic_write_json
from .theme import DEFAULT_THEME, normalize_theme

log = logging.getLogger(__name__)

MIN_SCREEN_COUNT = 2
MAX_SCREEN_COUNT = 9
MIN_EDGE_ZONE_PX = 1
MAX_EDGE_ZONE_PX = 32
MIN_LANDING_MARGIN_PX = 4
MAX_LANDING_MARGIN_PX = 600
MIN_TOAST_MS = 200
MAX_TOAST_MS = 10_000
MIN_SETTLE_MS = 0
MAX_SETTLE_MS = 1000


def _to_int(value: Any, default: int) -> int:
    if isinstance(value, bool):
        return int(value)
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _to_bool(value: Any, default: bool) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    if isinstance(value, str):
        lowered = value.strip().lower()
        if lowered in {"true", "yes", "on", "1"}:
            return True
        if lowered in {"false", "no", "off", "0"}:
            return False
    return default


def _clamp(value: int, low: int, high: int) -> int:
    return max(low, min(high, value))


@dataclass
class Config:
    """User-tunable options. All sizes are physical screen pixels."""

    screen_count: int = 3
    edge_zone_px: int = 2
    cursor_landing_margin_px: int = 32
    show_toast: bool = True
    toast_duration_ms: int = 1100
    hotkeys_enabled: bool = True
    # After a switch, residual hand motion (a fast swipe) would otherwise carry
    # the pointer across the new screen. For this many milliseconds pointer
    # movement is ignored so the cursor stays at the landing point.
    settle_time_ms: int = 20
    # Interface language ("en" or "zh-CN"; see i18n.py).
    language: str = DEFAULT_LANGUAGE
    # Color theme: "system", "light" or "dark" (see theme.py).
    theme: str = DEFAULT_THEME

    def normalized(self) -> "Config":
        """Return a copy with every field coerced and clamped to safe limits."""
        screen_count = _clamp(
            _to_int(self.screen_count, 3), MIN_SCREEN_COUNT, MAX_SCREEN_COUNT
        )
        edge_zone = _clamp(
            _to_int(self.edge_zone_px, 2), MIN_EDGE_ZONE_PX, MAX_EDGE_ZONE_PX
        )
        margin = _clamp(
            _to_int(self.cursor_landing_margin_px, 32),
            MIN_LANDING_MARGIN_PX,
            MAX_LANDING_MARGIN_PX,
        )
        # The cursor must land strictly inside the trigger zone, otherwise it
        # would immediately bounce back to the previous screen.
        margin = _clamp(max(margin, edge_zone + 2), MIN_LANDING_MARGIN_PX, MAX_LANDING_MARGIN_PX)
        toast_ms = _clamp(
            _to_int(self.toast_duration_ms, 1100), MIN_TOAST_MS, MAX_TOAST_MS
        )
        settle_ms = _clamp(
            _to_int(self.settle_time_ms, 20), MIN_SETTLE_MS, MAX_SETTLE_MS
        )
        return Config(
            screen_count=screen_count,
            edge_zone_px=edge_zone,
            cursor_landing_margin_px=margin,
            show_toast=_to_bool(self.show_toast, True),
            toast_duration_ms=toast_ms,
            hotkeys_enabled=_to_bool(self.hotkeys_enabled, True),
            settle_time_ms=settle_ms,
            language=normalize_language(self.language),
            theme=normalize_theme(self.theme),
        )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Any) -> "Config":
        if not isinstance(data, dict):
            return cls()
        defaults = cls()
        values: dict[str, Any] = {}
        for field in fields(cls):
            values[field.name] = data.get(field.name, getattr(defaults, field.name))
        return cls(**values).normalized()

    def save(self, path: Path) -> None:
        atomic_write_json(path, self.to_dict())

    @classmethod
    def load(cls, path: Path) -> "Config":
        try:
            raw = path.read_text(encoding="utf-8")
        except FileNotFoundError:
            return cls()
        except OSError:
            log.warning("Could not read config %s; using defaults", path, exc_info=True)
            return cls()
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            log.warning("Config %s is not valid JSON; using defaults", path)
            return cls()
        return cls.from_dict(data)
