"""A tiny, non-activating on-screen indicator ("toast") for screen switches.

This is a raw Win32 layered popup rather than a Tk window on purpose: Tk
activates a newly created Toplevel even when it is withdrawn, which would steal
focus from the application the user is working in. A ``WS_EX_NOACTIVATE``
window that is only ever shown with ``SW_SHOWNOACTIVATE`` never takes focus.
"""

from __future__ import annotations

import ctypes
import logging
from ctypes import wintypes
from typing import Callable

from . import winapi
from .geometry import Rect
from .theme import TOAST_PALETTES

log = logging.getLogger(__name__)

user32 = ctypes.WinDLL("user32", use_last_error=True)
gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

LRESULT = ctypes.c_ssize_t
WNDPROC = ctypes.WINFUNCTYPE(
    LRESULT, wintypes.HWND, wintypes.UINT, ctypes.c_size_t, ctypes.c_ssize_t
)

WS_POPUP = 0x80000000
WS_EX_TOPMOST = 0x00000008
WS_EX_TRANSPARENT = 0x00000020
WS_EX_TOOLWINDOW = 0x00000080
WS_EX_LAYERED = 0x00080000
WS_EX_NOACTIVATE = 0x08000000

LWA_ALPHA = 0x00000002

WM_DESTROY = 0x0002
WM_PAINT = 0x000F
WM_ERASEBKGND = 0x0014
WM_MOUSEACTIVATE = 0x0021
WM_NCHITTEST = 0x0084
MA_NOACTIVATE = 3
HTTRANSPARENT = -1

DT_LEFT = 0x00000000
DT_SINGLELINE = 0x00000020
DT_NOPREFIX = 0x00008000

TRANSPARENT = 1
FW_NORMAL = 400
FW_SEMIBOLD = 600
DEFAULT_CHARSET = 1
CLEARTYPE_QUALITY = 5


def _rgb(hex_color: str) -> int:
    """Convert ``#rrggbb`` to a Win32 COLORREF (0x00BBGGRR)."""
    value = hex_color.lstrip("#")
    r, g, b = int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16)
    return r | (g << 8) | (b << 16)


CLASS_NAME = "ExtendViewToastWindow"


class PAINTSTRUCT(ctypes.Structure):
    _fields_ = [
        ("hdc", wintypes.HDC),
        ("fErase", wintypes.BOOL),
        ("rcPaint", wintypes.RECT),
        ("fRestore", wintypes.BOOL),
        ("fIncUpdate", wintypes.BOOL),
        ("rgbReserved", ctypes.c_byte * 32),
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


_proto(
    gdi32.CreateFontW,
    [
        ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
        ctypes.c_int, wintypes.DWORD, wintypes.DWORD, wintypes.DWORD,
        wintypes.DWORD, wintypes.DWORD, wintypes.DWORD, wintypes.DWORD,
        wintypes.DWORD, wintypes.LPCWSTR,
    ],
    wintypes.HFONT,
)
_proto(gdi32.SelectObject, [wintypes.HDC, wintypes.HGDIOBJ], wintypes.HGDIOBJ)
_proto(gdi32.DeleteObject, [wintypes.HGDIOBJ], wintypes.BOOL)
_proto(gdi32.CreateSolidBrush, [wintypes.DWORD], wintypes.HBRUSH)
_proto(gdi32.SetBkMode, [wintypes.HDC, ctypes.c_int], ctypes.c_int)
_proto(gdi32.SetTextColor, [wintypes.HDC, wintypes.DWORD], wintypes.DWORD)
_proto(
    gdi32.GetTextExtentPoint32W,
    [wintypes.HDC, wintypes.LPCWSTR, ctypes.c_int, ctypes.POINTER(wintypes.SIZE)],
    wintypes.BOOL,
)
_proto(
    user32.DrawTextW,
    [wintypes.HDC, wintypes.LPCWSTR, ctypes.c_int, ctypes.POINTER(wintypes.RECT), wintypes.UINT],
    ctypes.c_int,
)
_proto(
    gdi32.CreateRoundRectRgn,
    [ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int],
    wintypes.HRGN,
)
_proto(user32.FillRect, [wintypes.HDC, ctypes.POINTER(wintypes.RECT), wintypes.HBRUSH], ctypes.c_int)
_proto(user32.BeginPaint, [wintypes.HWND, ctypes.POINTER(PAINTSTRUCT)], wintypes.HDC)
_proto(user32.EndPaint, [wintypes.HWND, ctypes.POINTER(PAINTSTRUCT)], wintypes.BOOL)
_proto(user32.GetClientRect, [wintypes.HWND, ctypes.POINTER(wintypes.RECT)], wintypes.BOOL)
_proto(user32.InvalidateRect, [wintypes.HWND, ctypes.c_void_p, wintypes.BOOL], wintypes.BOOL)
_proto(user32.UpdateWindow, [wintypes.HWND], wintypes.BOOL)
_proto(user32.DestroyWindow, [wintypes.HWND], wintypes.BOOL)
_proto(
    user32.SetLayeredWindowAttributes,
    [wintypes.HWND, wintypes.DWORD, wintypes.BYTE, wintypes.DWORD],
    wintypes.BOOL,
)
_proto(user32.SetWindowRgn, [wintypes.HWND, wintypes.HRGN, wintypes.BOOL], ctypes.c_int)
_proto(
    user32.CreateWindowExW,
    [
        wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD,
        ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
        wintypes.HWND, wintypes.HMENU, wintypes.HINSTANCE, ctypes.c_void_p,
    ],
    wintypes.HWND,
)
_proto(user32.DefWindowProcW, [wintypes.HWND, wintypes.UINT, ctypes.c_size_t, ctypes.c_ssize_t], LRESULT)
_proto(user32.RegisterClassExW, [ctypes.POINTER(WNDCLASSEXW)], wintypes.ATOM)
_proto(user32.UnregisterClassW, [wintypes.LPCWSTR, wintypes.HINSTANCE], wintypes.BOOL)
_proto(user32.LoadCursorW, [wintypes.HINSTANCE, ctypes.c_void_p], wintypes.HANDLE)
_proto(user32.GetDC, [wintypes.HWND], wintypes.HDC)
_proto(user32.ReleaseDC, [wintypes.HWND, wintypes.HDC], ctypes.c_int)
_proto(kernel32.GetModuleHandleW, [wintypes.LPCWSTR], wintypes.HMODULE)

_instances: dict[int, "ToastOverlay"] = {}
_class_atom = 0
_wnd_proc_ref = None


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
    wc.hCursor = user32.LoadCursorW(None, ctypes.c_void_p(32512))  # IDC_ARROW
    wc.lpszClassName = CLASS_NAME
    atom = user32.RegisterClassExW(ctypes.byref(wc))
    if not atom:
        raise ctypes.WinError(ctypes.get_last_error())
    _class_atom = atom


def _font_family(language: str) -> str:
    """Segoe UI for English; Microsoft YaHei UI renders Chinese cleanly in GDI."""
    return "Microsoft YaHei UI" if language == "zh-CN" else "Segoe UI"


class ToastOverlay:
    """Dark corner-style pill that briefly shows the active virtual screen."""

    def __init__(
        self, monitor_getter: Callable[[], Rect], language: str = "en", dark: bool = True
    ) -> None:
        self._monitor_getter = monitor_getter
        self._font_family = _font_family(language)
        self._theme = "dark" if dark else "light"
        self._colors: dict[str, int] = {}
        self._apply_palette()
        self._hwnd = 0
        self._title_text = ""
        self._detail_text = ""
        self._title_h = 0
        self._detail_h = 0
        self._title_font = 0
        self._detail_font = 0
        self._bg_brush = 0
        self._accent_brush = 0
        self._visible = False
        self._scale = max(1.0, winapi.get_system_dpi() / 96.0)
        self._border_px = max(1, int(round(self._scale)))
        self._accent_w = max(3, int(round(4 * self._scale)))
        self._pad_left = max(10, int(round(14 * self._scale)))
        self._pad_right = max(14, int(round(24 * self._scale)))
        self._pad_top = max(8, int(round(11 * self._scale)))
        self._pad_bottom = max(8, int(round(12 * self._scale)))
        self._gap = max(1, int(round(3 * self._scale)))
        self._bottom_offset = int(round(76 * self._scale))
        self._radius = int(round(12 * self._scale))
        self._build()

    # -- construction -----------------------------------------------------

    def _create_font(self, points: int, weight: int) -> int:
        dpi = int(round(96 * self._scale))
        height = -int(round(points * dpi / 72.0))
        font = gdi32.CreateFontW(
            height, 0, 0, 0, weight, 0, 0, 0,
            DEFAULT_CHARSET, 0, 0, CLEARTYPE_QUALITY, 0, self._font_family,
        )
        return int(font or 0)

    # -- theming -------------------------------------------------------------

    def _apply_palette(self) -> None:
        palette = TOAST_PALETTES[self._theme]
        self._colors = {name: _rgb(value) for name, value in palette.items()}

    def _create_brushes(self) -> None:
        self._bg_brush = int(gdi32.CreateSolidBrush(self._colors["panel"]) or 0)
        self._accent_brush = int(gdi32.CreateSolidBrush(self._colors["accent"]) or 0)

    def _delete_brushes(self) -> None:
        for handle in (self._bg_brush, self._accent_brush):
            if handle:
                gdi32.DeleteObject(handle)
        self._bg_brush = 0
        self._accent_brush = 0

    def set_theme(self, dark: bool) -> None:
        """Switch between the light and dark indicator palette."""
        theme = "dark" if dark else "light"
        if theme == self._theme:
            return
        self._theme = theme
        self._apply_palette()
        self._delete_brushes()
        if self._hwnd:
            self._create_brushes()
            user32.InvalidateRect(self._hwnd, None, False)
            if self._visible:
                user32.UpdateWindow(self._hwnd)

    def set_language(self, language: str) -> None:
        """Switch the toast font family (e.g. when the UI language changes)."""
        family = _font_family(language)
        if family == self._font_family:
            return
        self._font_family = family
        for handle in (self._title_font, self._detail_font):
            if handle:
                gdi32.DeleteObject(handle)
        self._title_font = self._create_font(15, FW_SEMIBOLD)
        self._detail_font = self._create_font(10, FW_NORMAL)

    def _build(self) -> None:
        _ensure_class_registered()
        self._title_font = self._create_font(15, FW_SEMIBOLD)
        self._detail_font = self._create_font(10, FW_NORMAL)
        self._create_brushes()

        ex_style = (
            WS_EX_TOPMOST | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE
            | WS_EX_LAYERED | WS_EX_TRANSPARENT
        )
        instance = kernel32.GetModuleHandleW(None)
        hwnd = user32.CreateWindowExW(
            ex_style, CLASS_NAME, "ExtendView", WS_POPUP,
            0, 0, 10, 10, None, None, instance, None,
        )
        hwnd_int = _as_int(hwnd)
        if not hwnd_int:
            raise ctypes.WinError(ctypes.get_last_error())
        self._hwnd = hwnd_int
        _instances[hwnd_int] = self
        user32.SetLayeredWindowAttributes(hwnd_int, 0, 238, LWA_ALPHA)

    # -- measuring ----------------------------------------------------------

    def _measure(self, text: str, font: int) -> tuple[int, int]:
        """Return the pixel size of ``text`` in ``font``.

        GetTextExtentPoint32W is used instead of DrawTextW(DT_CALCRECT):
        combining DT_CALCRECT with DT_NOPREFIX makes DrawTextW return a wrong
        width on current Windows 11 builds.
        """
        hdc = user32.GetDC(None)
        if not hdc:
            return 0, 0
        try:
            old = gdi32.SelectObject(hdc, font)
            size = wintypes.SIZE(0, 0)
            ok = gdi32.GetTextExtentPoint32W(hdc, text, len(text), ctypes.byref(size))
            gdi32.SelectObject(hdc, old)
            if not ok:
                return 0, 0
            return int(size.cx), int(size.cy)
        finally:
            user32.ReleaseDC(None, hdc)

    # -- public API -----------------------------------------------------------

    def show(self, title: str, detail: str) -> None:
        """Show (or update) the pill. Caller schedules :meth:`hide`."""
        if not self._hwnd:
            return
        self._title_text = title
        self._detail_text = detail
        title_w, title_h = self._measure(title, self._title_font)
        detail_w, detail_h = self._measure(detail, self._detail_font)
        self._title_h = title_h
        self._detail_h = detail_h
        content_w = max(title_w, detail_w)
        width = self._accent_w + self._pad_left + content_w + self._pad_right
        height = self._pad_top + title_h + self._gap + detail_h + self._pad_bottom
        width = max(width, int(round(160 * self._scale)))

        monitor = self._monitor_getter()
        x = monitor.left + (monitor.width - width) // 2
        y = monitor.bottom - height - self._bottom_offset
        x = max(monitor.left, min(x, monitor.right - width))
        y = max(monitor.top, min(y, monitor.bottom - height))

        # Rounded corners via a window region (the system owns the region).
        region = gdi32.CreateRoundRectRgn(0, 0, width + 1, height + 1, self._radius, self._radius)
        if region:
            user32.SetWindowRgn(self._hwnd, region, True)

        winapi.show_topmost_window(self._hwnd, x, y, width, height)
        self._visible = True
        user32.InvalidateRect(self._hwnd, None, False)
        user32.UpdateWindow(self._hwnd)

    def hide(self) -> None:
        if self._hwnd and self._visible:
            winapi.show_window(self._hwnd, winapi.SW_HIDE)
            self._visible = False

    def destroy(self) -> None:
        if self._hwnd:
            _instances.pop(self._hwnd, None)
            user32.DestroyWindow(self._hwnd)
            self._hwnd = 0
        for handle in (self._title_font, self._detail_font):
            if handle:
                gdi32.DeleteObject(handle)
        self._delete_brushes()
        self._title_font = self._detail_font = 0

    # -- painting -------------------------------------------------------------

    def _wnd_proc(self, hwnd, msg, wparam, lparam):
        if msg == WM_PAINT:
            self._paint(hwnd)
            return 0
        if msg == WM_ERASEBKGND:
            return 1
        if msg == WM_NCHITTEST:
            return HTTRANSPARENT
        if msg == WM_MOUSEACTIVATE:
            return MA_NOACTIVATE
        if msg == WM_DESTROY:
            return 0
        return user32.DefWindowProcW(hwnd, msg, wparam, lparam)

    def _paint(self, hwnd) -> None:
        ps = PAINTSTRUCT()
        hdc = user32.BeginPaint(hwnd, ctypes.byref(ps))
        if not hdc:
            return
        try:
            rect = wintypes.RECT()
            user32.GetClientRect(hwnd, ctypes.byref(rect))
            width = rect.right - rect.left
            height = rect.bottom - rect.top
            b = self._border_px

            border_rect = wintypes.RECT(0, 0, width, height)
            user32.FillRect(hdc, ctypes.byref(border_rect), wintypes.HBRUSH(self._colors["border"]))
            if self._bg_brush:
                inner = wintypes.RECT(b, b, width - b, height - b)
                user32.FillRect(hdc, ctypes.byref(inner), wintypes.HBRUSH(self._bg_brush))
            if self._accent_brush:
                accent = wintypes.RECT(b, b, self._accent_w, height - b)
                user32.FillRect(hdc, ctypes.byref(accent), wintypes.HBRUSH(self._accent_brush))

            gdi32.SetBkMode(hdc, TRANSPARENT)
            left = self._accent_w + self._pad_left
            right = max(left + 1, width - self._pad_right)

            title_h = self._title_h
            if self._title_font:
                title_h = max(1, title_h)
                old = gdi32.SelectObject(hdc, self._title_font)
                gdi32.SetTextColor(hdc, self._colors["text"])
                title_rect = wintypes.RECT(left, self._pad_top + b, right, self._pad_top + b + title_h + 2)
                user32.DrawTextW(
                    hdc, self._title_text, len(self._title_text),
                    ctypes.byref(title_rect), DT_LEFT | DT_SINGLELINE | DT_NOPREFIX,
                )
                gdi32.SelectObject(hdc, old)

            if self._detail_font:
                detail_top = self._pad_top + b + max(1, title_h) + self._gap
                old = gdi32.SelectObject(hdc, self._detail_font)
                gdi32.SetTextColor(hdc, self._colors["muted"])
                detail_rect = wintypes.RECT(left, detail_top, right, height - b)
                user32.DrawTextW(
                    hdc, self._detail_text, len(self._detail_text),
                    ctypes.byref(detail_rect), DT_LEFT | DT_SINGLELINE | DT_NOPREFIX,
                )
                gdi32.SelectObject(hdc, old)
        finally:
            user32.EndPaint(hwnd, ctypes.byref(ps))
