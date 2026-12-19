"""Tests for theme normalization, system detection and palettes."""

import unittest
from unittest import mock

from extendview import theme


class ThemeNormalizationTests(unittest.TestCase):
    def test_codes_and_aliases(self):
        self.assertEqual(theme.normalize_theme("system"), "system")
        self.assertEqual(theme.normalize_theme("auto"), "system")
        self.assertEqual(theme.normalize_theme("跟随系统"), "system")
        self.assertEqual(theme.normalize_theme("light"), "light")
        self.assertEqual(theme.normalize_theme("LIGHT"), "light")
        self.assertEqual(theme.normalize_theme("浅色"), "light")
        self.assertEqual(theme.normalize_theme("dark"), "dark")
        self.assertEqual(theme.normalize_theme(" 深色 "), "dark")

    def test_unknown_or_non_string_falls_back_to_system(self):
        self.assertEqual(theme.normalize_theme("blue"), "system")
        self.assertEqual(theme.normalize_theme(None), "system")
        self.assertEqual(theme.normalize_theme(1), "system")


class EffectiveThemeTests(unittest.TestCase):
    def test_explicit_modes_ignore_system(self):
        with mock.patch.object(theme, "system_prefers_dark", return_value=True):
            self.assertEqual(theme.effective_theme("light"), "light")
            self.assertTrue(theme.is_dark("light") is False)
        with mock.patch.object(theme, "system_prefers_dark", return_value=False):
            self.assertEqual(theme.effective_theme("dark"), "dark")
            self.assertTrue(theme.is_dark("dark"))

    def test_system_mode_tracks_windows_setting(self):
        with mock.patch.object(theme, "system_prefers_dark", return_value=True):
            self.assertEqual(theme.effective_theme("system"), "dark")
            self.assertTrue(theme.is_dark("system"))
        with mock.patch.object(theme, "system_prefers_dark", return_value=False):
            self.assertEqual(theme.effective_theme("system"), "light")
            self.assertFalse(theme.is_dark("system"))


class PaletteTests(unittest.TestCase):
    def test_palettes_have_all_required_colors(self):
        required = {
            "tooltip": {"bg", "fg", "border"},
            "toast": {"panel", "border", "accent", "text", "muted"},
            "settings": {
                "bg", "fg", "muted", "border", "title", "subtitle", "accent",
                "good", "bad", "info", "field_bg", "field_fg", "button_bg",
                "button_hover", "button_pressed", "select_bg", "select_fg",
                "arrow", "disabled",
            },
        }
        tables = {
            "tooltip": theme.TOOLTIP_PALETTES,
            "toast": theme.TOAST_PALETTES,
            "settings": theme.SETTINGS_PALETTES,
        }
        for name, table in tables.items():
            self.assertEqual(set(table), {"light", "dark"})
            for mode, palette in table.items():
                self.assertTrue(
                    required[name] <= set(palette),
                    f"{name}/{mode} missing {required[name] - set(palette)}",
                )
                for key, value in palette.items():
                    self.assertRegex(value, r"^#[0-9a-fA-F]{6}$", f"{name}/{mode}/{key}")

    def test_light_and_dark_are_different(self):
        for table in (theme.TOOLTIP_PALETTES, theme.TOAST_PALETTES, theme.SETTINGS_PALETTES):
            self.assertNotEqual(table["light"]["bg" if "bg" in table["light"] else "panel"],
                                table["dark"]["bg" if "bg" in table["dark"] else "panel"])


if __name__ == "__main__":
    unittest.main()
