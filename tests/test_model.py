"""Tests for the pure workspace model."""

import unittest

from extendview.model import WorkspaceModel


class WorkspaceModelTests(unittest.TestCase):
    def test_assign_and_query(self):
        model = WorkspaceModel(3)
        model.assign(10, 0)
        model.assign(11, 1)
        model.assign(12, 0)
        self.assertEqual(model.screen_of(10), 0)
        self.assertEqual(model.screen_of(11), 1)
        self.assertEqual(model.screen_of(999), None)
        self.assertEqual(sorted(model.windows_for(0)), [10, 12])
        self.assertEqual(model.window_count(1), 1)
        self.assertEqual(model.window_count(2), 0)

    def test_move_window_clears_stale_last_active(self):
        model = WorkspaceModel(3)
        model.assign(10, 0)
        model.record_foreground(10)
        self.assertEqual(model.last_active.get(0), 10)
        model.move_window(10, 1)
        self.assertNotIn(0, model.last_active)
        self.assertEqual(model.screen_of(10), 1)

    def test_remove_clears_last_active(self):
        model = WorkspaceModel(3)
        model.assign(10, 2)
        model.record_foreground(10)
        model.remove(10)
        self.assertIsNone(model.screen_of(10))
        self.assertNotIn(2, model.last_active)

    def test_adjacent_stops_at_ends(self):
        model = WorkspaceModel(3)
        model.set_active(0)
        self.assertIsNone(model.adjacent(-1))
        self.assertEqual(model.adjacent(1), 1)
        model.set_active(2)
        self.assertEqual(model.adjacent(-1), 1)
        self.assertIsNone(model.adjacent(1))

    def test_shrink_merges_into_last_remaining_screen(self):
        model = WorkspaceModel(4)
        model.assign(1, 0)
        model.assign(2, 1)
        model.assign(3, 2)
        model.assign(4, 3)
        model.record_foreground(3)
        model.record_foreground(2)
        model.record_foreground(1)
        model.set_active(3)
        model.set_screen_count(2)
        self.assertEqual(model.screen_count, 2)
        self.assertEqual(model.active, 1)
        self.assertEqual(model.screen_of(1), 0)
        self.assertEqual(model.screen_of(2), 1)
        self.assertEqual(model.screen_of(3), 1)
        self.assertEqual(model.screen_of(4), 1)
        # The surviving screen keeps a window that really lives there.
        self.assertEqual(model.last_active.get(1), 2)

    def test_gather_all_moves_windows_and_filters_last_active(self):
        model = WorkspaceModel(3)
        model.assign(1, 0)
        model.assign(2, 1)
        model.assign(3, 2)
        model.record_foreground(1)
        model.set_active(2)
        model.record_foreground(3)
        moved = model.gather_all()
        self.assertEqual(sorted(moved), [1, 2])
        self.assertTrue(all(model.screen_of(h) == 2 for h in (1, 2, 3)))
        self.assertEqual(model.last_active.get(2), 3)
        self.assertNotIn(0, model.last_active)

    def test_prune(self):
        model = WorkspaceModel(2)
        model.assign(1, 0)
        model.assign(2, 0)
        removed = model.prune([2, 3])
        self.assertEqual(removed, [1])
        self.assertEqual(model.all_windows(), [2])


if __name__ == "__main__":
    unittest.main()
