"""Edge-hit detection and cursor landing geometry.

The detector is a small, UI-independent state machine. Given the cursor
position and mouse button state on each tick it decides whether hitting the
left or right edge of the monitor should flip to the adjacent virtual screen
or move a window that is being dragged by its title bar.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Optional

from .geometry import Rect


@dataclass(frozen=True)
class EdgeEvent:
    """What the controller should do after the pointer reached an edge."""

    kind: str  # "switch" (plain cursor hit) or "drag" (title-bar drag)
    direction: int  # -1 = left edge (previous screen), +1 = right edge (next)
    window: Optional[int] = None  # dragged window handle for "drag" events


def landing_point(
    monitor: Rect, direction: int, margin_px: int, y: int
) -> tuple[int, int]:
    """Cursor position on the opposite side after a switch.

    Moving right (``direction > 0``) lands near the left edge, moving left
    lands near the right edge. The vertical position is preserved.
    """
    safe_margin = max(1, int(margin_px))
    max_margin = max(1, (monitor.width - 1) // 2)
    safe_margin = min(safe_margin, max_margin)
    if direction < 0:
        x = monitor.right - 1 - safe_margin
    else:
        x = monitor.left + safe_margin
    y = min(max(int(y), monitor.top), monitor.bottom - 1)
    return x, y


class EdgeDetector:
    """Detects deliberate edge hits while ignoring clicks and drags that are not captions."""

    def __init__(self, edge_zone_px: int = 2, landing_margin_px: int = 32) -> None:
        self.edge_zone_px = max(1, int(edge_zone_px))
        self.landing_margin_px = max(1, int(landing_margin_px))
        self._armed = True
        self._prev_lmb_down = False
        self._drag_candidate: int | None = None
        self._pending_drag_hit = False

    # -- configuration / control ----------------------------------------

    def configure(self, edge_zone_px: int, landing_margin_px: int) -> None:
        self.edge_zone_px = max(1, int(edge_zone_px))
        self.landing_margin_px = max(1, int(landing_margin_px))

    def disarm(self) -> None:
        """Require the pointer to leave the edge zone before the next trigger.

        Called after keyboard- or tray-initiated switches so a pointer that is
        resting on an edge does not immediately flip the screen again.
        """
        self._armed = False

    @property
    def armed(self) -> bool:
        return self._armed

    def edge_at(self, pos: tuple[int, int], monitor: Rect) -> int:
        """Return -1 on the left edge zone, +1 on the right edge zone, else 0."""
        x, y = pos
        if not monitor.contains(x, y):
            return 0
        if x <= monitor.left + self.edge_zone_px - 1:
            return -1
        if x >= monitor.right - self.edge_zone_px:
            return 1
        return 0

    # -- main tick -------------------------------------------------------

    def tick(
        self,
        *,
        pos: tuple[int, int],
        monitor: Rect,
        lmb_down: bool,
        other_down: bool,
        caption_at_point: Callable[[int, int], int | None] | None = None,
        paused: bool = False,
        drag_candidate: int | None = None,
    ) -> EdgeEvent | None:
        """Advance the state machine by one poll of the pointer.

        ``caption_at_point`` is only consulted on the tick where the left
        button transitions to "down". It must return the handle of a managed
        window whose title bar is under the given point.

        ``drag_candidate`` lets the caller supply a window that was confirmed
        to be dragged by other means (for example the window was observed
        following the pointer, which also covers applications whose custom
        title bars report HTCLIENT instead of HTCAPTION). Once a candidate is
        known it sticks for the rest of the button press.
        """
        x, y = pos
        pressed_now = lmb_down and not self._prev_lmb_down
        edge_dir = self.edge_at(pos, monitor)

        if pressed_now:
            if edge_dir:
                # Never start a switch or drag from a click that lands on the
                # edge itself; the pointer must arrive from inside the screen.
                self._drag_candidate = None
            else:
                candidate = (
                    caption_at_point(x, y) if caption_at_point is not None else None
                )
                if candidate is None:
                    candidate = drag_candidate
                self._drag_candidate = candidate
        elif not lmb_down:
            self._drag_candidate = None
        elif self._drag_candidate is None and drag_candidate is not None:
            self._drag_candidate = drag_candidate
        self._prev_lmb_down = lmb_down

        if not edge_dir:
            self._armed = True
            self._pending_drag_hit = False
            return None

        if paused or other_down:
            self._armed = False
            self._pending_drag_hit = False
            return None

        if not lmb_down:
            self._pending_drag_hit = False

        if lmb_down and self._drag_candidate is None:
            # The button is held at the edge but no dragged window is known
            # yet. Wait: a custom-chrome window can be confirmed as being
            # dragged a tick later, once it has visibly followed the pointer.
            # If the button is released first, a fresh approach is required.
            self._armed = False
            self._pending_drag_hit = True
            return None

        if self._pending_drag_hit and lmb_down and self._drag_candidate is not None:
            self._pending_drag_hit = False
            self._armed = False
            return EdgeEvent(kind="drag", direction=edge_dir, window=self._drag_candidate)

        if not self._armed:
            return None

        self._armed = False
        if lmb_down and self._drag_candidate is not None:
            return EdgeEvent(kind="drag", direction=edge_dir, window=self._drag_candidate)
        return EdgeEvent(kind="switch", direction=edge_dir)
