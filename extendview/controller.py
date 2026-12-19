"""Core orchestration of virtual screens, independent of Tk and timers."""

from __future__ import annotations

import logging
import time
from pathlib import Path
from typing import Callable

from .config import Config
from .edges import EdgeDetector, landing_point
from .geometry import Rect
from .model import WorkspaceModel
from .state import SessionState, StateEntry, load_state, save_state

log = logging.getLogger(__name__)

# A pressed window counts as "being dragged" once it has followed the pointer
# by at least this many pixels, within a tolerance that absorbs event latency.
DRAG_MIN_TRAVEL_PX = 4
DRAG_MIN_TOLERANCE_PX = 4


class Controller:
    """Owns the workspace model and drives all hide/show/switch operations.

    The controller is UI-agnostic: the Tk application layer calls
    :meth:`mouse_tick` on a short timer, :meth:`scan` on a slower timer and
    :meth:`step` for keyboard/tray actions. It talks to Windows exclusively
    through a backend object (see :class:`extendview.backend.WindowsBackend`),
    which makes the whole switching logic testable with a fake backend.

    Window visibility model
    -----------------------
    * Windows on the active screen are visible; windows on other screens are
      hidden (``ShowWindow(SW_HIDE)``) so they leave the taskbar and Alt+Tab
      while their applications keep running.
    * ``hidden_by_us`` tracks windows that ExtendView itself hid. Windows an
      application hides on its own (for example "minimize to tray") are never
      added to that set and are therefore never popped up against the app's
      will.
    * Hiding is only requested for windows that are currently visible, so a
      window that was already invisible stays untouched.
    """

    def __init__(
        self,
        backend,
        config: Config,
        state_path: Path,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.backend = backend
        self.config = config.normalized()
        self.model = WorkspaceModel(self.config.screen_count)
        self.detector = EdgeDetector(
            self.config.edge_zone_px, self.config.cursor_landing_margin_px
        )
        self.paused = False
        self.hidden_by_us: set[int] = set()
        self.unhideable: set[int] = set()
        self.zorder: list[int] = []
        # Title-bar drag tracking; see _update_drag_tracking.
        self._prev_lmb_down = False
        self._pressed_window = 0
        self._press_cursor: tuple[int, int] | None = None
        self._press_rect: Rect | None = None
        self._moving_window: int | None = None
        self._state_path = state_path
        self._clock = clock
        self._settle_point: tuple[int, int] | None = None
        self._settle_until: float | None = None
        self._state_dirty = False
        self._started = False
        self._shutdown_done = False

        # UI callbacks (all optional, invoked on the caller's thread).
        self.on_switched: Callable[[], None] | None = None
        self.on_paused_changed: Callable[[bool], None] | None = None
        self.on_inventory_changed: Callable[[], None] | None = None

    # -- lifecycle ---------------------------------------------------------

    def start(self) -> None:
        if self._started:
            return
        self._started = True
        if self._restore_session():
            log.info(
                "Resumed previous session: screen %d of %d, %d tracked window(s)",
                self.model.active + 1,
                self.model.screen_count,
                len(self.model.assignments),
            )
        self.scan()

    def shutdown(self) -> None:
        """Reveal every window we hid and forget the saved session."""
        if self._shutdown_done:
            return
        self._shutdown_done = True
        if self._settle_until is not None:
            self._settle_point = None
            self._settle_until = None
            self.backend.end_pointer_lock()
        for hwnd in list(self.hidden_by_us):
            if self.backend.is_window(hwnd) and not self.backend.is_visible(hwnd):
                self.backend.show_window(hwnd)
        self.hidden_by_us.clear()
        self.unhideable.clear()
        try:
            self._state_path.unlink(missing_ok=True)
        except OSError:
            log.warning("Could not remove state file %s", self._state_path, exc_info=True)

    # -- per-tick pointer handling -------------------------------------------

    def mouse_tick(self) -> None:
        """Poll the pointer once: track focus and react to edge hits."""
        if self._shutdown_done or not self._started:
            return
        if self._settle_until is not None:
            if self._clock() < self._settle_until:
                self._hold_settle_point()
                return
            self._finish_settle()
        pos = self.backend.get_cursor_pos()
        monitor = self.backend.get_primary_monitor_rect()
        lmb_down = self.backend.is_button_down("left")
        other_down = any(
            self.backend.is_button_down(button)
            for button in ("right", "middle", "x1", "x2")
        )
        drag_candidate = self._update_drag_tracking(pos, lmb_down)

        foreground = self.backend.get_foreground_window()
        if foreground and self.model.screen_of(foreground) == self.model.active:
            self.model.record_foreground(foreground)

        event = self.detector.tick(
            pos=pos,
            monitor=monitor,
            lmb_down=lmb_down,
            other_down=other_down,
            caption_at_point=self._caption_candidate,
            paused=self.paused,
            drag_candidate=drag_candidate,
        )
        if event is None:
            return
        target = self.model.adjacent(event.direction)
        if target is None:
            return  # First/last screen: switching stops here.

        if event.kind == "switch":
            landing = landing_point(
                monitor,
                event.direction,
                self.detector.landing_margin_px,
                pos[1],
            )
            self._switch_to(target, trigger=f"edge-{'right' if event.direction > 0 else 'left'}")
            self._begin_settle(landing)
            self.backend.set_cursor_pos(*landing)
        elif event.kind == "drag" and event.window:
            self._drag_window_to_edge(event.window, target, event.direction, pos, monitor)

    def _caption_candidate(self, x: int, y: int) -> int | None:
        hwnd = self.backend.caption_window_at(x, y)
        if hwnd and self.model.screen_of(hwnd) == self.model.active:
            return hwnd
        return None

    # -- post-switch pointer settle ---------------------------------------------

    def _begin_settle(self, landing: tuple[int, int]) -> None:
        """Pin the pointer at ``landing`` briefly after a switch.

        Residual hand motion from a fast swipe would otherwise carry the
        cursor away from the landing point (Windows pointer acceleration
        amplifies it, sometimes all the way across the new screen or into the
        far edge, which can even trigger another switch). Mouse-move input is
        swallowed for the settle window so the pointer reliably appears and
        stays at the opposite side; edge switching is ignored until the window
        ends.
        """
        settle = self.config.settle_time_ms / 1000.0
        if settle <= 0:
            return
        self._settle_point = landing
        self._settle_until = self._clock() + settle
        self.backend.begin_pointer_lock()

    def _hold_settle_point(self) -> None:
        if (
            self._settle_point is not None
            and self.backend.get_cursor_pos() != self._settle_point
        ):
            # Fallback when the low-level hook is unavailable, or for input
            # that slipped through before the hook was installed: put the
            # pointer back at the landing point.
            self.backend.set_cursor_pos(*self._settle_point)
        self.detector.disarm()

    def _finish_settle(self) -> None:
        point = self._settle_point
        self._settle_point = None
        self._settle_until = None
        self.backend.end_pointer_lock()
        if point is not None:
            self.backend.set_cursor_pos(*point)
        self.detector.disarm()

    def _update_drag_tracking(self, pos: tuple[int, int], lmb_down: bool) -> int | None:
        """Detect a window being dragged by its title bar, whatever its UI toolkit.

        Classic Win32 frames answer WM_NCHITTEST with HTCAPTION on the caption,
        which gives an immediate candidate through ``caption_at_point``.
        Chromium/Electron and other custom-chrome windows (VS Code, Chrome,
        Edge, QQ, WinUI apps, ...) report HTCLIENT there instead, because they
        start the native drag themselves. For those a second, toolkit-agnostic
        signal is used: while the left button is held, did the window under the
        press point move together with the pointer? Text selection, in-app
        drags and resizing never move the whole window that way.
        """
        if lmb_down and not self._prev_lmb_down:
            self._moving_window = None
            self._press_cursor = pos
            root = self.backend.root_window_at(pos[0], pos[1])
            if root and self.model.screen_of(root) == self.model.active:
                self._pressed_window = root
                self._press_rect = self.backend.get_window_rect(root)
            else:
                self._pressed_window = 0
                self._press_rect = None
        elif not lmb_down:
            self._pressed_window = 0
            self._press_cursor = None
            self._press_rect = None
            self._moving_window = None
        elif (
            self._moving_window is None
            and self._pressed_window
            and self._press_cursor is not None
            and self._press_rect is not None
        ):
            rect = self.backend.get_window_rect(self._pressed_window)
            if rect is None or not self.backend.is_window(self._pressed_window):
                self._pressed_window = 0
                self._press_rect = None
            elif (
                rect.width != self._press_rect.width
                or rect.height != self._press_rect.height
            ):
                # Restored from maximized, snapped or resized: measure from the
                # new geometry instead of the stale anchor.
                self._press_cursor = pos
                self._press_rect = rect
            else:
                cursor_dx = pos[0] - self._press_cursor[0]
                cursor_dy = pos[1] - self._press_cursor[1]
                window_dx = rect.left - self._press_rect.left
                window_dy = rect.top - self._press_rect.top
                travel = abs(cursor_dx) + abs(cursor_dy)
                window_travel = abs(window_dx) + abs(window_dy)
                tolerance = max(DRAG_MIN_TOLERANCE_PX, travel // 4)
                if (
                    travel >= DRAG_MIN_TRAVEL_PX
                    and window_travel >= 2
                    and abs(window_dx - cursor_dx) <= tolerance
                    and abs(window_dy - cursor_dy) <= tolerance
                ):
                    self._moving_window = self._pressed_window
        self._prev_lmb_down = lmb_down
        return self._moving_window

    def _drag_window_to_edge(
        self,
        hwnd: int,
        target: int,
        direction: int,
        pos: tuple[int, int],
        monitor: Rect,
    ) -> None:
        """Move a window that is being dragged by its caption to the next screen."""
        if self.model.screen_of(hwnd) != self.model.active:
            return
        if not self.backend.is_window(hwnd):
            return
        rect = self.backend.get_window_rect(hwnd)
        if rect is None:
            return
        # Preserve the grab point on the title bar while the cursor jumps to
        # the opposite side, so the drag continues naturally.
        grab_offset_x = pos[0] - rect.left
        landing = landing_point(
            monitor, direction, self.detector.landing_margin_px, pos[1]
        )
        self.model.move_window(hwnd, target)
        if not self._switch_to(target, dragged_hwnd=hwnd, trigger="drag"):
            return
        new_left = landing[0] - grab_offset_x
        self.backend.set_window_position(hwnd, new_left, rect.top)
        self._begin_settle(landing)
        self.backend.set_cursor_pos(*landing)

    # -- periodic window inventory -------------------------------------------

    def scan(self) -> None:
        """Reconcile tracked windows with the live desktop."""
        if self._shutdown_done or not self._started:
            return
        changed = False

        # 1. Forget windows that no longer exist.
        for hwnd in list(self.model.all_windows()):
            if not self.backend.is_window(hwnd):
                self.model.remove(hwnd)
                self.hidden_by_us.discard(hwnd)
                self.unhideable.discard(hwnd)
                changed = True
        for hwnd in list(self.hidden_by_us):
            if not self.backend.is_window(hwnd):
                self.hidden_by_us.discard(hwnd)

        # 2. Finish transitions for windows we hid (retry after async or hung calls).
        for hwnd in list(self.hidden_by_us):
            screen = self.model.screen_of(hwnd)
            if screen is None:
                self.hidden_by_us.discard(hwnd)
                continue
            if screen == self.model.active:
                if self._reveal_tracked(hwnd):
                    changed = True
            elif self.backend.is_visible(hwnd):
                # The application re-showed the window, or an asynchronous hide
                # has not landed yet. Hide it again.
                self.backend.hide_window(hwnd)

        visible = self.backend.list_manageable_windows()
        visible_set = set(visible)

        # 3. Hide managed windows of inactive screens that are visible
        #    (for example a window the user showed via a tray icon).
        for hwnd in visible:
            screen = self.model.screen_of(hwnd)
            if screen is not None and screen != self.model.active:
                if self._hide_tracked(hwnd):
                    changed = True

        # 4. Adopt windows we have never seen before.
        fresh = [hwnd for hwnd in visible if self.model.screen_of(hwnd) is None]
        if fresh:
            self._adopt(fresh)
            changed = True
            log.info(
                "Adopted %d new window(s) on screen %d",
                len(fresh),
                self.model.active + 1,
            )

        # Keep the hidden set consistent with the tracked windows.
        tracked = set(self.model.assignments)
        self.hidden_by_us &= tracked
        self.unhideable &= tracked

        # Remember z-order for focus fallback. Hidden windows are not listed by
        # the backend, so keep their relative order from the previous snapshot.
        self.zorder = list(visible) + [
            hwnd for hwnd in self.zorder if hwnd not in visible_set and hwnd in tracked
        ]

        if changed:
            self._persist_state()
            self._notify_inventory()
        elif self._state_dirty:
            # A previous write failed because the file was briefly locked by
            # another process; try again now that some time has passed.
            self._persist_state()

    def _adopt(self, fresh: list[int]) -> None:
        """Assign newly seen windows to the active screen (or their owner's screen)."""
        fresh_set = set(fresh)
        pending = list(fresh)
        while pending:
            deferred: list[int] = []
            progress = False
            for hwnd in pending:
                owner = self.backend.get_owner(hwnd)
                # Wait until the owner has been assigned in this batch, so a
                # dialog that is z-ordered above its parent still follows it.
                if owner and owner in fresh_set and self.model.screen_of(owner) is None:
                    deferred.append(hwnd)
                    continue
                target = self.model.active
                if owner:
                    owner_screen = self.model.screen_of(owner)
                    if owner_screen is not None:
                        target = owner_screen
                self.model.assign(hwnd, target)
                if target != self.model.active:
                    self._hide_tracked(hwnd)
                progress = True
            if not progress:
                # Ownership cycle (should never happen on Windows): use the active screen.
                for hwnd in deferred:
                    self.model.assign(hwnd, self.model.active)
                break
            pending = deferred

    # -- hide / reveal helpers ---------------------------------------------------

    def _hide_tracked(self, hwnd: int) -> bool:
        """Hide a tracked window if it is visible.

        Returns True when the window was newly added to ``hidden_by_us`` so the
        caller knows the persisted state changed.
        """
        if not self.backend.is_window(hwnd):
            self.hidden_by_us.discard(hwnd)
            self.unhideable.discard(hwnd)
            return False
        if hwnd in self.unhideable:
            # Windows of elevated processes cannot be hidden from a normal
            # process (UIPI); keep them visible instead of retrying forever.
            return False
        if not self.backend.is_visible(hwnd):
            # Already invisible (minimized to tray, system-cloaked, ...). Leave it
            # alone: only hide windows we can actually see.
            return False
        self.backend.hide_window(hwnd)
        if self.backend.is_visible(hwnd):
            self.unhideable.add(hwnd)
            log.warning(
                "Cannot hide window hwnd=%s (probably an elevated app); "
                "it will stay visible on every virtual screen",
                hwnd,
            )
            return False
        newly_hidden = hwnd not in self.hidden_by_us
        self.hidden_by_us.add(hwnd)
        return newly_hidden

    def _reveal_tracked(self, hwnd: int) -> bool:
        """Show a window that we hid; returns True if it left ``hidden_by_us``."""
        if hwnd not in self.hidden_by_us:
            return False
        if not self.backend.is_window(hwnd):
            self.hidden_by_us.discard(hwnd)
            return True
        if self.backend.is_visible(hwnd):
            self.hidden_by_us.discard(hwnd)
            return True
        self.backend.show_window(hwnd)
        if self.backend.is_visible(hwnd):
            self.hidden_by_us.discard(hwnd)
            return True
        # Hung application with an asynchronous command still in flight; the
        # next scan retries and removes the handle once it is visible.
        return False

    # -- screen switching ------------------------------------------------------

    def step(self, direction: int, trigger: str = "shortcut") -> bool:
        """Switch one screen left (-1) or right (+1); no wrap-around.

        Used by the keyboard shortcuts and the tray menu. Like an edge switch,
        a successful switch moves the pointer to the opposite side of the
        screen so every way of switching behaves the same.
        """
        target = self.model.adjacent(direction)
        if target is None:
            return False
        # A keyboard/tray switch must not immediately trigger the edge the
        # pointer might currently be resting on.
        self.detector.disarm()
        if not self._switch_to(target, trigger=trigger):
            return False
        monitor = self.backend.get_primary_monitor_rect()
        _, cursor_y = self.backend.get_cursor_pos()
        landing = landing_point(
            monitor, direction, self.detector.landing_margin_px, cursor_y
        )
        self._begin_settle(landing)
        self.backend.set_cursor_pos(*landing)
        return True

    def prev_screen(self, trigger: str = "shortcut") -> bool:
        return self.step(-1, trigger)

    def next_screen(self, trigger: str = "shortcut") -> bool:
        return self.step(1, trigger)

    def _switch_to(
        self,
        target: int,
        dragged_hwnd: int | None = None,
        trigger: str = "edge",
    ) -> bool:
        old = self.model.active
        if target == old or not (0 <= target < self.model.screen_count):
            return False

        # Hide the old screen's windows first.
        for hwnd in self.model.windows_for(old):
            if hwnd == dragged_hwnd:
                continue
            self._hide_tracked(hwnd)

        self.model.set_active(target)

        # Reveal the target screen's windows.
        for hwnd in self.model.windows_for(target):
            self._reveal_tracked(hwnd)

        self._restore_focus(target, dragged_hwnd)
        self._persist_state()
        log.info(
            "Switched to screen %d/%d via %s (%d window(s) here)",
            target + 1,
            self.model.screen_count,
            trigger,
            self.model.window_count(target),
        )
        self._notify_switched()
        return True

    def _restore_focus(self, target: int, dragged_hwnd: int | None) -> None:
        if dragged_hwnd and self.backend.is_window(dragged_hwnd):
            self.backend.bring_to_top(dragged_hwnd)
            if self.backend.get_foreground_window() != dragged_hwnd:
                self.backend.force_foreground(dragged_hwnd)
            self.model.record_foreground(dragged_hwnd)
            return

        foreground = self.backend.get_foreground_window()
        if foreground and self.model.screen_of(foreground) == target:
            self.model.record_foreground(foreground)
            return

        candidate = self.model.last_active.get(target)
        if not self._focusable(candidate, target):
            candidate = None
            for hwnd in self.zorder:
                if self.model.screen_of(hwnd) == target and self._focusable(hwnd, target):
                    candidate = hwnd
                    break
            if candidate is None:
                for hwnd in self.model.windows_for(target):
                    if self._focusable(hwnd, target):
                        candidate = hwnd
                        break
        if candidate:
            self.backend.force_foreground(candidate)
            self.model.record_foreground(candidate)

    def _focusable(self, hwnd: int | None, screen: int) -> bool:
        return bool(
            hwnd
            and self.model.screen_of(hwnd) == screen
            and self.backend.is_window(hwnd)
            and self.backend.is_visible(hwnd)
            and not self.backend.is_minimized(hwnd)
        )

    # -- pause / configuration / bulk actions ------------------------------------

    def set_paused(self, paused: bool) -> None:
        paused = bool(paused)
        if paused == self.paused:
            return
        self.paused = paused
        log.info("Edge switching %s", "paused" if paused else "resumed")
        if self.on_paused_changed is not None:
            try:
                self.on_paused_changed(paused)
            except Exception:
                log.exception("on_paused_changed callback failed")

    def apply_config(self, new_config: Config) -> None:
        """Apply validated settings live and save them via the UI layer."""
        new_config = new_config.normalized()
        old_count = self.model.screen_count
        self.config = new_config
        self.detector.configure(new_config.edge_zone_px, new_config.cursor_landing_margin_px)
        if new_config.screen_count != old_count:
            self.model.set_screen_count(new_config.screen_count)
            self._reconcile_visibility()
            self._persist_state()
        self._notify_inventory()

    def _reconcile_visibility(self) -> None:
        """Make every tracked window's visibility match its screen."""
        for hwnd in list(self.model.all_windows()):
            if not self.backend.is_window(hwnd):
                self.model.remove(hwnd)
                self.hidden_by_us.discard(hwnd)
                self.unhideable.discard(hwnd)
                continue
            should_hide = self.model.screen_of(hwnd) != self.model.active
            if should_hide:
                self._hide_tracked(hwnd)
            else:
                self._reveal_tracked(hwnd)

    def gather_all_windows(self) -> int:
        """Pull every tracked window onto the active virtual screen."""
        moved = 0
        for hwnd in list(self.model.all_windows()):
            if self.model.screen_of(hwnd) != self.model.active:
                self.model.move_window(hwnd, self.model.active)
                self._reveal_tracked(hwnd)
                moved += 1
        if moved:
            self._persist_state()
            self._notify_inventory()
        return moved

    # -- helpers ---------------------------------------------------------------

    def window_counts(self) -> list[int]:
        return [self.model.window_count(i) for i in range(self.model.screen_count)]

    def _persist_state(self) -> None:
        entries: list[StateEntry] = []
        for hwnd, screen in self.model.assignments.items():
            identity = self.backend.get_window_identity(hwnd)
            if identity is None:
                continue
            pid, cls = identity
            entries.append(
                StateEntry(
                    hwnd=hwnd,
                    pid=pid,
                    cls=cls,
                    screen=screen,
                    hidden=hwnd in self.hidden_by_us,
                )
            )
        state = SessionState(
            active_screen=self.model.active,
            screen_count=self.model.screen_count,
            entries=tuple(entries),
        )
        was_dirty = self._state_dirty
        try:
            save_state(self._state_path, state)
        except OSError:
            self._state_dirty = True
            if not was_dirty:
                log.warning("Could not save session state; will retry", exc_info=True)
        else:
            self._state_dirty = False

    def _restore_session(self) -> bool:
        loaded = load_state(self._state_path)
        if loaded is None:
            return False
        count = self.model.screen_count
        restored: list[tuple[StateEntry, int]] = []
        for entry in loaded.entries:
            if not self.backend.is_window(entry.hwnd):
                continue
            if self.backend.get_window_identity(entry.hwnd) != (entry.pid, entry.cls):
                continue
            target = min(max(entry.screen, 0), count - 1)
            self.model.assign(entry.hwnd, target)
            restored.append((entry, target))
        if not restored:
            return False

        active = min(max(loaded.active_screen, 0), count - 1)
        self.model.set_active(active)
        for entry, target in restored:
            hwnd = entry.hwnd
            if target != active:
                if self.backend.is_visible(hwnd):
                    self._hide_tracked(hwnd)
                elif entry.hidden:
                    # Still invisible from the crashed run; claim it so it is
                    # revealed when the user returns to that screen.
                    self.hidden_by_us.add(hwnd)
            elif entry.hidden:
                # Hidden by the crashed run but now on the active screen.
                self.hidden_by_us.add(hwnd)
                self._reveal_tracked(hwnd)
        return True

    def _notify_switched(self) -> None:
        if self.on_switched is not None:
            try:
                self.on_switched()
            except Exception:
                log.exception("on_switched callback failed")

    def _notify_inventory(self) -> None:
        if self.on_inventory_changed is not None:
            try:
                self.on_inventory_changed()
            except Exception:
                log.exception("on_inventory_changed callback failed")
