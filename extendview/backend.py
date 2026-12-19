"""High-level window-management backend backed by real Windows APIs."""

from __future__ import annotations

import logging
import os

from . import winapi
from .geometry import Rect

log = logging.getLogger(__name__)

BUTTON_VKS = {
    "left": winapi.VK_LBUTTON,
    "right": winapi.VK_RBUTTON,
    "middle": winapi.VK_MBUTTON,
    "x1": winapi.VK_XBUTTON1,
    "x2": winapi.VK_XBUTTON2,
}

# Shell surfaces that are technically top-level windows with a title but must
# never be treated as applications (desktop, taskbar, Start menu, Task View).
IGNORED_CLASSES = frozenset(
    {
        "Progman",
        "WorkerW",
        "Shell_TrayWnd",
        "Shell_SecondaryTrayWnd",
        "Windows.UI.Core.CoreWindow",
        "MultitaskingViewFrame",
        "ForegroundStaging",
        "ApplicationManager_DesktopShellWindow",
        "TaskListThumbnailWnd",
        "EdgeUiInputTopWndClass",
        "NarratorHelperWindow",
        "Shell_InputSwitchTopLevelWindow",
        "Windows.Internal.Shell.TabProxyWindow",
        "Xaml_WindowedPopupClass",
    }
)

MIN_WINDOW_WIDTH = 48
MIN_WINDOW_HEIGHT = 32
TITLE_BAR_FALLBACK_HEIGHT_DIP = 36


class MouseMoveGate:
    """Swallow mouse-move input for a short window after a screen switch.

    A fast swipe keeps producing pointer movement after the cursor reached the
    edge. Without this gate that residual motion (amplified by Windows pointer
    acceleration) carries the pointer across the new screen, making it look as
    though the switch never moved the cursor to the opposite side. The
    low-level hook is installed only for the settle window and removed
    immediately afterwards, so it adds no overhead to normal pointer input.
    """

    def __init__(self) -> None:
        self._hook = 0
        self._proc = None
        self._active = False

    @property
    def active(self) -> bool:
        return self._active

    def start(self) -> bool:
        if self._active:
            return True
        try:
            if self._proc is None:
                self._proc = winapi.HOOKPROC(self._callback)
            hook = winapi.set_mouse_ll_hook(self._proc)
        except Exception:
            log.exception("Low-level mouse hook could not be installed")
            return False
        if not hook:
            log.warning("Low-level mouse hook was refused; re-centering the pointer instead")
            return False
        self._hook = hook
        self._active = True
        return True

    def stop(self) -> None:
        self._active = False
        hook, self._hook = self._hook, 0
        if hook:
            winapi.unhook_windows_hook(hook)

    def _callback(self, n_code, w_param, l_param):
        if n_code == winapi.HC_ACTION and w_param == winapi.WM_MOUSEMOVE and self._active:
            return 1  # swallow the mouse-move event
        return winapi.call_next_hook(self._hook, n_code, w_param, l_param)


class WindowsBackend:
    """Adapter between :class:`~extendview.controller.Controller` and Win32."""

    def __init__(self) -> None:
        self._own_pid = os.getpid()
        self._dpi_scale = max(1.0, winapi.get_system_dpi() / 96.0)
        self._move_gate = MouseMoveGate()

    # -- basic queries ---------------------------------------------------

    @property
    def dpi_scale(self) -> float:
        return self._dpi_scale

    def get_cursor_pos(self) -> tuple[int, int]:
        return winapi.get_cursor_pos()

    def set_cursor_pos(self, x: int, y: int) -> None:
        winapi.set_cursor_pos(x, y)

    def is_button_down(self, button: str) -> bool:
        return winapi.is_key_down(BUTTON_VKS[button])

    def get_primary_monitor_rect(self) -> Rect:
        return winapi.get_primary_monitor_rect()

    # -- window state -----------------------------------------------------

    def is_window(self, hwnd: int) -> bool:
        return winapi.is_window(hwnd)

    def is_minimized(self, hwnd: int) -> bool:
        return winapi.is_minimized(hwnd)

    def is_visible(self, hwnd: int) -> bool:
        """True if the window is shown on screen and not cloaked by the system.

        DWMWA_CLOAK cannot be set on windows of other processes (Windows
        returns E_ACCESSDENIED), so ExtendView hides foreign windows with
        ``ShowWindow(SW_HIDE)`` and restores them with ``SW_SHOWNA``, which
        keeps their maximized/minimized state and does not steal focus.
        """
        return winapi.is_window_visible(hwnd) and not winapi.is_window_cloaked(hwnd)

    def get_window_rect(self, hwnd: int) -> Rect | None:
        return winapi.get_window_rect(hwnd)

    def get_window_identity(self, hwnd: int) -> tuple[int, str] | None:
        """Return ``(pid, class_name)`` used to validate persisted handles."""
        if not winapi.is_window(hwnd):
            return None
        pid = winapi.get_window_pid(hwnd)
        cls = winapi.get_class_name(hwnd)
        if pid <= 0 or not cls:
            return None
        return pid, cls

    def get_owner(self, hwnd: int) -> int:
        return winapi.get_owner_window(hwnd)

    # -- hidden / shown -----------------------------------------------------

    def hide_window(self, hwnd: int) -> None:
        """Hide a top-level window (removes it from screen, taskbar and Alt+Tab).

        The window's thread keeps running and its placement/state is preserved.
        Hung applications are asked asynchronously so the poll loop never blocks.
        """
        if winapi.is_hung_window(hwnd):
            winapi.show_window_async(hwnd, winapi.SW_HIDE)
        else:
            winapi.show_window(hwnd, winapi.SW_HIDE)

    def show_window(self, hwnd: int) -> None:
        """Show a hidden window in its current state without activating it.

        ``SW_SHOWNA`` (unlike ``SW_SHOWNOACTIVATE``) preserves maximized and
        minimized states: a maximized window stays maximized, a minimized one
        returns to the taskbar still minimized.
        """
        if winapi.is_hung_window(hwnd):
            winapi.show_window_async(hwnd, winapi.SW_SHOWNA)
        else:
            winapi.show_window(hwnd, winapi.SW_SHOWNA)

    # -- post-switch pointer settle -------------------------------------------

    def begin_pointer_lock(self) -> bool:
        """Start swallowing mouse-move input; returns False if unsupported."""
        return self._move_gate.start()

    def end_pointer_lock(self) -> None:
        self._move_gate.stop()

    # -- foreground / z-order ---------------------------------------------

    def get_foreground_window(self) -> int:
        return winapi.get_foreground_window()

    def bring_to_top(self, hwnd: int) -> None:
        winapi.bring_window_to_top(hwnd)

    def force_foreground(self, hwnd: int) -> bool:
        """Bring ``hwnd`` to the foreground even though we do not own focus.

        Windows normally refuses ``SetForegroundWindow`` from a background
        process, so this combines thread-input attachment with an Alt-tap
        fallback that satisfies the foreground lock.
        """
        if (
            not winapi.is_window(hwnd)
            or winapi.is_minimized(hwnd)
            or not winapi.is_window_visible(hwnd)
        ):
            return False
        if winapi.get_foreground_window() == hwnd:
            return True

        foreground = winapi.get_foreground_window()
        current_tid = winapi.get_current_thread_id()
        target_tid = winapi.get_window_thread_id(hwnd)
        foreground_tid = winapi.get_window_thread_id(foreground) if foreground else 0
        attached: list[int] = []
        for tid in (foreground_tid, target_tid):
            if tid and tid != current_tid and tid not in attached:
                if winapi.attach_thread_input(current_tid, tid, True):
                    attached.append(tid)
        try:
            winapi.bring_window_to_top(hwnd)
            winapi.set_foreground_window(hwnd)
        finally:
            for tid in attached:
                winapi.attach_thread_input(current_tid, tid, False)
        if winapi.get_foreground_window() == hwnd:
            return True

        # Fallback: briefly tap Alt. Windows treats the resulting input as
        # user activity and lets SetForegroundWindow through.
        winapi.keybd_event(winapi.VK_MENU, False)
        try:
            winapi.bring_window_to_top(hwnd)
            winapi.set_foreground_window(hwnd)
        finally:
            winapi.keybd_event(winapi.VK_MENU, True)
        ok = winapi.get_foreground_window() == hwnd
        if not ok:
            log.debug("Could not bring hwnd=%s to the foreground", hwnd)
        return ok

    def set_window_position(self, hwnd: int, x: int, y: int) -> None:
        winapi.set_window_position(hwnd, x, y)

    # -- window discovery ---------------------------------------------------

    def list_manageable_windows(self) -> list[int]:
        """Top-level application windows that are currently visible, top-first."""
        result: list[int] = []
        for hwnd in winapi.enum_top_level_windows():
            if self._is_manageable(hwnd):
                result.append(hwnd)
        return result

    def _is_manageable(self, hwnd: int) -> bool:
        try:
            if not winapi.is_window_visible(hwnd):
                return False
            style = winapi.get_window_style(hwnd)
            if not (style & winapi.WS_VISIBLE):
                return False
            exstyle = winapi.get_window_exstyle(hwnd)
            if exstyle & winapi.WS_EX_TOOLWINDOW:
                return False
            if winapi.get_window_title_length(hwnd) <= 0:
                return False
            if winapi.get_window_pid(hwnd) == self._own_pid:
                return False
            if winapi.get_class_name(hwnd) in IGNORED_CLASSES:
                return False
            # Windows cloaks UWP apps that are suspended, windows on other
            # virtual desktops and the windows we hide ourselves. None of them
            # should be adopted as a new application window.
            if winapi.is_window_cloaked(hwnd):
                return False
            rect = winapi.get_window_rect(hwnd)
            if rect is None or rect.width < MIN_WINDOW_WIDTH or rect.height < MIN_WINDOW_HEIGHT:
                return False
            return True
        except OSError:
            return False

    def caption_window_at(self, x: int, y: int) -> int:
        """Return the top-level window whose title bar is at screen point (x, y).

        Returns 0 when the point is not on a draggable caption (client area,
        buttons, borders, another process's overlay, our own UI, ...).

        This is a fast path for classic Win32 frames; Chromium/Electron and
        other custom-chrome windows answer HTCLIENT here and are recognised by
        the controller's window-follows-pointer tracking instead.
        """
        child = winapi.window_from_point(x, y)
        if not child:
            return 0
        root = winapi.get_root_window(child)
        if not root:
            return 0
        try:
            if winapi.get_window_pid(root) == self._own_pid:
                return 0
            hit = winapi.send_nc_hittest(root, x, y)
            if hit is not None:
                return root if hit == winapi.HTCAPTION else 0
            # Unresponsive window: fall back to a simple title-bar band check.
            rect = winapi.get_window_rect(root)
            if rect is None:
                return 0
            band = max(8, int(TITLE_BAR_FALLBACK_HEIGHT_DIP * self._dpi_scale))
            if rect.left <= x < rect.right and rect.top <= y <= rect.top + band:
                return root
        except OSError:
            return 0
        return 0

    def root_window_at(self, x: int, y: int) -> int:
        """Top-level window of another process under the screen point, or 0."""
        child = winapi.window_from_point(x, y)
        if not child:
            return 0
        root = winapi.get_root_window(child)
        if not root:
            return 0
        try:
            if winapi.get_window_pid(root) == self._own_pid:
                return 0
        except OSError:
            return 0
        return root
