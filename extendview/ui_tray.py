"""Native Windows notification-area (system tray) icon built with ctypes.

This replaces third-party tray libraries so ExtendView needs nothing beyond
the Python standard library: any Python 3.10+ installation can run it.
"""

from __future__ import annotations

import ctypes
import logging
import sys
from ctypes import wintypes
from pathlib import Path
from typing import Callable

from . import winapi

log = logging.getLogger(__name__)

user32 = ctypes.WinDLL("user32", use_last_error=True)
shell32 = ctypes.WinDLL("shell32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

LRESULT = ctypes.c_ssize_t
WPARAM = ctypes.c_size_t
LPARAM = ctypes.c_ssize_t
WNDPROC = ctypes.WINFUNCTYPE(LRESULT, wintypes.HWND, wintypes.UINT, WPARAM, LPARAM)

# -- constants ---------------------------------------------------------------

NIM_ADD = 0x00000000
NIM_MODIFY = 0x00000001
NIM_DELETE = 0x00000002

NIF_MESSAGE = 0x00000001
NIF_ICON = 0x00000002
NIF_TIP = 0x00000004

WM_NULL = 0x0000
WM_DESTROY = 0x0002
WM_CONTEXTMENU = 0x007B
WM_APP = 0x8000
WM_LBUTTONUP = 0x0202
WM_RBUTTONUP = 0x0205
WM_TRAY_CALLBACK = WM_APP + 1

MF_STRING = 0x00000000
MF_GRAYED = 0x00000001
MF_CHECKED = 0x00000008
MF_SEPARATOR = 0x00000800

TPM_RIGHTBUTTON = 0x0002
TPM_BOTTOMALIGN = 0x0020
TPM_RETURNCMD = 0x0100

IMAGE_ICON = 1
LR_LOADFROMFILE = 0x00000010
SM_CXSMICON = 49
SM_CYSMICON = 50
IDI_APPLICATION = 32512

# Menu command ids.
CMD_HEADER = 1
CMD_PREV = 2
CMD_NEXT = 3
CMD_PAUSE = 4
CMD_GATHER = 5
CMD_SETTINGS = 6
CMD_QUIT = 7

COMMAND_ACTIONS = {
    CMD_PREV: "prev",
    CMD_NEXT: "next",
    CMD_PAUSE: "toggle_pause",
    CMD_GATHER: "gather",
    CMD_SETTINGS: "settings",
    CMD_QUIT: "quit",
}

CLASS_NAME = "ExtendViewTrayWindow"


def _asset_dir() -> Path:
    """Directory holding bundled assets, both from source and in a frozen exe."""
    base = getattr(sys, "_MEIPASS", None)
    if base:
        candidate = Path(base) / "extendview" / "assets"
        if candidate.is_dir():
            return candidate
    return Path(__file__).resolve().parent / "assets"


ICON_PATH = _asset_dir() / "extendview.ico"

_instances: dict[int, "TrayIcon"] = {}
_class_atom = 0
_wnd_proc_ref = None


# -- structures ----------------------------------------------------------------

class GUID(ctypes.Structure):
    _fields_ = [
        ("Data1", wintypes.DWORD),
        ("Data2", wintypes.WORD),
        ("Data3", wintypes.WORD),
        ("Data4", ctypes.c_ubyte * 8),
    ]


class NOTIFYICONDATAW(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("hWnd", wintypes.HWND),
        ("uID", wintypes.UINT),
        ("uFlags", wintypes.UINT),
        ("uCallbackMessage", wintypes.UINT),
        ("hIcon", wintypes.HICON),
        ("szTip", wintypes.WCHAR * 128),
        ("dwState", wintypes.DWORD),
        ("dwStateMask", wintypes.DWORD),
        ("szInfo", wintypes.WCHAR * 256),
        ("uVersion", wintypes.UINT),
        ("szInfoTitle", wintypes.WCHAR * 64),
        ("dwInfoFlags", wintypes.DWORD),
        ("guidItem", GUID),
        ("hBalloonIcon", wintypes.HICON),
    ]


class WNDCLASSEXW(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.UINT),
        ("style", wintypes.UINT),
        ("lpfnWndProc", WNDPROC),
        ("cbClsExtra", ctypes.c_int),
        ("cbWndExtra", ctypes.c_int),
        ("hInstance", wintypes.HINSTANCE),
        ("hIcon", wintypes.HICON),
        ("hCursor", wintypes.HANDLE),
        ("hbrBackground", wintypes.HBRUSH),
        ("lpszMenuName", wintypes.LPCWSTR),
        ("lpszClassName", wintypes.LPCWSTR),
        ("hIconSm", wintypes.HICON),
    ]


def _proto(func, argtypes, restype) -> None:
    func.argtypes = argtypes
    func.restype = restype


_proto(user32.RegisterClassExW, [ctypes.POINTER(WNDCLASSEXW)], wintypes.ATOM)
_proto(user32.DefWindowProcW, [wintypes.HWND, wintypes.UINT, WPARAM, LPARAM], LRESULT)
_proto(user32.DestroyWindow, [wintypes.HWND], wintypes.BOOL)
_proto(user32.RegisterWindowMessageW, [wintypes.LPCWSTR], wintypes.UINT)
_proto(user32.PostMessageW, [wintypes.HWND, wintypes.UINT, WPARAM, LPARAM], wintypes.BOOL)
_proto(
    user32.CreateWindowExW,
    [
        wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD,
        ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
        wintypes.HWND, wintypes.HMENU, wintypes.HINSTANCE, ctypes.c_void_p,
    ],
    wintypes.HWND,
)
_proto(user32.LoadImageW, [wintypes.HINSTANCE, wintypes.LPCWSTR, wintypes.UINT, ctypes.c_int, ctypes.c_int, wintypes.UINT], wintypes.HANDLE)
_proto(user32.LoadIconW, [wintypes.HINSTANCE, ctypes.c_void_p], wintypes.HICON)
_proto(user32.DestroyIcon, [wintypes.HICON], wintypes.BOOL)
_proto(user32.GetSystemMetrics, [ctypes.c_int], ctypes.c_int)
_proto(user32.CreatePopupMenu, [], wintypes.HMENU)
_proto(user32.AppendMenuW, [wintypes.HMENU, wintypes.UINT, ctypes.c_size_t, wintypes.LPCWSTR], wintypes.BOOL)
_proto(user32.TrackPopupMenu, [wintypes.HMENU, wintypes.UINT, ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.HWND, ctypes.c_void_p], ctypes.c_int)
_proto(user32.DestroyMenu, [wintypes.HMENU], wintypes.BOOL)
_proto(shell32.Shell_NotifyIconW, [wintypes.DWORD, ctypes.POINTER(NOTIFYICONDATAW)], wintypes.BOOL)
_proto(kernel32.GetModuleHandleW, [wintypes.LPCWSTR], wintypes.HMODULE)


def _as_int(value) -> int:
    if value is None:
        return 0
    if isinstance(value, int):
        return value
    return int(getattr(value, "value", 0) or 0)


def _global_wnd_proc(hwnd, msg, wparam, lparam):
    instance = _instances.get(_as_int(hwnd))
    if instance is not None:
        return instance._wnd_proc(hwnd, msg, wparam, lparam)
    return user32.DefWindowProcW(hwnd, msg, wparam, lparam)


def _ensure_class_registered() -> None:
    global _class_atom, _wnd_proc_ref
    if _class_atom:
        return
    _wnd_proc_ref = WNDPROC(_global_wnd_proc)
    wc = WNDCLASSEXW()
    wc.cbSize = ctypes.sizeof(WNDCLASSEXW)
    wc.lpfnWndProc = _wnd_proc_ref
    wc.hInstance = kernel32.GetModuleHandleW(None)
    wc.lpszClassName = CLASS_NAME
    atom = user32.RegisterClassExW(ctypes.byref(wc))
    if not atom:
        raise ctypes.WinError(ctypes.get_last_error())
    _class_atom = atom


class TrayIcon:
    """Tray icon with a context menu, implemented via ``Shell_NotifyIconW``.

    The icon lives in a hidden top-level window owned by the thread that
    created it. Tk's event loop dispatches Windows messages for the thread, so
    tray callbacks (and the popup menu loop) run on the Tk thread and can post
    actions straight into the application's action queue.
    """

    # English fallbacks used only if the application's label provider is incomplete.
    DEFAULT_LABELS = {
        "header": "ExtendView",
        "prev": "Previous Screen\tCtrl+Alt+Left",
        "next": "Next Screen\tCtrl+Alt+Right",
        "pause": "Pause Edge Switching\tCtrl+Alt+P",
        "gather": "Move All Windows Here",
        "settings": "Settings...",
        "quit": "Quit ExtendView",
    }

    def __init__(
        self,
        post_action: Callable[[str], None],
        labels: Callable[[], dict[str, str]],
        is_paused: Callable[[], bool],
    ) -> None:
        self._post_action = post_action
        self._labels_provider = labels
        self._is_paused = is_paused
        self._title = "ExtendView"
        self._hwnd = 0
        self._icon = 0
        self._visible = False
        self._taskbar_created = 0
        _ensure_class_registered()
        instance = kernel32.GetModuleHandleW(None)
        hwnd = user32.CreateWindowExW(
            0, CLASS_NAME, "ExtendView", 0, 0, 0, 0, 0,
            None, None, instance, None,
        )
        hwnd_int = _as_int(hwnd)
        if not hwnd_int:
            raise ctypes.WinError(ctypes.get_last_error())
        self._hwnd = hwnd_int
        _instances[hwnd_int] = self
        self._taskbar_created = int(user32.RegisterWindowMessageW("TaskbarCreated") or 0)
        self._icon = self._load_icon()

    # -- icon resource -------------------------------------------------------

    def _load_icon(self) -> int:
        cx = int(user32.GetSystemMetrics(SM_CXSMICON) or 16)
        cy = int(user32.GetSystemMetrics(SM_CYSMICON) or 16)
        if ICON_PATH.exists():
            handle = user32.LoadImageW(None, str(ICON_PATH), IMAGE_ICON, cx, cy, LR_LOADFROMFILE)
            if handle:
                return _as_int(handle)
            log.warning("Could not load %s; using the default application icon", ICON_PATH)
        return _as_int(user32.LoadIconW(None, ctypes.c_void_p(IDI_APPLICATION)))

    # -- notify data helpers --------------------------------------------------

    def _notify_data(self, flags: int) -> NOTIFYICONDATAW:
        data = NOTIFYICONDATAW()
        data.cbSize = ctypes.sizeof(NOTIFYICONDATAW)
        data.hWnd = self._hwnd
        data.uID = 1
        data.uFlags = flags
        data.uCallbackMessage = WM_TRAY_CALLBACK
        data.hIcon = self._icon
        data.szTip = self._title[:127]
        return data

    def _shell_notify(self, message: int, flags: int) -> bool:
        data = self._notify_data(flags)
        return bool(shell32.Shell_NotifyIconW(message, ctypes.byref(data)))

    # -- public API -----------------------------------------------------------

    def start(self) -> None:
        if self._visible:
            return
        if self._shell_notify(NIM_ADD, NIF_MESSAGE | NIF_ICON | NIF_TIP):
            self._visible = True
        else:
            raise RuntimeError("Shell_NotifyIconW(NIM_ADD) failed")

    def refresh(self, title: str) -> None:
        self._title = title or "ExtendView"
        if self._visible:
            self._shell_notify(NIM_MODIFY, NIF_TIP)

    def stop(self) -> None:
        if self._visible:
            self._shell_notify(NIM_DELETE, 0)
            self._visible = False
        if self._hwnd:
            _instances.pop(self._hwnd, None)
            user32.DestroyWindow(self._hwnd)
            self._hwnd = 0
        if self._icon:
            user32.DestroyIcon(self._icon)
            self._icon = 0

    # -- window procedure -------------------------------------------------------

    def _wnd_proc(self, hwnd, msg, wparam, lparam):
        if msg == WM_TRAY_CALLBACK:
            event = int(lparam) & 0xFFFF
            if event == WM_LBUTTONUP:
                self._post_action("settings")
            elif event in (WM_RBUTTONUP, WM_CONTEXTMENU):
                self._show_menu()
            return 0
        if self._taskbar_created and msg == self._taskbar_created:
            # Explorer restarted: the notification icon has to be added again.
            self._visible = False
            try:
                self.start()
            except Exception:
                log.exception("Could not re-add tray icon after Explorer restart")
            return 0
        if msg == WM_DESTROY:
            return 0
        return user32.DefWindowProcW(hwnd, msg, wparam, lparam)

    # -- context menu -----------------------------------------------------------

    def _show_menu(self) -> None:
        if not self._hwnd:
            return
        menu = user32.CreatePopupMenu()
        if not menu:
            return
        try:
            paused = bool(self._is_paused())
            try:
                supplied = self._labels_provider()
            except Exception:
                log.debug("Tray label provider failed", exc_info=True)
                supplied = {}
            labels = {**self.DEFAULT_LABELS, **(supplied or {})}
            pause_flags = MF_STRING | (MF_CHECKED if paused else 0)
            user32.AppendMenuW(menu, MF_STRING | MF_GRAYED, CMD_HEADER, labels["header"][:120])
            user32.AppendMenuW(menu, MF_SEPARATOR, 0, None)
            user32.AppendMenuW(menu, MF_STRING, CMD_PREV, labels["prev"])
            user32.AppendMenuW(menu, MF_STRING, CMD_NEXT, labels["next"])
            user32.AppendMenuW(menu, MF_SEPARATOR, 0, None)
            user32.AppendMenuW(menu, pause_flags, CMD_PAUSE, labels["pause"])
            user32.AppendMenuW(menu, MF_STRING, CMD_GATHER, labels["gather"])
            user32.AppendMenuW(menu, MF_SEPARATOR, 0, None)
            user32.AppendMenuW(menu, MF_STRING, CMD_SETTINGS, labels["settings"])
            user32.AppendMenuW(menu, MF_STRING, CMD_QUIT, labels["quit"])

            # The classic tray-menu dance: make our window foreground so the
            # menu closes when clicking elsewhere, then return focus afterwards.
            winapi.set_foreground_window(self._hwnd)
            x, y = winapi.get_cursor_pos()
            command = int(
                user32.TrackPopupMenu(
                    menu,
                    TPM_RETURNCMD | TPM_RIGHTBUTTON | TPM_BOTTOMALIGN,
                    x, y, 0, self._hwnd, None,
                )
            )
            user32.PostMessageW(self._hwnd, WM_NULL, 0, 0)
            if command:
                self._handle_command(command)
        finally:
            user32.DestroyMenu(menu)

    def _handle_command(self, command: int) -> None:
        action = COMMAND_ACTIONS.get(command)
        if action is not None:
            self._post_action(action)
