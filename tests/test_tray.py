"""Tests for the native tray module (structure layout and command mapping)."""

import ctypes
import types
import unittest

from extendview import ui_tray


class TrayDataTests(unittest.TestCase):
    def test_notify_icon_data_matches_win32_layout(self):
        # NOTIFYICONDATAW is 976 bytes on 64-bit Windows (Vista+ layout).
        # A wrong layout makes Shell_NotifyIconW silently fail at runtime.
        if ctypes.sizeof(ctypes.c_void_p) == 8:
            self.assertEqual(ctypes.sizeof(ui_tray.NOTIFYICONDATAW), 976)

    def test_icon_asset_is_bundled(self):
        self.assertTrue(ui_tray.ICON_PATH.exists(), ui_tray.ICON_PATH)
        self.assertGreater(ui_tray.ICON_PATH.stat().st_size, 1000)

    def test_command_actions(self):
        self.assertEqual(
            set(ui_tray.COMMAND_ACTIONS),
            {
                ui_tray.CMD_PREV,
                ui_tray.CMD_NEXT,
                ui_tray.CMD_PAUSE,
                ui_tray.CMD_GATHER,
                ui_tray.CMD_SETTINGS,
                ui_tray.CMD_QUIT,
            },
        )
        self.assertEqual(
            set(ui_tray.COMMAND_ACTIONS.values()),
            {"prev", "next", "toggle_pause", "gather", "settings", "quit"},
        )
        self.assertNotIn(ui_tray.CMD_HEADER, ui_tray.COMMAND_ACTIONS)

    def test_handle_command_posts_action(self):
        posted = []
        dummy = types.SimpleNamespace(_post_action=posted.append)
        for command in (ui_tray.CMD_PREV, ui_tray.CMD_NEXT, ui_tray.CMD_PAUSE,
                        ui_tray.CMD_GATHER, ui_tray.CMD_SETTINGS, ui_tray.CMD_QUIT):
            ui_tray.TrayIcon._handle_command(dummy, command)
        ui_tray.TrayIcon._handle_command(dummy, ui_tray.CMD_HEADER)
        ui_tray.TrayIcon._handle_command(dummy, 999)
        self.assertEqual(posted, ["prev", "next", "toggle_pause", "gather", "settings", "quit"])


if __name__ == "__main__":
    unittest.main()
