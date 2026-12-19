"""Pure, OS-independent bookkeeping for virtual screens and their windows."""

from __future__ import annotations

from typing import Iterable


class WorkspaceModel:
    """Maps top-level window handles to virtual screens.

    The model knows nothing about Win32: it only tracks which window belongs to
    which virtual screen, which screen is active, and which window was last
    focused on each screen (so focus can be restored when coming back).
    """

    def __init__(self, screen_count: int, active: int = 0) -> None:
        self.screen_count = max(1, int(screen_count))
        self.active = self._clamp_screen(active)
        self.assignments: dict[int, int] = {}
        self.last_active: dict[int, int] = {}

    def _clamp_screen(self, screen: int) -> int:
        return max(0, min(self.screen_count - 1, int(screen)))

    # -- queries ---------------------------------------------------------

    def all_windows(self) -> list[int]:
        return list(self.assignments.keys())

    def screen_of(self, hwnd: int | None) -> int | None:
        if not hwnd:
            return None
        return self.assignments.get(hwnd)

    def windows_for(self, screen: int) -> list[int]:
        return [hwnd for hwnd, owner in self.assignments.items() if owner == screen]

    def window_count(self, screen: int) -> int:
        return sum(1 for owner in self.assignments.values() if owner == screen)

    def adjacent(self, direction: int) -> int | None:
        """Return the neighbouring screen index, or ``None`` at either end."""
        step = 1 if direction > 0 else -1
        target = self.active + step
        if 0 <= target < self.screen_count:
            return target
        return None

    # -- mutations -------------------------------------------------------

    def assign(self, hwnd: int, screen: int) -> None:
        screen = self._clamp_screen(screen)
        previous = self.assignments.get(hwnd)
        if previous is not None and previous != screen:
            if self.last_active.get(previous) == hwnd:
                del self.last_active[previous]
        self.assignments[hwnd] = screen

    def remove(self, hwnd: int) -> None:
        self.assignments.pop(hwnd, None)
        for screen in [s for s, w in self.last_active.items() if w == hwnd]:
            del self.last_active[screen]

    def move_window(self, hwnd: int, target_screen: int) -> bool:
        if hwnd not in self.assignments:
            return False
        self.assign(hwnd, target_screen)
        return True

    def set_active(self, screen: int) -> None:
        self.active = self._clamp_screen(screen)

    def record_foreground(self, hwnd: int) -> None:
        screen = self.screen_of(hwnd)
        if screen is not None:
            self.last_active[screen] = hwnd

    def set_screen_count(self, count: int) -> None:
        """Change the number of virtual screens.

        Shrinking merges windows of removed screens into the new last screen;
        growing just adds empty screens.
        """
        new_count = max(1, int(count))
        if new_count < self.screen_count:
            last = new_count - 1
            for hwnd, screen in list(self.assignments.items()):
                if screen >= new_count:
                    self.assignments[hwnd] = last
            remapped: dict[int, int] = {}
            for screen, hwnd in sorted(self.last_active.items()):
                mapped = min(screen, last)
                if self.screen_of(hwnd) != mapped:
                    continue
                # Prefer a window that was recorded on the surviving screen itself.
                if mapped not in remapped or screen == mapped:
                    remapped[mapped] = hwnd
            self.last_active = remapped
        self.screen_count = new_count
        self.active = min(self.active, new_count - 1)

    def gather_all(self, screen: int | None = None) -> list[int]:
        """Move every window to ``screen`` (defaults to the active screen)."""
        target = self.active if screen is None else self._clamp_screen(screen)
        moved: list[int] = []
        for hwnd, current in list(self.assignments.items()):
            if current != target:
                self.assignments[hwnd] = target
                moved.append(hwnd)
        # Drop stale last-active pointers to windows that changed screens.
        self.last_active = {
            screen: hwnd
            for screen, hwnd in self.last_active.items()
            if self.screen_of(hwnd) == screen
        }
        return moved

    def prune(self, existing: Iterable[int]) -> list[int]:
        """Remove windows that no longer exist and return the removed handles."""
        live = set(existing)
        removed = [hwnd for hwnd in self.assignments if hwnd not in live]
        for hwnd in removed:
            self.remove(hwnd)
        return removed
