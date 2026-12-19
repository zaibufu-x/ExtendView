"""Tests for the edge-detection state machine and landing geometry."""

import unittest

from extendview.edges import EdgeDetector, landing_point
from extendview.geometry import Rect

MONITOR = Rect(0, 0, 1920, 1080)


class LandingPointTests(unittest.TestCase):
    def test_right_switch_lands_near_left_edge(self):
        self.assertEqual(landing_point(MONITOR, +1, 32, 500), (32, 500))

    def test_left_switch_lands_near_right_edge(self):
        self.assertEqual(landing_point(MONITOR, -1, 32, 500), (1920 - 1 - 32, 500))

    def test_margin_is_clamped_and_y_preserved(self):
        # A huge margin may not push the cursor past the middle of the screen.
        self.assertEqual(landing_point(MONITOR, +1, 5000, 5000), (959, 1079))

    def test_offset_monitor(self):
        monitor = Rect(100, 50, 900, 650)
        self.assertEqual(landing_point(monitor, +1, 20, 100), (120, 100))
        self.assertEqual(landing_point(monitor, -1, 20, 100), (879, 100))


class EdgeDetectorTests(unittest.TestCase):
    def setUp(self):
        self.detector = EdgeDetector(edge_zone_px=2, landing_margin_px=32)

    def tick(self, pos, lmb=False, other=False, caption=None, paused=False, drag_candidate=None):
        return self.detector.tick(
            pos=pos,
            monitor=MONITOR,
            lmb_down=lmb,
            other_down=other,
            caption_at_point=caption,
            paused=paused,
            drag_candidate=drag_candidate,
        )

    def test_zone_boundaries(self):
        self.assertEqual(self.detector.edge_at((0, 500), MONITOR), -1)
        self.assertEqual(self.detector.edge_at((1, 500), MONITOR), -1)
        self.assertEqual(self.detector.edge_at((2, 500), MONITOR), 0)
        self.assertEqual(self.detector.edge_at((1917, 500), MONITOR), 0)
        self.assertEqual(self.detector.edge_at((1918, 500), MONITOR), 1)
        self.assertEqual(self.detector.edge_at((1919, 500), MONITOR), 1)
        self.assertEqual(self.detector.edge_at((-5, 500), MONITOR), 0)
        self.assertEqual(self.detector.edge_at((500, 1080), MONITOR), 0)

    def test_plain_edge_hit_triggers_once(self):
        event = self.tick((1919, 500))
        self.assertIsNotNone(event)
        self.assertEqual((event.kind, event.direction, event.window), ("switch", 1, None))
        # Still resting on the edge: no repeat.
        self.assertIsNone(self.tick((1919, 500)))
        self.assertIsNone(self.tick((1918, 500)))
        # Leaving the edge re-arms.
        self.assertIsNone(self.tick((1900, 500)))
        event = self.tick((1918, 500))
        self.assertIsNotNone(event)
        self.assertEqual(event.direction, 1)

    def test_left_edge(self):
        event = self.tick((0, 300))
        self.assertIsNotNone(event)
        self.assertEqual((event.kind, event.direction), ("switch", -1))

    def test_recording_inside_after_diverting_event_stays_armed(self):
        # Simulate a switch: the controller warps the pointer inside; next tick re-arms.
        self.assertIsNotNone(self.tick((1919, 500)))
        self.assertIsNone(self.tick((1900, 500)))
        self.assertIsNotNone(self.tick((0, 500)))

    def test_press_started_on_edge_never_triggers(self):
        event = self.tick((1919, 500), lmb=True, caption=lambda x, y: 42)
        self.assertIsNone(event)
        # Even while staying there with the button down nothing happens.
        self.assertIsNone(self.tick((1919, 500), lmb=True, caption=lambda x, y: 42))
        # After release it still needs a fresh approach.
        self.assertIsNone(self.tick((1919, 500), lmb=False))
        self.assertIsNone(self.tick((1900, 500)))
        self.assertIsNotNone(self.tick((1919, 500)))

    def test_left_button_drag_on_caption_triggers_drag_event(self):
        calls = []

        def caption(x, y):
            calls.append((x, y))
            return 777

        # Press on a title bar inside the screen.
        self.assertIsNone(self.tick((500, 100), lmb=True, caption=caption))
        self.assertEqual(calls, [(500, 100)])
        # Drag to the right edge.
        event = self.tick((1919, 100), lmb=True, caption=caption)
        self.assertIsNotNone(event)
        self.assertEqual((event.kind, event.direction, event.window), ("drag", 1, 777))
        # The caption probe is not consulted again while the button stays down.
        self.assertEqual(calls, [(500, 100)])

    def test_left_button_drag_on_client_area_is_ignored(self):
        def caption(x, y):
            return None

        self.assertIsNone(self.tick((500, 300), lmb=True, caption=caption))
        event = self.tick((1919, 300), lmb=True, caption=caption)
        self.assertIsNone(event)
        # Releasing at the edge and moving away/back does switch normally.
        self.assertIsNone(self.tick((1919, 300), lmb=False))
        self.assertIsNone(self.tick((1000, 300)))
        event = self.tick((1919, 300))
        self.assertIsNotNone(event)
        self.assertEqual(event.kind, "switch")

    def test_drag_candidate_confirmed_later_in_the_press(self):
        # Press in the client area: no caption hit from WM_NCHITTEST.
        self.assertIsNone(self.tick((500, 300), lmb=True, caption=lambda x, y: None))
        # The caller later confirms the window is following the pointer.
        self.assertIsNone(self.tick((520, 300), lmb=True, caption=None, drag_candidate=888))
        event = self.tick((1919, 300), lmb=True, caption=None, drag_candidate=888)
        self.assertIsNotNone(event)
        self.assertEqual((event.kind, event.direction, event.window), ("drag", 1, 888))

    def test_drag_candidate_ignored_after_release(self):
        self.assertIsNone(self.tick((500, 300), lmb=True, caption=lambda x, y: None))
        self.assertIsNone(self.tick((520, 300), lmb=False, drag_candidate=999))
        event = self.tick((1919, 300))
        self.assertIsNotNone(event)
        self.assertEqual((event.kind, event.window), ("switch", None))

    def test_caption_hit_wins_over_later_candidate(self):
        self.assertIsNone(self.tick((500, 100), lmb=True, caption=lambda x, y: 42))
        event = self.tick((1919, 100), lmb=True, caption=None, drag_candidate=999)
        self.assertEqual((event.kind, event.window), ("drag", 42))

    def test_late_confirmed_drag_while_waiting_at_edge(self):
        # Press in the client area, then reach the edge before the window has
        # been confirmed as dragged (custom chrome, one-tick latency).
        self.assertIsNone(self.tick((500, 300), lmb=True, caption=lambda x, y: None))
        self.assertIsNone(self.tick((1919, 300), lmb=True, caption=None))
        # The confirmation arrives while the button is still held at the edge.
        event = self.tick((1919, 300), lmb=True, caption=None, drag_candidate=777)
        self.assertIsNotNone(event)
        self.assertEqual((event.kind, event.direction, event.window), ("drag", 1, 777))
        # No repeats while the drag stays on the edge.
        self.assertIsNone(self.tick((1919, 300), lmb=True, caption=None, drag_candidate=777))
        # After release, a fresh approach is still required for a plain switch.
        self.assertIsNone(self.tick((1919, 300), lmb=False))
        self.assertIsNone(self.tick((1900, 300)))
        self.assertEqual(self.tick((1919, 300)).kind, "switch")

    def test_pending_drag_is_dropped_when_button_released(self):
        self.assertIsNone(self.tick((500, 300), lmb=True, caption=lambda x, y: None))
        self.assertIsNone(self.tick((1919, 300), lmb=True, caption=None))
        # Released before any confirmation: nothing happens at the edge.
        self.assertIsNone(self.tick((1919, 300), lmb=False, drag_candidate=777))
        self.assertIsNone(self.tick((1919, 300)))
        self.assertIsNone(self.tick((1900, 300)))
        event = self.tick((1919, 300))
        self.assertIsNotNone(event)
        self.assertEqual((event.kind, event.window), ("switch", None))

    def test_drag_requires_fresh_approach_after_switch(self):
        event = self.tick((500, 100), lmb=True, caption=lambda x, y: 5)
        self.assertIsNone(event)
        event = self.tick((1919, 100), lmb=True, caption=lambda x, y: 5)
        self.assertEqual(event.kind, "drag")
        # Controller warps to the left edge interior. Next tick re-arms.
        self.assertIsNone(self.tick((32, 100), lmb=True, caption=None))
        event = self.tick((0, 100), lmb=True, caption=None)
        self.assertIsNotNone(event)
        self.assertEqual((event.kind, event.direction, event.window), ("drag", -1, 5))
        # Release and verify candidate is forgotten.
        self.assertIsNone(self.tick((1, 100), lmb=False))
        self.assertIsNone(self.tick((500, 100)))
        self.assertIsNone(self.tick((0, 100), lmb=True, caption=lambda x, y: None))
        self.assertIsNone(self.tick((500, 100), lmb=False))
        event = self.tick((0, 100))
        self.assertEqual(event.kind, "switch")

    def test_other_buttons_suppress_switching_and_disarm(self):
        event = self.tick((1919, 500), other=True)
        self.assertIsNone(event)
        # Releasing while still on the edge must not trigger.
        self.assertIsNone(self.tick((1919, 500)))
        self.assertIsNone(self.tick((1500, 500)))
        self.assertIsNotNone(self.tick((1919, 500)))

    def test_other_button_pressed_inside_then_dragged_to_edge(self):
        self.assertIsNone(self.tick((500, 500)))
        # Holding another button while reaching the edge does not switch.
        self.assertIsNone(self.tick((1919, 500), other=True))
        # Leaving re-arms, but re-entering while the button is still held
        # suppresses and disarms again.
        self.assertIsNone(self.tick((1900, 500), other=True))
        self.assertIsNone(self.tick((1919, 500), other=True))
        # Releasing on the edge still does not switch; a fresh approach does.
        self.assertIsNone(self.tick((1919, 500)))
        self.assertIsNone(self.tick((1900, 500)))
        event = self.tick((1919, 500))
        self.assertIsNotNone(event)
        self.assertEqual(event.kind, "switch")

    def test_paused_blocks_and_disarms(self):
        self.assertIsNone(self.tick((1919, 500), paused=True))
        self.assertIsNone(self.tick((1900, 500), paused=True))
        self.assertIsNone(self.tick((1919, 500), paused=True))
        # Unpausing while the pointer still rests on the edge does not trigger.
        self.assertIsNone(self.tick((1919, 500), paused=False))
        self.assertIsNone(self.tick((1500, 500)))
        self.assertIsNotNone(self.tick((1919, 500)))

    def test_manual_disarm_requires_leaving_edge(self):
        self.detector.disarm()
        self.assertIsNone(self.tick((1919, 500)))
        self.assertIsNone(self.tick((1500, 500)))
        self.assertIsNotNone(self.tick((1919, 500)))

    def test_cursor_off_monitor_does_not_trigger(self):
        self.assertIsNone(self.tick((5000, 500)))
        self.assertIsNone(self.tick((-1, 500)))
        self.assertIsNone(self.tick((500, 2000)))


if __name__ == "__main__":
    unittest.main()
