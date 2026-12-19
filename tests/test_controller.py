"""Controller tests driven by an in-memory fake backend (no Win32 involved)."""

import json
import tempfile
import unittest
from dataclasses import dataclass, field
from pathlib import Path

from extendview.config import Config
from extendview.controller import Controller
from extendview.geometry import Rect
from extendview.state import SessionState, StateEntry, save_state

MONITOR = Rect(0, 0, 1920, 1080)


@dataclass
class FakeWindow:
    hwnd: int
    pid: int
    cls: str
    owner: int = 0
    visible: bool = True
    minimized: bool = False
    hide_refused: bool = False
    caption_hit: bool = True
    rect: Rect = field(default_factory=lambda: Rect(100, 600, 500, 900))
    caption_height: int = 30


class FakeBackend:
    """In-memory stand-in for WindowsBackend used by the controller tests."""

    def __init__(self, monitor: Rect = MONITOR) -> None:
        self.monitor = monitor
        self.cursor = (960, 540)
        self.buttons = {"left": False, "right": False, "middle": False, "x1": False, "x2": False}
        self.windows: dict[int, FakeWindow] = {}
        self.zorder: list[int] = []
        self.foreground = 0
        self._next_hwnd = 100
        self._next_pid = 1000
        self.force_foreground_calls: list[int] = []
        self.forced_foreground_failures = 0
        self.pointer_locks_started = 0
        self.pointer_locks_ended = 0

    # -- test helpers -------------------------------------------------------

    def add_window(
        self,
        *,
        hwnd=None,
        pid=None,
        owner=0,
        minimized=False,
        visible=True,
        hide_refused=False,
        caption_hit=True,
        cls="TestWindow",
        rect=None,
        top=True,
    ) -> int:
        if hwnd is None:
            hwnd = self._next_hwnd
            self._next_hwnd += 1
        if pid is None:
            pid = self._next_pid
            self._next_pid += 1
        window = FakeWindow(
            hwnd=hwnd,
            pid=pid,
            cls=cls,
            owner=owner,
            visible=visible,
            minimized=minimized,
            hide_refused=hide_refused,
            caption_hit=caption_hit,
            rect=rect or Rect(100, 600, 500, 900),
        )
        self.windows[hwnd] = window
        if top:
            self.zorder.insert(0, hwnd)
        else:
            self.zorder.append(hwnd)
        return hwnd

    def destroy_window(self, hwnd: int) -> None:
        self.windows.pop(hwnd, None)
        if hwnd in self.zorder:
            self.zorder.remove(hwnd)
        if self.foreground == hwnd:
            self.foreground = 0

    # -- backend protocol ------------------------------------------------------

    def get_cursor_pos(self):
        return self.cursor

    def set_cursor_pos(self, x, y):
        self.cursor = (int(x), int(y))

    def is_button_down(self, button):
        return bool(self.buttons.get(button, False))

    def get_primary_monitor_rect(self):
        return self.monitor

    def is_window(self, hwnd):
        return hwnd in self.windows

    def is_minimized(self, hwnd):
        window = self.windows.get(hwnd)
        return bool(window and window.minimized)

    def is_visible(self, hwnd):
        window = self.windows.get(hwnd)
        return bool(window and window.visible)

    def get_window_rect(self, hwnd):
        window = self.windows.get(hwnd)
        return window.rect if window else None

    def get_window_identity(self, hwnd):
        window = self.windows.get(hwnd)
        return (window.pid, window.cls) if window else None

    def get_owner(self, hwnd):
        window = self.windows.get(hwnd)
        return window.owner if window else 0

    def hide_window(self, hwnd):
        window = self.windows.get(hwnd)
        if window is not None and window.visible and not window.hide_refused:
            window.visible = False

    def show_window(self, hwnd):
        window = self.windows.get(hwnd)
        if window is not None:
            window.visible = True

    def begin_pointer_lock(self):
        self.pointer_locks_started += 1
        return True

    def end_pointer_lock(self):
        self.pointer_locks_ended += 1

    def list_manageable_windows(self):
        return [
            hwnd
            for hwnd in self.zorder
            if hwnd in self.windows and self.windows[hwnd].visible
        ]

    def get_foreground_window(self):
        return self.foreground

    def force_foreground(self, hwnd):
        self.force_foreground_calls.append(hwnd)
        window = self.windows.get(hwnd)
        if window is None or not window.visible or window.minimized:
            self.forced_foreground_failures += 1
            return False
        self.foreground = hwnd
        self.bring_to_top(hwnd)
        return True

    def bring_to_top(self, hwnd):
        if hwnd in self.zorder:
            self.zorder.remove(hwnd)
            self.zorder.insert(0, hwnd)

    def set_window_position(self, hwnd, x, y):
        window = self.windows.get(hwnd)
        if window is None:
            return
        r = window.rect
        window.rect = Rect(int(x), int(y), int(x) + r.width, int(y) + r.height)

    def caption_window_at(self, x, y):
        for hwnd in self.zorder:
            window = self.windows.get(hwnd)
            if window is None or not window.visible:
                continue
            r = window.rect
            if r.left <= x < r.right and r.top <= y < r.top + window.caption_height:
                # A window whose custom chrome reports HTCLIENT is hit, but is
                # not recognised as a caption by WM_NCHITTEST.
                return hwnd if window.caption_hit else 0
        return 0

    def root_window_at(self, x, y):
        for hwnd in self.zorder:
            window = self.windows.get(hwnd)
            if window is None or not window.visible:
                continue
            r = window.rect
            if r.left <= x < r.right and r.top <= y < r.bottom:
                return hwnd
        return 0


class ControllerTestBase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp_path = Path(self._tmp.name)
        self.state_path = self.tmp_path / "state.json"
        self.backend = FakeBackend()
        # Settle window disabled for the base tests so pointer warps apply
        # immediately; SettleWindowTests covers the settle behaviour itself.
        self.config = Config(
            screen_count=3,
            edge_zone_px=2,
            cursor_landing_margin_px=32,
            settle_time_ms=0,
        )
        self.controller = self._new_controller(self.backend, self.config)
        self.events: list = []
        self.controller.on_switched = lambda: self.events.append("switched")
        self.controller.on_inventory_changed = lambda: self.events.append("inventory")
        self.controller.on_paused_changed = lambda paused: self.events.append(("paused", paused))

    def tearDown(self):
        self.controller.shutdown()
        self._tmp.cleanup()

    def _new_controller(self, backend, config, state_path=None):
        controller = Controller(backend, config, state_path or self.state_path)
        controller.start()
        return controller

    def press(self, button="left"):
        self.backend.buttons[button] = True

    def release(self, button="left"):
        self.backend.buttons[button] = False


class AdoptionAndSwitchingTests(ControllerTestBase):
    def test_start_adopts_existing_windows_to_first_screen(self):
        # A fresh controller whose backend already has windows at startup.
        self.controller.shutdown()
        backend = FakeBackend()
        a = backend.add_window()
        b = backend.add_window()
        self.backend = backend
        self.controller = self._new_controller(backend, self.config)
        self.assertEqual(self.controller.model.screen_of(a), 0)
        self.assertEqual(self.controller.model.screen_of(b), 0)
        self.assertFalse((not backend.windows[a].visible))
        self.assertFalse((not backend.windows[b].visible))
        self.assertEqual(self.controller.hidden_by_us, set())

    def test_edge_switch_hides_old_group_and_shows_target_group(self):
        backend = self.backend
        a = backend.add_window(rect=Rect(100, 100, 500, 400))
        b = backend.add_window(rect=Rect(600, 100, 1000, 400))
        c = backend.add_window(rect=Rect(1100, 100, 1500, 400))
        self.controller.scan()
        backend.foreground = c
        self.controller.mouse_tick()  # records last-active window on screen 0

        # Hit the right edge: switch to screen 1 and land near the left edge.
        backend.cursor = (1919, 500)
        self.controller.mouse_tick()
        self.assertEqual(self.controller.model.active, 1)
        self.assertEqual(backend.cursor, (32, 500))
        self.assertTrue(all((not backend.windows[h].visible) for h in (a, b, c)))
        self.assertEqual(self.controller.hidden_by_us, {a, b, c})

        # A new window opened while screen 1 is active joins screen 1.
        d = backend.add_window(rect=Rect(100, 100, 500, 400))
        self.controller.scan()
        self.assertEqual(self.controller.model.screen_of(d), 1)
        self.assertFalse((not backend.windows[d].visible))
        backend.foreground = d
        self.controller.mouse_tick()  # record d as last-active on screen 1

        # Hit the left edge: switch back to screen 0. The cursor lands near the right edge.
        backend.cursor = (0, 700)
        self.controller.mouse_tick()
        self.assertEqual(self.controller.model.active, 0)
        self.assertEqual(backend.cursor, (1887, 700))
        self.assertTrue(all(not (not backend.windows[h].visible) for h in (a, b, c)))
        self.assertTrue((not backend.windows[d].visible))
        self.assertEqual(self.controller.hidden_by_us, {d})
        self.assertEqual(backend.foreground, c)  # restored last-active window

        # Next poll happens with the pointer resting just inside the left edge,
        # which re-arms the detector before the next edge hit.
        self.controller.mouse_tick()

        # And forward again: d comes back and is focused.
        backend.cursor = (1918, 700)
        self.controller.mouse_tick()
        self.assertEqual(self.controller.model.active, 1)
        self.assertFalse((not backend.windows[d].visible))
        self.assertTrue(all((not backend.windows[h].visible) for h in (a, b, c)))
        self.assertEqual(backend.foreground, d)
        self.assertEqual(backend.cursor, (32, 700))

    def test_switching_stops_at_first_and_last_screen(self):
        backend = self.backend
        self.controller.scan()
        # Left edge on the first screen: nothing happens, cursor stays put.
        backend.cursor = (0, 500)
        self.controller.mouse_tick()
        self.assertEqual(self.controller.model.active, 0)
        self.assertEqual(backend.cursor, (0, 500))
        # Staying on the edge and re-entering does not wrap around either.
        self.controller.mouse_tick()
        backend.cursor = (500, 500)
        self.controller.mouse_tick()
        backend.cursor = (1, 500)
        self.controller.mouse_tick()
        self.assertEqual(self.controller.model.active, 0)
        backend.cursor = (500, 500)
        self.controller.mouse_tick()  # leaving the edge re-arms the detector

        # Move right twice to reach the last screen.
        for expected_active, landing in ((1, 32), (2, 32)):
            backend.cursor = (1919, 500)
            self.controller.mouse_tick()
            self.assertEqual(self.controller.model.active, expected_active)
            self.assertEqual(backend.cursor[0], landing)
            self.controller.mouse_tick()  # pointer is inside now: re-arm

        # Right edge on the last screen: no wrap.
        backend.cursor = (1919, 500)
        self.controller.mouse_tick()
        self.assertEqual(self.controller.model.active, 2)
        self.assertEqual(backend.cursor, (1919, 500))
        self.assertEqual(self.events.count("switched"), 2)

    def test_switch_to_empty_screen_still_moves_cursor(self):
        backend = self.backend
        self.controller.scan()
        backend.cursor = (1919, 600)
        self.controller.mouse_tick()
        self.assertEqual(self.controller.model.active, 1)
        self.assertEqual(backend.cursor, (32, 600))
        self.controller.mouse_tick()  # pointer now rests inside: re-arm
        # Back and forth: the edge detector was re-armed by landing inside.
        backend.cursor = (0, 600)
        self.controller.mouse_tick()
        self.assertEqual(self.controller.model.active, 0)
        self.assertEqual(backend.cursor, (1887, 600))

    def test_hotkey_step_disarms_edge_at_pointer_rest(self):
        backend = self.backend
        self.controller.scan()
        # Tray/hotkey switch while the pointer rests on an edge must not bounce.
        backend.cursor = (1919, 500)
        self.assertTrue(self.controller.next_screen())
        self.assertEqual(self.controller.model.active, 1)
        self.controller.mouse_tick()  # edge is now disarmed
        self.assertEqual(self.controller.model.active, 1)
        self.controller.mouse_tick()
        backend.cursor = (500, 500)
        self.controller.mouse_tick()  # leaving the edge re-arms
        backend.cursor = (1919, 500)
        self.controller.mouse_tick()
        self.assertEqual(self.controller.model.active, 2)

    def test_step_respects_bounds(self):
        self.controller.scan()
        self.assertFalse(self.controller.prev_screen())
        self.assertTrue(self.controller.next_screen())
        self.assertTrue(self.controller.next_screen())
        self.assertFalse(self.controller.next_screen())
        self.assertEqual(self.controller.model.active, 2)

    def test_shortcut_step_warps_cursor_to_opposite_side(self):
        backend = self.backend
        self.controller.scan()
        backend.cursor = (960, 420)
        self.assertTrue(self.controller.next_screen("hotkey"))
        self.assertEqual(self.controller.model.active, 1)
        self.assertEqual(backend.cursor, (32, 420))
        self.controller.mouse_tick()  # landing point re-arms the detector

        backend.cursor = (700, 430)
        self.assertTrue(self.controller.next_screen("tray"))
        self.assertEqual(self.controller.model.active, 2)
        self.assertEqual(backend.cursor, (32, 430))
        self.controller.mouse_tick()

        backend.cursor = (1200, 440)
        self.assertTrue(self.controller.prev_screen("hotkey"))
        self.assertEqual(self.controller.model.active, 1)
        self.assertEqual(backend.cursor, (1887, 440))
        self.controller.mouse_tick()

        self.assertTrue(self.controller.prev_screen("hotkey"))
        self.assertEqual(self.controller.model.active, 0)
        self.assertEqual(backend.cursor, (1887, 440))
        # At the first screen there is no previous screen: cursor stays put.
        backend.cursor = (500, 500)
        self.assertFalse(self.controller.prev_screen("hotkey"))
        self.assertEqual(backend.cursor, (500, 500))

    def test_ui_callback_failure_does_not_skip_cursor_warp(self):
        backend = self.backend
        self.controller.scan()

        def failing_callback():
            raise RuntimeError("boom")

        self.controller.on_switched = failing_callback
        backend.cursor = (1919, 500)
        with self.assertLogs("extendview.controller", level="ERROR"):
            self.controller.mouse_tick()
        self.assertEqual(self.controller.model.active, 1)
        self.assertEqual(backend.cursor, (32, 500))

    def test_focus_prefers_last_active_window_and_skips_minimized(self):
        backend = self.backend
        a1 = backend.add_window(rect=Rect(100, 100, 500, 400))
        a2 = backend.add_window(rect=Rect(600, 100, 1000, 400))
        self.controller.scan()
        backend.foreground = a1
        self.controller.mouse_tick()  # last-active[0] = a1

        self.controller.next_screen()
        c = backend.add_window(rect=Rect(100, 100, 500, 400))
        self.controller.scan()
        backend.foreground = c
        self.controller.mouse_tick()  # last-active[1] = c

        # Return to screen 0: focus goes back to a1 even though a2 is higher in z-order.
        self.controller.prev_screen()
        self.assertEqual(backend.foreground, a1)

        # Leave again; minimise a1 in the meantime. Focus falls back to a2.
        self.controller.next_screen()
        backend.windows[a1].minimized = True
        self.controller.prev_screen()
        self.assertEqual(backend.foreground, a2)
        self.assertEqual(backend.forced_foreground_failures, 0)

    def test_destroyed_windows_are_forgotten(self):
        backend = self.backend
        a = backend.add_window()
        b = backend.add_window()
        self.controller.scan()
        self.controller.next_screen()
        backend.destroy_window(a)
        self.controller.scan()
        self.assertIsNone(self.controller.model.screen_of(a))
        self.assertNotIn(a, self.controller.hidden_by_us)
        self.assertIsNotNone(self.controller.model.screen_of(b))
        self.assertIn(b, self.controller.hidden_by_us)


class OwnershipTests(ControllerTestBase):
    def test_dialog_follows_its_hidden_owner(self):
        backend = self.backend
        a = backend.add_window(rect=Rect(100, 100, 500, 400))
        self.controller.scan()
        self.controller.next_screen()
        b = backend.add_window(rect=Rect(600, 100, 1000, 400))  # on active screen 1
        self.controller.scan()
        self.assertEqual(self.controller.model.screen_of(b), 1)

        # A dialog (and a nested child dialog) belonging to the hidden window.
        dialog = backend.add_window(owner=a, rect=Rect(200, 200, 500, 350), top=True)
        nested = backend.add_window(owner=dialog, rect=Rect(250, 250, 500, 380), top=True)
        self.controller.scan()
        self.assertEqual(self.controller.model.screen_of(dialog), 0)
        self.assertEqual(self.controller.model.screen_of(nested), 0)
        self.assertTrue((not backend.windows[dialog].visible))
        self.assertTrue((not backend.windows[nested].visible))
        self.assertEqual(self.controller.model.active, 1)
        self.assertEqual(self.controller.hidden_by_us, {a, dialog, nested})

        # Switching back shows the whole family again.
        self.controller.prev_screen()
        for hwnd in (a, dialog, nested):
            self.assertFalse((not backend.windows[hwnd].visible))
        self.assertTrue((not backend.windows[b].visible))
        self.assertEqual(self.controller.hidden_by_us, {b})

    def test_unowned_new_window_joins_active_screen_not_other_process_screen(self):
        backend = self.backend
        a = backend.add_window()
        self.controller.scan()
        # Same process as a, no owner: it should still join the active screen.
        b = backend.add_window(pid=backend.windows[a].pid)
        self.controller.scan()
        self.assertEqual(self.controller.model.screen_of(b), 0)


class DragToEdgeTests(ControllerTestBase):
    def setUp(self):
        super().setUp()
        backend = self.backend
        # Window B sits far below so its caption cannot interfere with A's.
        self.b = backend.add_window(rect=Rect(100, 600, 500, 900), top=False)
        self.a = backend.add_window(rect=Rect(500, 100, 900, 400), top=True)
        self.controller.scan()

    def _move_dragged(self, grab_offset_x: int, cursor_x: int, top: int = 100):
        self.backend.cursor = (cursor_x, top + 10)
        rect = self.backend.windows[self.a].rect
        left = cursor_x - grab_offset_x
        self.backend.windows[self.a].rect = Rect(
            left, top, left + rect.width, top + rect.height
        )

    def test_drag_window_to_right_edge_moves_it_and_warps_cursor(self):
        backend = self.backend
        # Press on A's title bar at x=600 (grab offset 100 px from its left edge).
        backend.foreground = self.a
        self.press()
        backend.cursor = (600, 110)
        self.controller.mouse_tick()

        # Drag across the screen; the window follows the pointer.
        self._move_dragged(100, 1919)
        self.assertEqual(backend.windows[self.a].rect.left, 1819)
        self.controller.mouse_tick()

        self.assertEqual(self.controller.model.active, 1)
        self.assertEqual(self.controller.model.screen_of(self.a), 1)
        self.assertEqual(self.controller.model.screen_of(self.b), 0)
        self.assertTrue(backend.windows[self.a].visible)  # dragged window stays visible
        self.assertFalse(backend.windows[self.b].visible)
        self.assertEqual(backend.foreground, self.a)
        # Cursor lands near the left edge; the window follows keeping the grab point.
        self.assertEqual(backend.cursor, (32, 110))
        self.assertEqual(backend.windows[self.a].rect, Rect(-68, 100, 332, 400))

        # Continue the same drag (button still held) back to the left edge.
        self.controller.mouse_tick()  # inside the new screen: re-arms, keeps candidate
        self._move_dragged(100, 0, top=110)
        self.controller.mouse_tick()
        self.assertEqual(self.controller.model.active, 0)
        self.assertEqual(self.controller.model.screen_of(self.a), 0)
        self.assertTrue(backend.windows[self.a].visible)
        self.assertTrue(backend.windows[self.b].visible)
        self.assertEqual(backend.foreground, self.a)
        self.assertEqual(backend.cursor, (1887, 120))
        self.assertEqual(backend.windows[self.a].rect, Rect(1787, 110, 2187, 410))
        self.release()
        self.controller.scan()  # settles normally afterwards
        self.assertEqual(self.controller.model.window_count(0), 2)
        self.assertEqual(self.controller.hidden_by_us, set())

    def test_drag_on_client_area_never_switches_or_moves(self):
        backend = self.backend
        backend.foreground = self.a
        self.press()
        backend.cursor = (600, 300)  # below the caption band
        self.controller.mouse_tick()
        # Dragging inside the client area (text selection, in-app drag, ...)
        # moves the pointer but not the window itself.
        backend.cursor = (1919, 300)
        self.controller.mouse_tick()
        self.assertEqual(self.controller.model.active, 0)
        self.assertEqual(self.controller.model.screen_of(self.a), 0)
        self.assertTrue(backend.windows[self.a].visible)
        # Releasing on the edge and re-entering triggers a normal switch only.
        self.release()
        backend.cursor = (1919, 300)
        self.controller.mouse_tick()
        self.assertEqual(self.controller.model.active, 0)
        backend.cursor = (1000, 300)
        self.controller.mouse_tick()
        backend.cursor = (1919, 300)
        self.controller.mouse_tick()
        self.assertEqual(self.controller.model.active, 1)
        self.assertEqual(self.controller.model.screen_of(self.a), 0)
        self.assertFalse(backend.windows[self.a].visible)

    def test_custom_chrome_window_dragged_by_following_pointer(self):
        """VS Code / Chrome / QQ style windows report HTCLIENT on their title bar."""
        backend = self.backend
        backend.windows[self.a].caption_hit = False  # no WM_NCHITTEST caption hit
        backend.foreground = self.a
        self.press()
        backend.cursor = (600, 110)
        self.controller.mouse_tick()  # press: no caption hit yet

        # First movement: the window follows the pointer 1:1, which confirms a drag.
        self._move_dragged(100, 700)
        self.controller.mouse_tick()
        self.assertEqual(self.controller.model.active, 0)  # no edge reached yet

        # Drag to the right edge.
        self._move_dragged(100, 1919)
        self.controller.mouse_tick()
        self.assertEqual(self.controller.model.active, 1)
        self.assertEqual(self.controller.model.screen_of(self.a), 1)
        self.assertEqual(self.controller.model.screen_of(self.b), 0)
        self.assertTrue(backend.windows[self.a].visible)
        self.assertFalse(backend.windows[self.b].visible)
        self.assertEqual(backend.foreground, self.a)
        self.assertEqual(backend.cursor, (32, 110))
        self.assertEqual(backend.windows[self.a].rect, Rect(-68, 100, 332, 400))

    def test_custom_chrome_client_drag_without_window_move_does_not_switch(self):
        backend = self.backend
        backend.windows[self.a].caption_hit = False
        backend.foreground = self.a
        self.press()
        backend.cursor = (600, 300)  # client area
        self.controller.mouse_tick()
        # Selection drag: the pointer runs to the edge but the window stays put.
        backend.cursor = (1200, 300)
        self.controller.mouse_tick()
        backend.cursor = (1919, 300)
        self.controller.mouse_tick()
        self.assertEqual(self.controller.model.active, 0)
        self.assertEqual(self.controller.model.screen_of(self.a), 0)
        self.assertEqual(backend.windows[self.a].rect, Rect(500, 100, 900, 400))
        self.assertTrue(backend.windows[self.a].visible)
        self.release()
        self.controller.mouse_tick()
        backend.cursor = (1000, 300)
        self.controller.mouse_tick()
        backend.cursor = (1919, 300)
        self.controller.mouse_tick()
        self.assertEqual(self.controller.model.active, 1)
        self.assertEqual(self.controller.model.screen_of(self.a), 0)  # plain switch, not moved

    def test_resizing_a_window_is_not_treated_as_dragging(self):
        backend = self.backend
        backend.windows[self.a].caption_hit = False
        self.press()
        backend.cursor = (899, 250)  # right border of A
        self.controller.mouse_tick()
        # Resize: the border follows the pointer, moving one edge and the width.
        backend.cursor = (1200, 250)
        backend.windows[self.a].rect = Rect(500, 100, 1400, 400)
        self.controller.mouse_tick()
        backend.cursor = (1919, 250)
        backend.windows[self.a].rect = Rect(500, 100, 2119, 400)
        self.controller.mouse_tick()
        self.assertEqual(self.controller.model.active, 0)
        self.assertEqual(self.controller.model.screen_of(self.a), 0)
        self.assertTrue(backend.windows[self.a].visible)
        self.release()

    def test_maximized_window_restores_then_drag_is_confirmed(self):
        backend = self.backend
        m = backend.add_window(rect=Rect(0, 0, 1920, 1080), caption_hit=False, top=True)
        self.controller.scan()
        self.assertEqual(self.controller.model.screen_of(m), 0)
        self.press()
        backend.cursor = (800, 50)
        self.controller.mouse_tick()  # press on the maximized window

        # First movement restores the window: geometry jumps and changes size,
        # so the tracker re-anchors instead of confirming.
        backend.cursor = (820, 60)
        backend.windows[m].rect = Rect(400, 30, 1200, 630)
        self.controller.mouse_tick()
        # Now the restored window follows the pointer: the drag is confirmed.
        backend.cursor = (1000, 60)
        backend.windows[m].rect = Rect(580, 30, 1380, 630)
        self.controller.mouse_tick()
        backend.cursor = (1919, 60)
        backend.windows[m].rect = Rect(1499, 30, 2299, 630)
        self.controller.mouse_tick()

        self.assertEqual(self.controller.model.active, 1)
        self.assertEqual(self.controller.model.screen_of(m), 1)
        self.assertTrue(backend.windows[m].visible)
        self.assertEqual(backend.cursor, (32, 60))
        self.assertEqual(backend.windows[m].rect, Rect(-388, 30, 412, 630))
        self.release()

    def test_drag_at_last_screen_does_nothing(self):
        backend = self.backend
        self.controller.next_screen()
        self.controller.next_screen()  # screen 2 (last)
        self.assertEqual(self.controller.model.active, 2)
        backend.foreground = self.a
        self.press()
        backend.cursor = (600, 110)
        self.controller.mouse_tick()  # A is hidden on screen 0, so not a candidate
        backend.cursor = (1919, 110)
        self.controller.mouse_tick()
        self.assertEqual(self.controller.model.active, 2)
        self.assertEqual(backend.cursor, (1919, 110))

    def test_drag_at_right_edge_of_last_screen_keeps_window(self):
        backend = self.backend
        self.controller.next_screen()
        self.controller.next_screen()
        c = backend.add_window(rect=Rect(500, 100, 900, 400), top=True)
        self.controller.scan()
        self.assertEqual(self.controller.model.screen_of(c), 2)
        backend.foreground = c
        self.press()
        backend.cursor = (600, 110)
        self.controller.mouse_tick()
        backend.cursor = (1919, 110)
        backend.windows[c].rect = Rect(1819, 100, 2219, 400)
        self.controller.mouse_tick()
        self.assertEqual(self.controller.model.active, 2)
        self.assertEqual(self.controller.model.screen_of(c), 2)
        self.assertFalse((not backend.windows[c].visible))
        self.assertEqual(backend.cursor, (1919, 110))
        self.release()


class PauseAndButtonTests(ControllerTestBase):
    def test_pause_blocks_edges_but_not_steps(self):
        backend = self.backend
        self.controller.scan()
        self.controller.set_paused(True)
        self.assertIn(("paused", True), self.events)
        backend.cursor = (1919, 500)
        self.controller.mouse_tick()
        self.assertEqual(self.controller.model.active, 0)
        # Leaving and re-entering while still paused does not trigger.
        backend.cursor = (500, 500)
        self.controller.mouse_tick()
        backend.cursor = (1919, 500)
        self.controller.mouse_tick()
        self.assertEqual(self.controller.model.active, 0)
        # Keyboard/tray steps still work while paused.
        self.assertTrue(self.controller.next_screen())
        self.assertEqual(self.controller.model.active, 1)
        self.controller.set_paused(False)
        self.assertIn(("paused", False), self.events)
        # Unpausing with the pointer resting on the edge does not trigger.
        backend.cursor = (1919, 500)
        self.controller.mouse_tick()
        self.assertEqual(self.controller.model.active, 1)
        backend.cursor = (500, 500)
        self.controller.mouse_tick()
        backend.cursor = (1919, 500)
        self.controller.mouse_tick()
        self.assertEqual(self.controller.model.active, 2)

    def test_set_paused_is_idempotent(self):
        self.controller.set_paused(True)
        count = len(self.events)
        self.controller.set_paused(True)
        self.assertEqual(len(self.events), count)

    def test_right_button_at_edge_is_suppressed_and_disarms(self):
        backend = self.backend
        self.controller.scan()
        backend.cursor = (1919, 500)
        self.press("right")
        self.controller.mouse_tick()
        self.assertEqual(self.controller.model.active, 0)
        self.release("right")
        self.controller.mouse_tick()  # released on the edge: still no switch
        self.assertEqual(self.controller.model.active, 0)
        backend.cursor = (500, 500)
        self.controller.mouse_tick()
        backend.cursor = (1919, 500)
        self.controller.mouse_tick()
        self.assertEqual(self.controller.model.active, 1)


class VisibilityEdgeCaseTests(ControllerTestBase):
    def test_window_hidden_by_its_own_app_is_not_resurrected(self):
        backend = self.backend
        a = backend.add_window(rect=Rect(100, 100, 500, 400))
        b = backend.add_window(rect=Rect(600, 100, 1000, 400))
        self.controller.scan()
        # The application hides B itself (e.g. "minimize to tray").
        backend.windows[b].visible = False
        self.controller.scan()
        self.assertEqual(self.controller.hidden_by_us, set())

        self.controller.next_screen()
        self.assertFalse(backend.windows[a].visible)
        self.assertIn(a, self.controller.hidden_by_us)
        self.assertNotIn(b, self.controller.hidden_by_us)

        self.controller.prev_screen()
        self.assertTrue(backend.windows[a].visible)
        self.assertEqual(self.controller.hidden_by_us, set())
        # B stays hidden: ExtendView must not pop up a window its app hid.
        self.assertFalse(backend.windows[b].visible)

    def test_app_reshowing_window_on_inactive_screen_is_hidden_again(self):
        backend = self.backend
        a = backend.add_window(rect=Rect(100, 100, 500, 400))
        self.controller.scan()
        self.controller.next_screen()
        self.assertFalse(backend.windows[a].visible)
        self.assertIn(a, self.controller.hidden_by_us)
        backend.windows[a].visible = True  # e.g. the app restored itself from tray
        self.controller.scan()
        self.assertFalse(backend.windows[a].visible)
        self.assertIn(a, self.controller.hidden_by_us)
        self.controller.prev_screen()
        self.assertTrue(backend.windows[a].visible)

    def test_minimized_windows_stay_minimized_through_switches(self):
        backend = self.backend
        a = backend.add_window(rect=Rect(100, 100, 500, 400), minimized=True)
        self.controller.scan()
        self.controller.next_screen()
        self.assertFalse(backend.windows[a].visible)
        self.assertTrue(backend.windows[a].minimized)
        self.controller.prev_screen()
        self.assertTrue(backend.windows[a].visible)
        self.assertTrue(backend.windows[a].minimized)

        # A screen whose only window is minimized still switches and warps.
        backend.cursor = (500, 500)
        self.controller.mouse_tick()  # re-arm after the hotkey-style step
        backend.cursor = (1919, 500)
        self.controller.mouse_tick()
        self.assertEqual(self.controller.model.active, 1)
        self.assertEqual(backend.cursor, (32, 500))

    def test_unhideable_window_stays_visible_on_all_screens(self):
        backend = self.backend
        a = backend.add_window(rect=Rect(100, 100, 500, 400))
        # Simulates a window of an elevated process (UIPI refuses SW_HIDE).
        u = backend.add_window(rect=Rect(600, 100, 1000, 400), hide_refused=True)
        self.controller.scan()
        self.controller.next_screen()
        self.assertFalse(backend.windows[a].visible)
        self.assertTrue(backend.windows[u].visible)
        self.assertEqual(self.controller.hidden_by_us, {a})
        self.assertIn(u, self.controller.unhideable)

        # Persisted state must not claim the un-hideable window is hidden,
        # and later scans must not keep retrying or misreport it.
        state = json.loads(self.state_path.read_text(encoding="utf-8"))
        flags = {entry["hwnd"]: entry["hidden"] for entry in state["entries"]}
        self.assertTrue(flags[a])
        self.assertFalse(flags[u])
        self.controller.scan()
        self.controller.scan()
        state = json.loads(self.state_path.read_text(encoding="utf-8"))
        flags = {entry["hwnd"]: entry["hidden"] for entry in state["entries"]}
        self.assertEqual(flags, {a: True, u: False})
        self.assertTrue(backend.windows[u].visible)

        # Returning to screen 0 reveals a; u simply stays visible throughout.
        self.controller.prev_screen()
        self.assertTrue(backend.windows[a].visible)
        self.assertTrue(backend.windows[u].visible)
        self.assertEqual(self.controller.hidden_by_us, set())

    def test_unowned_new_window_joins_active_screen_even_if_hidden_then_shown(self):
        backend = self.backend
        a = backend.add_window(rect=Rect(100, 100, 500, 400), visible=False)
        self.controller.scan()
        # An invisible window is not something ExtendView adopts or shows.
        self.assertIsNone(self.controller.model.screen_of(a))
        self.controller.next_screen()
        self.controller.scan()
        self.assertIsNone(self.controller.model.screen_of(a))


class FakeClock:
    def __init__(self, start: float = 1000.0) -> None:
        self.now = start

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


class SettleWindowTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp_path = Path(self._tmp.name)
        self.state_path = self.tmp_path / "state.json"
        self.backend = FakeBackend()
        self.clock = FakeClock()
        self.config = Config(
            screen_count=3,
            edge_zone_px=2,
            cursor_landing_margin_px=32,
            settle_time_ms=180,
        )
        self.controller = Controller(
            self.backend, self.config, self.state_path, clock=self.clock
        )
        self.controller.start()

    def tearDown(self):
        self.controller.shutdown()
        self._tmp.cleanup()

    def test_edge_switch_settle_absorbs_residual_swipe_momentum(self):
        backend = self.backend
        self.controller.scan()
        backend.cursor = (1919, 500)
        self.controller.mouse_tick()  # edge right -> screen 1, landing (32, 500)
        self.assertEqual(self.controller.model.active, 1)
        self.assertEqual(backend.cursor, (32, 500))
        self.assertEqual(backend.pointer_locks_started, 1)

        # Residual hand motion keeps moving the pointer right after the switch.
        backend.cursor = (1500, 500)
        self.clock.advance(0.05)
        self.controller.mouse_tick()
        self.assertEqual(backend.cursor, (32, 500))  # pulled back to the landing point
        self.assertEqual(self.controller.model.active, 1)

        # Even if residual acceleration carries the pointer into the far edge
        # during the settle window, no extra switch is triggered.
        backend.cursor = (1919, 500)
        self.clock.advance(0.05)
        self.controller.mouse_tick()
        self.assertEqual(backend.cursor, (32, 500))
        self.assertEqual(self.controller.model.active, 1)

        # When the window ends the pointer is cleanly at the landing point and
        # the lock is released; normal input works again.
        self.clock.advance(0.2)
        self.controller.mouse_tick()
        self.assertEqual(backend.pointer_locks_ended, 1)
        self.assertEqual(backend.cursor, (32, 500))
        self.assertEqual(self.controller.model.active, 1)
        backend.cursor = (1919, 500)
        self.controller.mouse_tick()
        self.assertEqual(self.controller.model.active, 2)
        self.assertEqual(backend.cursor, (32, 500))

    def test_immediate_back_swipe_during_settle_is_ignored(self):
        backend = self.backend
        self.controller.scan()
        backend.cursor = (1919, 500)
        self.controller.mouse_tick()  # -> screen 1, landing (32, 500)
        # Immediately trying to hit the left edge again (accidental bounce)
        # stays inside the settle window: no switch back.
        backend.cursor = (0, 500)
        self.clock.advance(0.1)
        self.controller.mouse_tick()
        self.assertEqual(self.controller.model.active, 1)
        self.assertEqual(backend.cursor, (32, 500))
        # After the settle window a deliberate swipe left switches back.
        self.clock.advance(0.2)
        self.controller.mouse_tick()  # finishes settle at (32, 500)
        backend.cursor = (1, 500)
        self.controller.mouse_tick()
        self.assertEqual(self.controller.model.active, 0)
        self.assertEqual(backend.cursor, (1887, 500))

    def test_hotkey_switch_also_settles_pointer(self):
        backend = self.backend
        self.controller.scan()
        backend.cursor = (1000, 400)
        self.assertTrue(self.controller.next_screen("hotkey"))
        self.assertEqual(backend.cursor, (32, 400))
        self.assertEqual(backend.pointer_locks_started, 1)
        # Residual motion right after the hotkey switch is absorbed too.
        backend.cursor = (1400, 400)
        self.clock.advance(0.05)
        self.controller.mouse_tick()
        self.assertEqual(backend.cursor, (32, 400))
        self.assertEqual(self.controller.model.active, 1)
        self.clock.advance(0.2)
        self.controller.mouse_tick()
        self.assertEqual(backend.pointer_locks_ended, 1)
        self.assertEqual(self.controller.model.active, 1)

    def test_drag_continuation_survives_settle(self):
        backend = self.backend
        backend.add_window(rect=Rect(100, 600, 500, 900), top=False)  # B
        a = backend.add_window(rect=Rect(500, 100, 900, 400), top=True)
        self.controller.scan()
        backend.foreground = a
        backend.buttons["left"] = True
        backend.cursor = (600, 110)
        self.controller.mouse_tick()  # press on caption; anchor at (600, 110)

        def move_dragged(cursor_x: int, top: int = 100) -> None:
            backend.cursor = (cursor_x, top + 10)
            rect = backend.windows[a].rect
            left = cursor_x - 100
            backend.windows[a].rect = Rect(left, top, left + rect.width, top + rect.height)

        move_dragged(1919)
        self.controller.mouse_tick()  # drag to right edge -> screen 1
        self.assertEqual(self.controller.model.active, 1)
        self.assertEqual(backend.cursor, (32, 110))
        self.assertEqual(backend.pointer_locks_started, 1)
        self.assertEqual(backend.windows[a].rect, Rect(-68, 100, 332, 400))

        # While settling, residual drag motion is neutralized: the pointer is
        # kept at the landing point and the screen does not flip again.
        move_dragged(1600, top=110)
        self.clock.advance(0.05)
        self.controller.mouse_tick()
        self.assertEqual(backend.cursor, (32, 110))
        self.assertEqual(self.controller.model.active, 1)
        # Undo the simulated residual window movement for a clean continuation.
        backend.windows[a].rect = Rect(-68, 110, 332, 410)

        # After the settle window the same drag can continue to the left edge.
        self.clock.advance(0.2)
        self.controller.mouse_tick()  # finishes settle; button is still held
        self.assertEqual(backend.pointer_locks_ended, 1)
        self.assertEqual(backend.cursor, (32, 110))
        move_dragged(0, top=110)
        self.controller.mouse_tick()
        self.assertEqual(self.controller.model.active, 0)
        self.assertEqual(self.controller.model.screen_of(a), 0)
        self.assertEqual(backend.cursor, (1887, 120))
        self.assertEqual(backend.windows[a].rect, Rect(1787, 110, 2187, 410))

    def test_settle_can_be_disabled(self):
        backend = self.backend
        self.controller.apply_config(
            Config(screen_count=3, edge_zone_px=2, cursor_landing_margin_px=32, settle_time_ms=0)
        )
        self.controller.scan()
        backend.cursor = (1919, 500)
        self.controller.mouse_tick()
        self.assertEqual(backend.cursor, (32, 500))
        self.assertEqual(backend.pointer_locks_started, 0)
        self.assertEqual(backend.pointer_locks_ended, 0)

    def test_shutdown_releases_pointer_lock(self):
        backend = self.backend
        self.controller.scan()
        backend.cursor = (1919, 500)
        self.controller.mouse_tick()  # settle window active
        self.assertEqual(backend.pointer_locks_started, 1)
        self.controller.shutdown()
        self.assertEqual(backend.pointer_locks_ended, 1)


class ConfigAndBulkActionTests(ControllerTestBase):
    def test_shrinking_screen_count_merges_and_reconciles_visibility(self):
        backend = self.backend
        a = backend.add_window(rect=Rect(100, 100, 500, 400))
        self.controller.scan()  # screen 0
        self.controller.next_screen()  # screen 1
        self.controller.mouse_tick()
        b = backend.add_window(rect=Rect(600, 100, 1000, 400))
        self.controller.scan()
        self.controller.next_screen()  # screen 2
        self.controller.mouse_tick()
        c = backend.add_window(rect=Rect(1100, 100, 1500, 400))
        self.controller.scan()
        self.assertEqual(self.controller.model.active, 2)
        self.assertTrue((not backend.windows[a].visible))
        self.assertTrue((not backend.windows[b].visible))
        self.assertFalse((not backend.windows[c].visible))

        self.controller.apply_config(
            Config(screen_count=2, edge_zone_px=4, cursor_landing_margin_px=48)
        )
        model = self.controller.model
        self.assertEqual(model.screen_count, 2)
        self.assertEqual(model.active, 1)  # clamped from 2
        self.assertEqual(model.screen_of(a), 0)
        self.assertEqual(model.screen_of(b), 1)
        self.assertEqual(model.screen_of(c), 1)
        self.assertTrue((not backend.windows[a].visible))
        self.assertFalse((not backend.windows[b].visible))
        self.assertFalse((not backend.windows[c].visible))
        self.assertEqual(self.controller.hidden_by_us, {a})
        self.assertEqual(self.controller.detector.edge_zone_px, 4)
        self.assertEqual(self.controller.detector.landing_margin_px, 48)
        self.assertEqual(self.controller.config.cursor_landing_margin_px, 48)

        # The new edge zone (4 px) is applied immediately.
        backend.cursor = (0, 500)
        self.controller.mouse_tick()
        self.assertEqual(model.active, 0)
        self.assertEqual(backend.cursor, (1920 - 1 - 48, 500))
        self.assertFalse((not backend.windows[a].visible))
        self.assertTrue((not backend.windows[b].visible))
        self.assertTrue((not backend.windows[c].visible))

    def test_growing_screen_count_adds_empty_screens(self):
        self.controller.scan()
        self.controller.apply_config(Config(screen_count=5, edge_zone_px=2, cursor_landing_margin_px=32))
        self.assertEqual(self.controller.model.screen_count, 5)
        self.assertEqual(self.controller.model.window_count(4), 0)

    def test_gather_all_windows(self):
        backend = self.backend
        a = backend.add_window(rect=Rect(100, 100, 500, 400))
        self.controller.scan()
        self.controller.next_screen()
        b = backend.add_window(rect=Rect(600, 100, 1000, 400))
        self.controller.scan()
        self.controller.next_screen()
        c = backend.add_window(rect=Rect(1100, 100, 1500, 400))
        self.controller.scan()
        self.assertEqual(self.controller.model.active, 2)
        moved = self.controller.gather_all_windows()
        self.assertEqual(moved, 2)
        for hwnd in (a, b, c):
            self.assertEqual(self.controller.model.screen_of(hwnd), 2)
            self.assertFalse((not backend.windows[hwnd].visible))
        self.assertEqual(self.controller.hidden_by_us, set())
        # Nothing left to move.
        self.assertEqual(self.controller.gather_all_windows(), 0)


class SessionTests(ControllerTestBase):
    def test_crash_recovery_restores_workspaces_and_hidden_windows(self):
        backend1 = self.backend
        a = backend1.add_window(hwnd=501, pid=11, cls="AppA", rect=Rect(100, 100, 500, 400))
        b = backend1.add_window(hwnd=502, pid=12, cls="AppB", rect=Rect(600, 100, 1000, 400))
        self.controller.scan()
        self.controller.next_screen()
        self.controller.mouse_tick()  # re-arm
        c = backend1.add_window(hwnd=503, pid=13, cls="AppC", rect=Rect(1100, 100, 1500, 400))
        self.controller.scan()
        self.controller.next_screen()
        self.controller.mouse_tick()
        d = backend1.add_window(hwnd=504, pid=14, cls="AppD", rect=Rect(200, 200, 600, 500))
        self.controller.scan()
        # Layout now: screen 0 = {a, b}, screen 1 = {c}, screen 2 (active) = {d}
        self.assertEqual(self.controller.model.active, 2)
        self.assertTrue(self.state_path.exists())

        # Simulate a hard crash: a new process/backend sees the same windows
        # with the same hidden/visible states the crashed run left behind.
        backend2 = FakeBackend()
        for hwnd, pid, cls, hidden in (
            (501, 11, "AppA", True),
            (502, 12, "AppB", True),
            (503, 13, "AppC", True),
            (504, 14, "AppD", False),
        ):
            backend2.add_window(hwnd=hwnd, pid=pid, cls=cls, visible=not hidden)

        controller2 = Controller(backend2, self.config, self.state_path)
        started_events = []
        controller2.on_switched = lambda: started_events.append("switched")
        controller2.start()
        model = controller2.model
        self.assertEqual(model.active, 2)
        self.assertEqual(model.screen_of(a), 0)
        self.assertEqual(model.screen_of(b), 0)
        self.assertEqual(model.screen_of(c), 1)
        self.assertEqual(model.screen_of(d), 2)
        self.assertEqual(controller2.hidden_by_us, {a, b, c})
        self.assertTrue(all((not backend2.windows[h].visible) for h in (a, b, c)))
        self.assertFalse((not backend2.windows[d].visible))
        self.assertEqual(started_events, [])

        # Restored screens behave normally.
        controller2.prev_screen()
        self.assertEqual(model.active, 1)
        self.assertFalse((not backend2.windows[c].visible))
        self.assertTrue((not backend2.windows[d].visible))
        self.assertTrue((not backend2.windows[a].visible))  # screen 0 is still hidden
        self.assertTrue((not backend2.windows[b].visible))

        # Clean exit reveals everything and forgets the saved session.
        controller2.shutdown()
        for hwnd in (a, b, c, d):
            self.assertFalse((not backend2.windows[hwnd].visible))
        self.assertFalse(self.state_path.exists())

        # A fresh start after a clean exit adopts everything onto screen 0.
        controller3 = Controller(backend2, self.config, self.state_path)
        controller3.start()
        self.assertEqual(controller3.model.active, 0)
        self.assertEqual(controller3.model.window_count(0), 4)
        controller3.shutdown()

    def test_restore_ignores_missing_and_reused_entries(self):
        backend = self.backend
        self.controller.shutdown()
        hidden = backend.add_window(hwnd=701, pid=21, cls="Real", visible=False)
        active_hidden = backend.add_window(hwnd=702, pid=22, cls="Real", visible=False)
        reused = backend.add_window(hwnd=703, pid=99, cls="OtherApp")

        state = SessionState(
            active_screen=0,
            screen_count=3,
            entries=(
                StateEntry(hwnd=hidden, pid=21, cls="Real", screen=1, hidden=True),
                StateEntry(hwnd=active_hidden, pid=22, cls="Real", screen=0, hidden=True),
                StateEntry(hwnd=703, pid=21, cls="Real", screen=1, hidden=True),  # hwnd reused
                StateEntry(hwnd=999, pid=50, cls="Gone", screen=1, hidden=True),  # gone
            ),
        )
        save_state(self.state_path, state)

        self.controller = self._new_controller(backend, self.config)
        model = self.controller.model
        self.assertEqual(model.active, 0)
        self.assertEqual(model.screen_of(hidden), 1)
        self.assertEqual(model.screen_of(active_hidden), 0)
        # The reused handle is not touched and is adopted as a new window on the active screen.
        self.assertEqual(model.screen_of(reused), 0)
        # A window hidden by the crashed run on the now-active screen is shown again.
        self.assertFalse((not backend.windows[active_hidden].visible))
        self.assertTrue((not backend.windows[hidden].visible))
        self.assertEqual(self.controller.hidden_by_us, {hidden})


if __name__ == "__main__":
    unittest.main()
