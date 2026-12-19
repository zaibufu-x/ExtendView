"""Theme modes, Windows light/dark detection and UI color palettes."""

from __future__ import annotations

import sys

DEFAULT_THEME = "system"
THEME_MODES = ("system", "light", "dark")

_THEME_ALIASES = {
    "system": "system",
    "auto": "system",
    "os": "system",
    "跟随系统": "system",
    "light": "light",
    "浅色": "light",
    "dark": "dark",
    "深色": "dark",
}


def normalize_theme(value: object) -> str:
    """Map a config value to ``"system"``, ``"light"`` or ``"dark"``."""
    if isinstance(value, str):
        return _THEME_ALIASES.get(value.strip().lower(), DEFAULT_THEME)
    return DEFAULT_THEME


def system_prefers_dark() -> bool:
    """True when Windows is configured to use dark mode for applications."""
    if sys.platform != "win32":
        return False
    try:
        import winreg

        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize",
        ) as key:
            value, _ = winreg.QueryValueEx(key, "AppsUseLightTheme")
        return int(value) == 0
    except (OSError, ValueError):
        return False


def effective_theme(mode: object) -> str:
    """Resolve ``"system"`` to the current Windows mode; pass light/dark through."""
    normalized = normalize_theme(mode)
    if normalized == "system":
        return "dark" if system_prefers_dark() else "light"
    return normalized


def is_dark(mode: object) -> bool:
    return effective_theme(mode) == "dark"


TOOLTIP_PALETTES: dict[str, dict[str, str]] = {
    "light": {"bg": "#ffffff", "fg": "#1f2937", "border": "#94a3b8"},
    "dark": {"bg": "#1f2937", "fg": "#f9fafb", "border": "#4b5563"},
}

TOAST_PALETTES: dict[str, dict[str, str]] = {
    "light": {
        "panel": "#ffffff",
        "border": "#cbd5e1",
        "accent": "#0284c7",
        "text": "#0f172a",
        "muted": "#64748b",
    },
    "dark": {
        "panel": "#0f172a",
        "border": "#334155",
        "accent": "#38bdf8",
        "text": "#f8fafc",
        "muted": "#94a3b8",
    },
}

SETTINGS_PALETTES: dict[str, dict[str, str]] = {
    "light": {
        "bg": "#f0f0f0",
        "fg": "#111827",
        "muted": "#6b7280",
        "border": "#c8c8c8",
        "title": "#111827",
        "subtitle": "#4b5563",
        "accent": "#1d4ed8",
        "good": "#047857",
        "bad": "#b91c1c",
        "info": "#2563eb",
        # Only used by the custom (clam) styling path; kept complete for tests.
        "field_bg": "#ffffff",
        "field_fg": "#111827",
        "button_bg": "#e5e5e5",
        "button_hover": "#d9d9d9",
        "button_pressed": "#cccccc",
        "select_bg": "#2563eb",
        "select_fg": "#ffffff",
        "arrow": "#111827",
        "disabled": "#9ca3af",
    },
    "dark": {
        "bg": "#1e1f22",
        "fg": "#e5e7eb",
        "muted": "#9ca3af",
        "border": "#3f3f46",
        "title": "#f9fafb",
        "subtitle": "#a1a1aa",
        "accent": "#60a5fa",
        "good": "#34d399",
        "bad": "#f87171",
        "info": "#60a5fa",
        "field_bg": "#2b2c31",
        "field_fg": "#f3f4f6",
        "button_bg": "#34353b",
        "button_hover": "#404148",
        "button_pressed": "#4a4b53",
        "select_bg": "#2563eb",
        "select_fg": "#ffffff",
        "arrow": "#e5e7eb",
        "disabled": "#71717a",
    },
}
