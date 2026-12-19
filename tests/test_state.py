"""Tests for session state persistence."""

import json
import tempfile
import unittest
from pathlib import Path

from extendview.state import SessionState, StateEntry, load_state, save_state


class StateTests(unittest.TestCase):
    def test_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "state.json"
            state = SessionState(
                active_screen=1,
                screen_count=3,
                entries=(
                    StateEntry(hwnd=100, pid=7, cls="Chrome_WidgetWin_1", screen=0, hidden=True),
                    StateEntry(hwnd=200, pid=8, cls="Notepad", screen=1, hidden=False),
                ),
            )
            save_state(path, state)
            self.assertEqual(load_state(path), state)

    def test_missing_or_corrupt_returns_none(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "state.json"
            self.assertIsNone(load_state(path))
            path.write_text("garbage", encoding="utf-8")
            self.assertIsNone(load_state(path))
            path.write_text("[]", encoding="utf-8")
            self.assertIsNone(load_state(path))

    def test_wrong_version_is_ignored(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "state.json"
            path.write_text(
                json.dumps({"version": 999, "active_screen": 0, "screen_count": 3, "entries": []}),
                encoding="utf-8",
            )
            self.assertIsNone(load_state(path))

    def test_malformed_entries_are_skipped(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "state.json"
            payload = {
                "version": 1,
                "active_screen": 1,
                "screen_count": 3,
                "entries": [
                    {"hwnd": 10, "pid": 5, "cls": "Test", "screen": 0, "hidden": True},
                    {"hwnd": "bad", "pid": 5, "cls": "Test", "screen": 0},
                    "nonsense",
                    {"hwnd": 0, "pid": 5, "cls": "Test", "screen": 0},
                    {"hwnd": 11, "pid": 5, "cls": "", "screen": 0},
                    {"hwnd": 12, "pid": 6, "cls": "Other", "screen": 2, "hidden": 0},
                ],
            }
            path.write_text(json.dumps(payload), encoding="utf-8")
            state = load_state(path)
            self.assertIsNotNone(state)
            self.assertEqual(state.active_screen, 1)
            self.assertEqual(len(state.entries), 2)
            self.assertEqual(state.entries[0].hwnd, 10)
            self.assertEqual(state.entries[1].hwnd, 12)
            self.assertFalse(state.entries[1].hidden)

    def test_invalid_top_level_fields(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "state.json"
            path.write_text(
                json.dumps({"version": 1, "active_screen": 0, "screen_count": 0, "entries": []}),
                encoding="utf-8",
            )
            self.assertIsNone(load_state(path))


if __name__ == "__main__":
    unittest.main()
