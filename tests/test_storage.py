"""Tests for atomic JSON storage."""

import json
import tempfile
import threading
import time
import unittest
from pathlib import Path

from extendview.storage import atomic_write_json


class StorageTests(unittest.TestCase):
    def test_atomic_write_creates_and_replaces(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "sub" / "data.json"
            atomic_write_json(path, {"value": 1})
            self.assertEqual(json.loads(path.read_text(encoding="utf-8")), {"value": 1})
            atomic_write_json(path, {"value": 2, "text": "中文"})
            self.assertEqual(
                json.loads(path.read_text(encoding="utf-8")),
                {"value": 2, "text": "中文"},
            )
            self.assertFalse(path.with_name(path.name + ".tmp").exists())

    def test_replace_retries_while_reader_briefly_holds_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "state.json"
            path.write_text('{"value": 1}', encoding="utf-8")
            blocker = open(path, "rb")
            try:
                def release():
                    time.sleep(0.08)
                    blocker.close()

                thread = threading.Thread(target=release)
                thread.start()
                atomic_write_json(path, {"value": 2})
                thread.join(timeout=2)
            finally:
                if not blocker.closed:
                    blocker.close()
            self.assertEqual(json.loads(path.read_text(encoding="utf-8")), {"value": 2})

    def test_replace_raises_when_file_stays_locked(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "state.json"
            path.write_text('{"value": 1}', encoding="utf-8")
            with open(path, "rb"):
                with self.assertRaises(OSError):
                    atomic_write_json(path, {"value": 2})
            self.assertFalse(path.with_name(path.name + ".tmp").exists())
            # The original file is left untouched and readable afterwards.
            self.assertEqual(json.loads(path.read_text(encoding="utf-8")), {"value": 1})


if __name__ == "__main__":
    unittest.main()
