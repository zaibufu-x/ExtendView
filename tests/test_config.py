"""Tests for configuration loading, normalization and persistence."""

import json
import tempfile
import unittest
from pathlib import Path

from extendview.config import Config


class ConfigTests(unittest.TestCase):
    def test_defaults(self):
        cfg = Config()
        self.assertEqual(cfg.screen_count, 3)
        self.assertEqual(cfg.edge_zone_px, 2)
        self.assertEqual(cfg.cursor_landing_margin_px, 32)
        self.assertTrue(cfg.show_toast)
        self.assertTrue(cfg.hotkeys_enabled)
        self.assertEqual(cfg.settle_time_ms, 20)
        self.assertEqual(cfg.language, "en")
        self.assertEqual(cfg.theme, "system")

    def test_normalization_clamps_values(self):
        cfg = Config(
            screen_count=99,
            edge_zone_px=-5,
            cursor_landing_margin_px=10000,
            toast_duration_ms=1,
        ).normalized()
        self.assertEqual(cfg.screen_count, 9)
        self.assertEqual(cfg.edge_zone_px, 1)
        self.assertEqual(cfg.cursor_landing_margin_px, 600)
        self.assertEqual(cfg.toast_duration_ms, 200)

        cfg = Config(screen_count=0, edge_zone_px=999, cursor_landing_margin_px=0).normalized()
        self.assertEqual(cfg.screen_count, 2)
        self.assertEqual(cfg.edge_zone_px, 32)
        self.assertGreaterEqual(cfg.cursor_landing_margin_px, cfg.edge_zone_px + 2)

        self.assertEqual(Config(settle_time_ms=-10).normalized().settle_time_ms, 0)
        self.assertEqual(Config(settle_time_ms=99999).normalized().settle_time_ms, 1000)
        self.assertEqual(Config(settle_time_ms="bad").normalized().settle_time_ms, 20)
        self.assertEqual(Config(language="zh").normalized().language, "zh-CN")
        self.assertEqual(Config(language="zh-CN").normalized().language, "zh-CN")
        self.assertEqual(Config(language="简体中文").normalized().language, "zh-CN")
        self.assertEqual(Config(language="fr").normalized().language, "en")
        self.assertEqual(Config(theme="dark").normalized().theme, "dark")
        self.assertEqual(Config(theme="浅色").normalized().theme, "light")
        self.assertEqual(Config(theme="auto").normalized().theme, "system")
        self.assertEqual(Config(theme="跟随系统").normalized().theme, "system")
        self.assertEqual(Config(theme="neon").normalized().theme, "system")

    def test_from_dict_coerces_strings_and_ignores_unknown_keys(self):
        cfg = Config.from_dict(
            {
                "screen_count": "4",
                "edge_zone_px": "3",
                "cursor_landing_margin_px": "40",
                "show_toast": "false",
                "hotkeys_enabled": "off",
                "settle_time_ms": "250",
                "unknown": "ignored",
            }
        )
        self.assertEqual(cfg.screen_count, 4)
        self.assertEqual(cfg.edge_zone_px, 3)
        self.assertEqual(cfg.cursor_landing_margin_px, 40)
        self.assertFalse(cfg.show_toast)
        self.assertFalse(cfg.hotkeys_enabled)
        self.assertEqual(cfg.settle_time_ms, 250)

    def test_from_dict_bad_types_fall_back_to_defaults(self):
        cfg = Config.from_dict("not a dict")
        self.assertEqual(cfg, Config())
        cfg = Config.from_dict({"screen_count": "abc", "edge_zone_px": None})
        self.assertEqual(cfg.screen_count, 3)
        self.assertEqual(cfg.edge_zone_px, 2)

    def test_save_and_load_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "config.json"
            cfg = Config(
                screen_count=5,
                edge_zone_px=4,
                cursor_landing_margin_px=48,
                show_toast=False,
                toast_duration_ms=1500,
                hotkeys_enabled=False,
            )
            cfg.save(path)
            self.assertEqual(Config.load(path), cfg)

    def test_load_missing_or_corrupt_file_returns_defaults(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "missing.json"
            self.assertEqual(Config.load(path), Config())
            path.write_text("{not json", encoding="utf-8")
            self.assertEqual(Config.load(path), Config())
            path.write_text(json.dumps([1, 2, 3]), encoding="utf-8")
            self.assertEqual(Config.load(path), Config())


if __name__ == "__main__":
    unittest.main()
