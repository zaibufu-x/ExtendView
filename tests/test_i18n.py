"""Tests for UI translations."""

import unittest

from extendview import i18n


class LanguageNormalizationTests(unittest.TestCase):
    def test_supported_codes_and_aliases(self):
        self.assertEqual(i18n.normalize_language("en"), "en")
        self.assertEqual(i18n.normalize_language("English"), "en")
        self.assertEqual(i18n.normalize_language("zh-CN"), "zh-CN")
        self.assertEqual(i18n.normalize_language("zh_cn"), "zh-CN")
        self.assertEqual(i18n.normalize_language("zh"), "zh-CN")
        self.assertEqual(i18n.normalize_language("简体中文"), "zh-CN")
        self.assertEqual(i18n.normalize_language("  ZH-Hans "), "zh-CN")

    def test_unknown_or_non_string_falls_back_to_default(self):
        self.assertEqual(i18n.normalize_language("fr"), "en")
        self.assertEqual(i18n.normalize_language(None), "en")
        self.assertEqual(i18n.normalize_language(123), "en")
        self.assertEqual(i18n.normalize_language(""), "en")


class TranslationTests(unittest.TestCase):
    def test_every_language_defines_the_same_keys(self):
        en_keys = set(i18n.STRINGS["en"])
        for code in i18n.LANGUAGES:
            self.assertIn(code, i18n.STRINGS)
            self.assertEqual(
                set(i18n.STRINGS[code]), en_keys, f"key mismatch for {code}"
            )

    def test_no_string_is_empty(self):
        for code, table in i18n.STRINGS.items():
            for key, value in table.items():
                self.assertTrue(value.strip(), f"empty translation {code}:{key}")

    def test_translate_english_and_chinese(self):
        self.assertEqual(
            i18n.translate("toast.screen", "en", active=2, count=3),
            "Screen 2 of 3",
        )
        self.assertEqual(
            i18n.translate("toast.screen", "zh-CN", active=2, count=3),
            "屏幕 2 / 3",
        )
        self.assertEqual(i18n.translate("tray.gather", "en"), "Move All Windows Here")
        self.assertEqual(i18n.translate("tray.gather", "zh-CN"), "将所有窗口移到当前屏")
        self.assertEqual(i18n.translate("settings.save", "zh"), "保存并应用")

    def test_unknown_language_and_missing_key_fall_back(self):
        self.assertEqual(i18n.translate("settings.close", "fr"), "Close")
        self.assertEqual(i18n.translate("missing.key", "zh-CN"), "missing.key")

    def test_window_unit(self):
        self.assertEqual(i18n.window_unit(1, "en"), "1 window")
        self.assertEqual(i18n.window_unit(4, "en"), "4 windows")
        self.assertEqual(i18n.window_unit(0, "en"), "0 windows")
        self.assertEqual(i18n.window_unit(1, "zh-CN"), "1 个窗口")
        self.assertEqual(i18n.window_unit(4, "zh-CN"), "4 个窗口")

    def test_templates_format_for_their_placeholders(self):
        for key in ("toast.screen", "toast.detail", "ui.header", "ui.status",
                    "settings.edge_zone_hint", "settings.settle_hint"):
            for code in i18n.LANGUAGES:
                text = i18n.translate(key, code)
                self.assertIn("{", text, f"{code}:{key} lost its placeholders")
                # Missing parameters must not raise; the raw template is returned.
                self.assertEqual(i18n.translate(key, code, __unknown__=1), text)


if __name__ == "__main__":
    unittest.main()
