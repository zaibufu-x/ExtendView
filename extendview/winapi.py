"""Thin ctypes bindings for the Win32 / DWM APIs ExtendView relies on.

Only the small surface needed by the application is wrapped here. All
functions return plain Python values (``int`` handles, tuples, booleans) so the
rest of the code base never has to deal with ctypes objects.
"""

from __future__ import annotations

import ctypes
from ctypes import wintypes
from typing import Callable

from .geometry import Rect

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)
dwmapi = ctypes.WinDLL("dwmapi", use_last_error=True)

# Pointer-sized integer types (ExtendView targets 64-bit Windows, but these
# definitions stay correct on 32-bit too).
LRESULT = ctypes.c_ssize_t
LONG_PTR = ctypes.c_ssize_t
ULONG_PTR = ctypes.c_size_t
WPARAM = ctypes.c_size_t
LPARAM = ctypes.c_ssize_t

HWND = wintypes.HWND
WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, HWND, LPARAM)
HOOKPROC = ctypes.WINFUNCTYPE(LRESULT, ctypes.c_int, WPARAM, LPARAM)

# -- constants -----------------------------------------------------------

GWL_STYLE = -16
GWL_EXSTYLE = -20

WS_VISIBLE = 0x10000000
WS_EX_TOOLWINDOW = 0x00000080
WS_EX_TOPMOST = 0x00000008
WS_EX_NOACTIVATE = 0x08000000

GW_OWNER = 4
GA_ROOT = 2

SW_HIDE = 0
SW_SHOWNOACTIVATE = 4
SW_SHOW = 5
SW_SHOWNA = 8

SWP_NOSIZE = 0x0001
SWP_NOMOVE = 0x0002
SWP_NOZORDER = 0x0004
SWP_NOACTIVATE = 0x0010
SWP_SHOWWINDOW = 0x0040
SWP_FRAMECHANGED = 0x0020

WM_NCHITTEST = 0x0084
HTCAPTION = 2
SMTO_BLOCK = 0x0001
SMTO_ABORTIFHUNG = 0x0002

DWMWA_CLOAKED = 14

WH_MOUSE_LL = 14
HC_ACTION = 0
WM_MOUSEMOVE = 0x0200

MONITOR_DEFAULTTOPRIMARY = 1
ERROR_ALREADY_EXISTS = 183

VK_LBUTTON = 0x01
VK_RBUTTON = 0x02
VK_MBUTTON = 0x04
VK_XBUTTON1 = 0x05
VK_XBUTTON2 = 0x06
VK_MENU = 0x12
VK_KEYUP_FLAG = 0x0002

PROCESS_PER_MONITOR_DPI_AWARE = 2
DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2 = -4

HWND_TOP = wintypes.HWND(0)
HWND_TOPMOST = wintypes.HWND(-1)

_SINGLE_INSTANCE_MUTEX: int | None = None


# -- structures ----------------------------------------------------------

class MONITORINFO(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("rcMonitor", wintypes.RECT),
        ("rcWork", wintypes.RECT),
        ("dwFlags", wintypes.DWORD),
    ]


# -- prototypes ----------------------------------------------------------

def _proto(func, argtypes, restype) -> None:
    func.argtypes = argtypes
    func.restype = restype


_proto(user32.GetCursorPos, [ctypes.POINTER(wintypes.POINT)], wintypes.BOOL)
_proto(user32.GetSystemMetrics, [ctypes.c_int], ctypes.c_int)
_proto(user32.SetCursorPos, [ctypes.c_int, ctypes.c_int], wintypes.BOOL)
_proto(user32.GetAsyncKeyState, [ctypes.c_int], ctypes.c_short)
_proto(
    user32.MonitorFromPoint,
    [wintypes.POINT, wintypes.DWORD],
    wintypes.HANDLE,
)
_proto(
    user32.GetMonitorInfoW,
    [wintypes.HANDLE, ctypes.POINTER(MONITORINFO)],
    wintypes.BOOL,
)
_proto(user32.GetForegroundWindow, [], HWND)
_proto(user32.SetForegroundWindow, [HWND], wintypes.BOOL)
_proto(user32.BringWindowToTop, [HWND], wintypes.BOOL)
_proto(user32.ShowWindow, [HWND, ctypes.c_int], wintypes.BOOL)
_proto(user32.ShowWindowAsync, [HWND, ctypes.c_int], wintypes.BOOL)
_proto(user32.IsHungAppWindow, [HWND], wintypes.BOOL)
_proto(user32.IsWindow, [HWND], wintypes.BOOL)
_proto(user32.IsWindowVisible, [HWND], wintypes.BOOL)
_proto(user32.IsIconic, [HWND], wintypes.BOOL)
_proto(user32.GetWindowRect, [HWND, ctypes.POINTER(wintypes.RECT)], wintypes.BOOL)
_proto(
    user32.SetWindowPos,
    [HWND, HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.UINT],
    wintypes.BOOL,
)
if hasattr(user32, "GetWindowLongPtrW"):
    _get_window_long = user32.GetWindowLongPtrW
    _set_window_long = user32.SetWindowLongPtrW
else:  # pragma: no cover - 32-bit fallback
    _get_window_long = user32.GetWindowLongW
    _set_window_long = user32.SetWindowLongW
_proto(_get_window_long, [HWND, ctypes.c_int], LONG_PTR)
_proto(_set_window_long, [HWND, ctypes.c_int, LONG_PTR], LONG_PTR)
_proto(user32.EnumWindows, [WNDENUMPROC, LPARAM], wintypes.BOOL)
_proto(user32.GetWindowTextLengthW, [HWND], ctypes.c_int)
_proto(user32.GetWindowTextW, [HWND, wintypes.LPWSTR, ctypes.c_int], ctypes.c_int)
_proto(user32.GetClassNameW, [HWND, wintypes.LPWSTR, ctypes.c_int], ctypes.c_int)
_proto(
    user32.GetWindowThreadProcessId,
    [HWND, ctypes.POINTER(wintypes.DWORD)],
    wintypes.DWORD,
)
_proto(user32.GetWindow, [HWND, wintypes.UINT], HWND)
_proto(user32.GetAncestor, [HWND, wintypes.UINT], HWND)
_proto(user32.WindowFromPoint, [wintypes.POINT], HWND)
_proto(
    user32.SendMessageTimeoutW,
    [HWND, wintypes.UINT, WPARAM, LPARAM, wintypes.UINT, wintypes.UINT, ctypes.POINTER(ULONG_PTR)],
    LRESULT,
)
_proto(user32.AttachThreadInput, [wintypes.DWORD, wintypes.DWORD, wintypes.BOOL], wintypes.BOOL)
_proto(
    user32.SetWindowsHookExW,
    [ctypes.c_int, HOOKPROC, wintypes.HINSTANCE, wintypes.DWORD],
    wintypes.HANDLE,
)
_proto(user32.UnhookWindowsHookEx, [wintypes.HANDLE], wintypes.BOOL)
_proto(user32.CallNextHookEx, [wintypes.HANDLE, ctypes.c_int, WPARAM, LPARAM], LRESULT)
_proto(
    user32.keybd_event,
    [wintypes.BYTE, wintypes.BYTE, wintypes.DWORD, ULONG_PTR],
    None,
)
_proto(
    user32.MessageBoxW,
    [HWND, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.UINT],
    ctypes.c_int,
)
if hasattr(user32, "SetProcessDpiAwarenessContext"):
    _proto(user32.SetProcessDpiAwarenessContext, [ctypes.c_void_p], wintypes.BOOL)
_proto(user32.SetProcessDPIAware, [], wintypes.BOOL)
if hasattr(user32, "GetDpiForSystem"):
    _proto(user32.GetDpiForSystem, [], wintypes.UINT)
_proto(user32.GetDC, [HWND], wintypes.HDC)
_proto(user32.ReleaseDC, [HWND, wintypes.HDC], ctypes.c_int)

_proto(kernel32.GetCurrentThreadId, [], wintypes.DWORD)
_proto(kernel32.GetModuleHandleW, [wintypes.LPCWSTR], wintypes.HMODULE)
_proto(
    kernel32.CreateMutexW,
    [ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR],
    wintypes.HANDLE,
)
_proto(kernel32.GetLastError, [], wintypes.DWORD)
_proto(kernel32.CloseHandle, [wintypes.HANDLE], wintypes.BOOL)
_proto(gdi32.GetDeviceCaps, [wintypes.HDC, ctypes.c_int], ctypes.c_int)

_proto(
    dwmapi.DwmGetWindowAttribute,
    [HWND, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD],
    ctypes.c_long,
)

try:
    _shcore = ctypes.WinDLL("shcore", use_last_error=True)
    _proto(_shcore.SetProcessDpiAwareness, [ctypes.c_int], ctypes.c_long)
except OSError:  # pragma: no cover - very old Windows
    _shcore = None


# -- conversion helpers ---------------------------------------------------

def _handle(value) -> int:
    """Normalize an HWND-like value returned by ctypes into a plain int."""
    if value is None:
        return 0
    if isinstance(value, int):
        return value
    inner = getattr(value, "value", None)
    return int(inner or 0)


# -- process-wide setup ---------------------------------------------------

def enable_dpi_awareness() -> None:
    """Opt into per-monitor DPI awareness so coordinates are physical pixels."""
    if hasattr(user32, "SetProcessDpiAwarenessContext"):
        try:
            if user32.SetProcessDpiAwarenessContext(
                ctypes.c_void_p(DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2)
            ):
                return
        except OSError:
            pass
    if _shcore is not None:
        try:
            if _shcore.SetProcessDpiAwareness(PROCESS_PER_MONITOR_DPI_AWARE) == 0:
                return
        except OSError:
            pass
    try:
        user32.SetProcessDPIAware()
    except OSError:
        pass


def acquire_single_instance(name: str = "Local\\ExtendView.SingleInstance") -> bool:
    """Return False if another ExtendView instance already owns the mutex."""
    global _SINGLE_INSTANCE_MUTEX
    handle = kernel32.CreateMutexW(None, False, name)
    if not handle:
        return True  # Cannot create a mutex: better to run than to refuse.
    if kernel32.GetLastError() == ERROR_ALREADY_EXISTS:
        kernel32.CloseHandle(handle)
        return False
    _SINGLE_INSTANCE_MUTEX = _handle(handle)
    return True


def get_system_dpi() -> int:
    """Return the primary monitor DPI (96 = 100% scaling)."""
    try:
        if hasattr(user32, "GetDpiForSystem"):
            dpi = int(user32.GetDpiForSystem())
            if dpi > 0:
                return dpi
    except OSError:
        pass
    try:
        hdc = user32.GetDC(None)
        if hdc:
            try:
                dpi = int(gdi32.GetDeviceCaps(hdc, 88))  # LOGPIXELSX
            finally:
                user32.ReleaseDC(None, hdc)
            if dpi > 0:
                return dpi
    except OSError:
        pass
    return 96


def message_box(text: str, title: str) -> int:
    return int(user32.MessageBoxW(None, text, title, 0x00000040))


# -- cursor, keyboard, monitor -------------------------------------------

def get_cursor_pos() -> tuple[int, int]:
    point = wintypes.POINT()
    if not user32.GetCursorPos(ctypes.byref(point)):
        return 0, 0
    return int(point.x), int(point.y)


def set_cursor_pos(x: int, y: int) -> bool:
    return bool(user32.SetCursorPos(int(x), int(y)))


def is_key_down(vk: int) -> bool:
    return bool(user32.GetAsyncKeyState(int(vk)) & 0x8000)


def get_primary_monitor_rect() -> Rect:
    monitor = user32.MonitorFromPoint(wintypes.POINT(0, 0), MONITOR_DEFAULTTOPRIMARY)
    info = MONITORINFO()
    info.cbSize = ctypes.sizeof(MONITORINFO)
    if monitor and user32.GetMonitorInfoW(monitor, ctypes.byref(info)):
        rc = info.rcMonitor
        return Rect(int(rc.left), int(rc.top), int(rc.right), int(rc.bottom))
    return Rect(0, 0, int(user32.GetSystemMetrics(0)), int(user32.GetSystemMetrics(1)))


# -- windows ---------------------------------------------------------------

def is_window(hwnd: int) -> bool:
    return bool(hwnd) and bool(user32.IsWindow(hwnd))


def is_window_visible(hwnd: int) -> bool:
    return bool(hwnd) and bool(user32.IsWindowVisible(hwnd))


def is_minimized(hwnd: int) -> bool:
    return bool(hwnd) and bool(user32.IsIconic(hwnd))


def get_window_rect(hwnd: int) -> Rect | None:
    rect = wintypes.RECT()
    if not user32.GetWindowRect(hwnd, ctypes.byref(rect)):
        return None
    return Rect(int(rect.left), int(rect.top), int(rect.right), int(rect.bottom))


def set_window_position(hwnd: int, x: int, y: int) -> bool:
    """Move a window without resizing, restacking or activating it."""
    return bool(
        user32.SetWindowPos(
            hwnd, None, int(x), int(y), 0, 0,
            SWP_NOSIZE | SWP_NOZORDER | SWP_NOACTIVATE,
        )
    )


def bring_window_to_top(hwnd: int) -> bool:
    """Raise a window to the top of the z-order without activating it."""
    return bool(
        user32.SetWindowPos(
            hwnd, HWND_TOP, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE
        )
    )


def show_window(hwnd: int, command: int) -> bool:
    return bool(user32.ShowWindow(hwnd, int(command)))


def show_window_async(hwnd: int, command: int) -> bool:
    """Post a show/hide command without waiting for the owning thread."""
    return bool(user32.ShowWindowAsync(hwnd, int(command)))


def is_hung_window(hwnd: int) -> bool:
    """True if the window's thread is not responding to messages."""
    try:
        return bool(user32.IsHungAppWindow(hwnd))
    except OSError:
        return False


def show_topmost_window(hwnd: int, x: int, y: int, width: int, height: int) -> bool:
    """Position a topmost overlay and show it without activating it."""
    return bool(
        user32.SetWindowPos(
            hwnd, HWND_TOPMOST, int(x), int(y), int(width), int(height),
            SWP_NOACTIVATE | SWP_SHOWWINDOW,
        )
    )


def get_foreground_window() -> int:
    return _handle(user32.GetForegroundWindow())


def set_foreground_window(hwnd: int) -> bool:
    return bool(user32.SetForegroundWindow(hwnd))


def get_window_style(hwnd: int) -> int:
    return int(_get_window_long(hwnd, GWL_STYLE))


def get_window_exstyle(hwnd: int) -> int:
    return int(_get_window_long(hwnd, GWL_EXSTYLE))


def set_window_exstyle(hwnd: int, exstyle: int) -> None:
    _set_window_long(hwnd, GWL_EXSTYLE, int(exstyle))
    user32.SetWindowPos(
        hwnd, None, 0, 0, 0, 0,
        SWP_NOMOVE | SWP_NOSIZE | SWP_NOZORDER | SWP_NOACTIVATE | SWP_FRAMECHANGED,
    )


def get_root_window(hwnd: int) -> int:
    if not hwnd:
        return 0
    root = _handle(user32.GetAncestor(hwnd, GA_ROOT))
    return root or int(hwnd)


def get_owner_window(hwnd: int) -> int:
    return _handle(user32.GetWindow(hwnd, GW_OWNER))


def window_from_point(x: int, y: int) -> int:
    return _handle(user32.WindowFromPoint(wintypes.POINT(int(x), int(y))))


def enum_top_level_windows() -> list[int]:
    """Return all top-level windows in z-order (topmost first)."""
    handles: list[int] = []

    def _callback(hwnd, _lparam):
        value = _handle(hwnd)
        if value:
            handles.append(value)
        return True

    callback = WNDENUMPROC(_callback)
    user32.EnumWindows(callback, 0)
    return handles


def get_window_title_length(hwnd: int) -> int:
    return int(user32.GetWindowTextLengthW(hwnd))


def get_window_title(hwnd: int, limit: int = 512) -> str:
    buffer = ctypes.create_unicode_buffer(limit)
    length = user32.GetWindowTextW(hwnd, buffer, limit)
    return buffer.value[:length]


def get_class_name(hwnd: int) -> str:
    buffer = ctypes.create_unicode_buffer(256)
    length = user32.GetClassNameW(hwnd, buffer, 256)
    return buffer.value[:length]


def get_window_pid(hwnd: int) -> int:
    pid = wintypes.DWORD(0)
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    return int(pid.value)


def get_window_thread_id(hwnd: int) -> int:
    if not hwnd:
        return 0
    return int(user32.GetWindowThreadProcessId(hwnd, None))


def get_current_thread_id() -> int:
    return int(kernel32.GetCurrentThreadId())


def send_nc_hittest(hwnd: int, x: int, y: int, timeout_ms: int = 60) -> int | None:
    """Ask a window what part of it lies at the given screen point.

    Returns ``None`` when the window did not answer in time. Uses
    ``SendMessageTimeoutW`` so a hung target application cannot freeze
    ExtendView's mouse polling.
    """
    lparam = ((int(y) & 0xFFFF) << 16) | (int(x) & 0xFFFF)
    result = ULONG_PTR(0)
    ok = user32.SendMessageTimeoutW(
        hwnd, WM_NCHITTEST, 0, lparam,
        SMTO_BLOCK | SMTO_ABORTIFHUNG, int(timeout_ms), ctypes.byref(result),
    )
    if not ok and not result.value:
        return None
    return int(result.value)


def attach_thread_input(attach_to: int, attach_from: int, attach: bool) -> bool:
    return bool(user32.AttachThreadInput(int(attach_to), int(attach_from), bool(attach)))


def keybd_event(vk: int, key_up: bool = False) -> None:
    flags = VK_KEYUP_FLAG if key_up else 0
    user32.keybd_event(int(vk), 0, flags, 0)


# -- low-level mouse hook ----------------------------------------------------

def set_mouse_ll_hook(proc) -> int:
    """Install a low-level mouse hook on the calling thread (needs a message loop)."""
    hook = user32.SetWindowsHookExW(WH_MOUSE_LL, proc, kernel32.GetModuleHandleW(None), 0)
    return _handle(hook)


def unhook_windows_hook(hook: int) -> bool:
    if not hook:
        return False
    return bool(user32.UnhookWindowsHookEx(hook))


def call_next_hook(hook: int, n_code: int, wparam: int, lparam: int) -> int:
    return int(user32.CallNextHookEx(hook or None, int(n_code), int(wparam), int(lparam)))


# -- DWM cloaking ----------------------------------------------------------

def is_window_cloaked(hwnd: int) -> bool:
    """Return True if DWM cloaks the window (suspended UWP, other virtual desktops).

    Note: writing DWMWA_CLOAK is only allowed for windows owned by the calling
    process (cross-process calls fail with E_ACCESSDENIED on Windows 11), so
    ExtendView only reads this state and hides foreign windows with
    ``ShowWindow(SW_HIDE)`` instead.
    """
    value = ctypes.c_int(0)
    hr = dwmapi.DwmGetWindowAttribute(
        hwnd, DWMWA_CLOAKED, ctypes.byref(value), ctypes.sizeof(value)
    )
    return hr == 0 and value.value != 0
