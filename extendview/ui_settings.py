"""Tkinter settings window for ExtendView."""

from __future__ import annotations

import ctypes
import logging
import tkinter as tk
import tkinter.font as tkfont
from tkinter import ttk
from typing import TYPE_CHECKING

from . import winapi
from .config import (
    Config,
    MAX_EDGE_ZONE_PX,
    MAX_LANDING_MARGIN_PX,
    MAX_SCREEN_COUNT,
    MAX_SETTLE_MS,
    MIN_EDGE_ZONE_PX,
    MIN_LANDING_MARGIN_PX,
    MIN_SCREEN_COUNT,
    MIN_SETTLE_MS,
)
from .i18n import DEFAULT_LANGUAGE, LANGUAGES, translate
from .theme import SETTINGS_PALETTES, TOOLTIP_PALETTES, effective_theme

if TYPE_CHECKING:  # pragma: no cover
    from .app import Application

log = logging.getLogger(__name__)

_LANGUAGE_BY_LABEL = {label: code for code, label in LANGUAGES.items()}
_THEME_ORDER = ("system", "light", "dark")


def _set_title_bar_dark(win: tk.Toplevel, dark: bool) -> None:
    """Ask DWM to paint the window title bar dark (or light) to match the theme."""
    try:
        hwnd = winapi.get_root_window(win.winfo_id())
        if not hwnd:
            return
        dwmapi = ctypes.WinDLL("dwmapi")
        value = ctypes.c_int(1 if dark else 0)
        # 20 = DWMWA_USE_IMMERSIVE_DARK_MODE (Windows 10 2004+); 19 = earlier builds.
        for attribute in (20, 19):
            try:
                result = dwmapi.DwmSetWindowAttribute(
                    ctypes.c_void_p(hwnd),
                    ctypes.c_uint(attribute),
                    ctypes.byref(value),
                    ctypes.sizeof(value),
                )
                if result == 0:
                    break
            except OSError:
                continue
    except Exception:
        pass


class _Tooltip:
    """Small hover bubble showing help text for a widget."""

    def __init__(
        self,
        widget: tk.Widget,
        text: str,
        palette: dict[str, str],
        family: str,
        scale: float,
        max_width: int = 320,
        delay_ms: int = 150,
    ) -> None:
        self.widget = widget
        self.text = text
        self.palette = palette
        self.family = family
        self.scale = scale
        self.max_width = max_width
        self.delay_ms = delay_ms
        self._tip: tk.Toplevel | None = None
        self._job: str | None = None
        widget.bind("<Enter>", self._on_enter, add="+")
        widget.bind("<Leave>", self._on_leave, add="+")
        widget.bind("<ButtonPress>", self._on_leave, add="+")
        widget.bind("<Destroy>", self._on_destroy, add="+")

    def _px(self, value: float) -> int:
        return max(1, int(round(value * self.scale)))

    def _on_enter(self, _event=None) -> None:
        if self._tip is None and self._job is None:
            try:
                self._job = self.widget.after(self.delay_ms, self._show)
            except tk.TclError:
                self._job = None

    def _on_leave(self, _event=None) -> None:
        self._cancel()
        self._destroy_tip()

    def _on_destroy(self, _event=None) -> None:
        self._cancel()
        self._destroy_tip()

    def _cancel(self) -> None:
        if self._job is not None:
            try:
                self.widget.after_cancel(self._job)
            except (tk.TclError, ValueError):
                pass
            self._job = None

    def _show(self) -> None:
        self._job = None
        if self._tip is not None:
            return
        try:
            if not self.widget.winfo_exists():
                return
        except tk.TclError:
            return
        tip = tk.Toplevel(self.widget)
        tip.wm_overrideredirect(True)
        try:
            tip.wm_attributes("-topmost", True)
        except tk.TclError:
            pass
        border = tk.Frame(tip, bg=self.palette["border"], padx=1, pady=1)
        border.pack()
        tk.Label(
            border,
            text=self.text,
            justify="left",
            bg=self.palette["bg"],
            fg=self.palette["fg"],
            font=(self.family, 9),
            padx=self._px(10),
            pady=self._px(7),
            wraplength=self._px(self.max_width),
        ).pack()
        tip.update_idletasks()
        width, height = tip.winfo_reqwidth(), tip.winfo_reqheight()
        wx = self.widget.winfo_rootx()
        wy = self.widget.winfo_rooty()
        ww = self.widget.winfo_width()
        wh = self.widget.winfo_height()
        screen_w, screen_h = tip.winfo_screenwidth(), tip.winfo_screenheight()
        x = wx + ww // 2 - width // 2
        y = wy + wh + self._px(8)
        if y + height > screen_h - self._px(8):
            y = wy - height - self._px(8)
        x = max(self._px(8), min(x, screen_w - width - self._px(8)))
        y = max(self._px(8), y)
        tip.geometry(f"+{x}+{y}")
        self._tip = tip
        # Creating a Tk toplevel can activate it; keep the settings window active
        # so the dialog's title bar and keyboard focus do not flicker.
        try:
            owner = self.widget.winfo_toplevel()
            if owner.winfo_exists():
                owner.focus_force()
        except tk.TclError:
            pass

    def _destroy_tip(self) -> None:
        if self._tip is not None:
            try:
                self._tip.destroy()
            except tk.TclError:
                pass
            self._tip = None


def _configure_styles(
    win: tk.Toplevel,
    style: ttk.Style,
    dark: bool,
    palette: dict[str, str],
    family: str,
) -> None:
    """Configure every ttk style used by the settings dialog for light or dark."""
    if not dark:
        if "vista" in style.theme_names():
            style.theme_use("vista")
        style.configure("Title.TLabel", font=(family, 17, "bold"), foreground=palette["title"])
        style.configure("Subtitle.TLabel", font=(family, 10), foreground=palette["subtitle"])
        style.configure("TLabelframe.Label", font=(family, 10, "bold"), foreground=palette["fg"])
        style.configure("Hint.TLabel", font=(family, 9), foreground=palette["muted"])
        style.configure("Status.TLabel", font=(family, 10), foreground=palette["accent"])
        style.configure("Message.TLabel", font=(family, 9), foreground=palette["good"])
        style.configure("Error.TLabel", font=(family, 9), foreground=palette["bad"])
        style.configure("Info.TLabel", font=(family, 12), foreground=palette["info"])
        return

    try:
        style.theme_use("clam")
    except tk.TclError:
        pass
    bg = palette["bg"]
    fg = palette["fg"]
    field_bg = palette["field_bg"]
    field_fg = palette["field_fg"]
    border = palette["border"]
    button_bg = palette["button_bg"]
    button_hover = palette["button_hover"]
    button_pressed = palette["button_pressed"]
    arrow = palette["arrow"]
    disabled = palette["disabled"]
    select_bg = palette["select_bg"]
    select_fg = palette["select_fg"]

    style.configure(
        ".",
        background=bg,
        foreground=fg,
        fieldbackground=field_bg,
        bordercolor=border,
        darkcolor=bg,
        lightcolor=bg,
        troughcolor=field_bg,
        focuscolor=palette["accent"],
        selectbackground=select_bg,
        selectforeground=select_fg,
    )
    style.configure("TFrame", background=bg)
    style.configure("TLabel", background=bg, foreground=fg)
    style.configure(
        "TLabelframe", background=bg, bordercolor=border, lightcolor=bg, darkcolor=bg
    )
    style.configure("TLabelframe.Label", background=bg, foreground=fg, font=(family, 10, "bold"))

    style.configure("Title.TLabel", font=(family, 17, "bold"), background=bg, foreground=palette["title"])
    style.configure("Subtitle.TLabel", font=(family, 10), background=bg, foreground=palette["subtitle"])
    style.configure("Hint.TLabel", font=(family, 9), background=bg, foreground=palette["muted"])
    style.configure("Status.TLabel", font=(family, 10), background=bg, foreground=palette["accent"])
    style.configure("Message.TLabel", font=(family, 9), background=bg, foreground=palette["good"])
    style.configure("Error.TLabel", font=(family, 9), background=bg, foreground=palette["bad"])
    style.configure("Info.TLabel", font=(family, 12), background=bg, foreground=palette["info"])

    style.configure(
        "TCheckbutton",
        background=bg,
        foreground=fg,
        focuscolor=bg,
        indicatorbackground=field_bg,
        indicatorforeground=select_fg,
        indicatorcolor=field_bg,
        bordercolor=border,
        lightcolor=field_bg,
        darkcolor=field_bg,
    )
    style.map(
        "TCheckbutton",
        background=[("active", bg)],
        foreground=[("disabled", disabled)],
        indicatorcolor=[("selected", select_bg), ("!selected", field_bg)],
        indicatorbackground=[("selected", select_bg), ("!selected", field_bg)],
    )

    style.configure(
        "TSpinbox",
        fieldbackground=field_bg,
        background=button_bg,
        foreground=field_fg,
        arrowcolor=arrow,
        bordercolor=border,
        lightcolor=field_bg,
        darkcolor=field_bg,
        insertcolor=field_fg,
        selectbackground=select_bg,
        selectforeground=select_fg,
    )
    style.map(
        "TSpinbox",
        fieldbackground=[("readonly", field_bg), ("disabled", bg)],
        foreground=[("readonly", field_fg), ("disabled", disabled)],
        background=[("active", button_hover), ("pressed", button_pressed), ("disabled", bg)],
        arrowcolor=[("disabled", disabled)],
        lightcolor=[("active", button_hover)],
        darkcolor=[("active", button_hover)],
    )

    style.configure(
        "TCombobox",
        fieldbackground=field_bg,
        background=button_bg,
        foreground=field_fg,
        arrowcolor=arrow,
        bordercolor=border,
        lightcolor=field_bg,
        darkcolor=field_bg,
        insertcolor=field_fg,
        selectbackground=select_bg,
        selectforeground=select_fg,
        padding=(6, 3),
    )
    style.map(
        "TCombobox",
        fieldbackground=[("readonly", field_bg), ("disabled", bg)],
        foreground=[("readonly", field_fg), ("disabled", disabled)],
        background=[("active", button_hover), ("pressed", button_pressed)],
        arrowcolor=[("disabled", disabled)],
        selectbackground=[("readonly", field_bg)],
        selectforeground=[("readonly", field_fg)],
        lightcolor=[("active", button_hover)],
        darkcolor=[("active", button_hover)],
    )
    # The dropdown list of a ttk.Combobox is a classic Tk listbox; theme it via
    # the option database.
    win.option_add("*TCombobox*Listbox.background", field_bg)
    win.option_add("*TCombobox*Listbox.foreground", field_fg)
    win.option_add("*TCombobox*Listbox.selectBackground", select_bg)
    win.option_add("*TCombobox*Listbox.selectForeground", select_fg)
    win.option_add("*TCombobox*Listbox.borderWidth", 0)

    style.configure(
        "TButton",
        background=button_bg,
        foreground=fg,
        bordercolor=border,
        lightcolor=button_bg,
        darkcolor=button_bg,
        focuscolor=bg,
        padding=(10, 5),
    )
    style.map(
        "TButton",
        background=[("active", button_hover), ("pressed", button_pressed), ("disabled", bg)],
        foreground=[("disabled", disabled)],
        lightcolor=[("pressed", button_pressed), ("active", button_hover)],
        darkcolor=[("pressed", button_pressed), ("active", button_hover)],
    )


class SettingsWindow:
    """Single reusable settings window; closing it keeps ExtendView running."""

    def __init__(self, app: "Application") -> None:
        self.app = app
        self.win: tk.Toplevel | None = None
        self._scale = app.ui_scale
        self._built_dark = False
        self._theme_labels: dict[str, str] = {}
        self._theme_by_label: dict[str, str] = {}
        self.var_count: tk.StringVar | None = None
        self.var_zone: tk.StringVar | None = None
        self.var_margin: tk.StringVar | None = None
        self.var_settle: tk.StringVar | None = None
        self.var_toast: tk.BooleanVar | None = None
        self.var_hotkeys: tk.BooleanVar | None = None
        self.var_language: tk.StringVar | None = None
        self.var_theme: tk.StringVar | None = None
        self.status_var: tk.StringVar | None = None
        self.message_var: tk.StringVar | None = None
        self.message_label: ttk.Label | None = None

    # -- helpers -----------------------------------------------------------

    def _px(self, value: float) -> int:
        return max(1, int(round(value * self._scale)))

    def is_open(self) -> bool:
        return self.win is not None and bool(self.win.winfo_exists())

    # -- public API --------------------------------------------------------

    def open(self) -> None:
        if self.is_open():
            # "Follow system": rebuild if Windows switched light/dark meanwhile.
            if self._built_dark != (effective_theme(self.app.config.theme) == "dark"):
                self.close()
                self._build()
                return
            assert self.win is not None
            self.win.deiconify()
            self.win.lift()
            self.win.focus_force()
            self.refresh_status()
            return
        self._build()

    def close(self) -> None:
        if self.win is not None:
            try:
                self.win.destroy()
            except tk.TclError:
                pass
        self.win = None

    destroy = close

    def refresh_status(self) -> None:
        if self.is_open() and self.status_var is not None:
            self.status_var.set(self.app.ui_status)

    # -- construction --------------------------------------------------------

    def _build(self) -> None:
        app = self.app
        cfg = app.config
        lang = cfg.language
        dark = effective_theme(cfg.theme) == "dark"
        mode = "dark" if dark else "light"
        palette = SETTINGS_PALETTES[mode]
        tooltip_palette = TOOLTIP_PALETTES[mode]
        self._built_dark = dark

        def tr(key: str, **params: object) -> str:
            return translate(key, lang, **params)

        win = tk.Toplevel(app.root)
        self.win = win
        win.title(tr("settings.title"))
        win.resizable(False, False)
        win.protocol("WM_DELETE_WINDOW", self.close)
        win.configure(bg=palette["bg"])
        try:
            from .ui_tray import ICON_PATH

            if ICON_PATH.exists():
                win.iconbitmap(str(ICON_PATH))
        except Exception:
            pass
        px = self._px

        family = "Microsoft YaHei UI" if lang == "zh-CN" else "Segoe UI"
        for font_name in ("TkDefaultFont", "TkTextFont", "TkMenuFont"):
            try:
                tkfont.nametofont(font_name).configure(family=family)
            except tk.TclError:
                pass

        style = ttk.Style(win)
        _configure_styles(win, style, dark, palette, family)

        self._theme_labels = {code: tr(f"theme.{code}") for code in _THEME_ORDER}
        self._theme_by_label = {label: code for code, label in self._theme_labels.items()}
        theme_code = cfg.theme if cfg.theme in self._theme_labels else "system"

        self.var_count = tk.StringVar(master=win, value=str(cfg.screen_count))
        self.var_zone = tk.StringVar(master=win, value=str(cfg.edge_zone_px))
        self.var_margin = tk.StringVar(master=win, value=str(cfg.cursor_landing_margin_px))
        self.var_settle = tk.StringVar(master=win, value=str(cfg.settle_time_ms))
        self.var_toast = tk.BooleanVar(master=win, value=cfg.show_toast)
        self.var_hotkeys = tk.BooleanVar(master=win, value=cfg.hotkeys_enabled)
        self.var_language = tk.StringVar(
            master=win, value=LANGUAGES.get(cfg.language, LANGUAGES[DEFAULT_LANGUAGE])
        )
        self.var_theme = tk.StringVar(master=win, value=self._theme_labels[theme_code])
        self.status_var = tk.StringVar(master=win, value=app.ui_status)
        self.message_var = tk.StringVar(master=win, value="")

        outer = ttk.Frame(win, padding=(px(20), px(16), px(20), px(14)))
        outer.pack(fill="both", expand=True)

        ttk.Label(outer, text="ExtendView", style="Title.TLabel").pack(anchor="w")
        ttk.Label(
            outer,
            text=tr("settings.subtitle"),
            style="Subtitle.TLabel",
        ).pack(anchor="w", pady=(px(1), px(12)))

        # -- general (language & theme) ----------------------------------------
        general = ttk.LabelFrame(outer, text=tr("settings.section.general"), padding=(px(14), px(10)))
        general.pack(fill="x")

        grid = ttk.Frame(general)
        grid.pack(fill="x")
        ttk.Label(grid, text=tr("settings.language")).grid(row=0, column=0, sticky="w", pady=px(3))
        ttk.Combobox(
            grid,
            textvariable=self.var_language,
            values=list(LANGUAGES.values()),
            state="readonly",
            width=14,
        ).grid(row=0, column=1, sticky="w", padx=(px(8), px(8)))
        ttk.Label(grid, text=tr("settings.theme")).grid(row=1, column=0, sticky="w", pady=px(3))
        ttk.Combobox(
            grid,
            textvariable=self.var_theme,
            values=[self._theme_labels[code] for code in _THEME_ORDER],
            state="readonly",
            width=14,
        ).grid(row=1, column=1, sticky="w", padx=(px(8), px(8)))
        ttk.Label(
            grid, text=tr("settings.appearance_hint"), style="Hint.TLabel"
        ).grid(row=1, column=2, sticky="w")

        # -- virtual screens -------------------------------------------------
        screens = ttk.LabelFrame(
            outer, text=tr("settings.section.screens"), padding=(px(14), px(10))
        )
        screens.pack(fill="x", pady=(px(12), 0))

        row = ttk.Frame(screens)
        row.pack(fill="x")
        ttk.Label(row, text=tr("settings.screen_count")).pack(side="left")
        ttk.Spinbox(
            row,
            from_=MIN_SCREEN_COUNT,
            to=MAX_SCREEN_COUNT,
            textvariable=self.var_count,
            width=4,
            state="readonly",
        ).pack(side="left", padx=(px(8), px(8)))
        ttk.Label(
            row,
            text=f"({MIN_SCREEN_COUNT}-{MAX_SCREEN_COUNT})",
            style="Hint.TLabel",
        ).pack(side="left")

        ttk.Label(screens, textvariable=self.status_var, style="Status.TLabel").pack(
            anchor="w", pady=(px(8), px(2))
        )
        ttk.Label(
            screens,
            text=tr("settings.screens_hint"),
            style="Hint.TLabel",
            wraplength=px(500),
            justify="left",
        ).pack(anchor="w", pady=(px(2), 0))

        # -- edge switching ----------------------------------------------------
        edge = ttk.LabelFrame(
            outer, text=tr("settings.section.edge"), padding=(px(14), px(10))
        )
        edge.pack(fill="x", pady=(px(12), 0))

        grid = ttk.Frame(edge)
        grid.pack(fill="x")
        ttk.Label(grid, text=tr("settings.edge_zone")).grid(row=0, column=0, sticky="w", pady=px(3))
        ttk.Spinbox(
            grid,
            from_=MIN_EDGE_ZONE_PX,
            to=MAX_EDGE_ZONE_PX,
            textvariable=self.var_zone,
            width=5,
        ).grid(row=0, column=1, sticky="w", padx=(px(8), px(6)))
        ttk.Label(
            grid,
            text=tr("settings.edge_zone_hint", min=MIN_EDGE_ZONE_PX, max=MAX_EDGE_ZONE_PX),
            style="Hint.TLabel",
        ).grid(row=0, column=2, sticky="w")

        ttk.Label(grid, text=tr("settings.margin")).grid(row=1, column=0, sticky="w", pady=px(3))
        ttk.Spinbox(
            grid,
            from_=MIN_LANDING_MARGIN_PX,
            to=MAX_LANDING_MARGIN_PX,
            increment=2,
            textvariable=self.var_margin,
            width=5,
        ).grid(row=1, column=1, sticky="w", padx=(px(8), px(6)))
        ttk.Label(
            grid,
            text=tr("settings.margin_hint"),
            style="Hint.TLabel",
        ).grid(row=1, column=2, sticky="w")

        ttk.Label(grid, text=tr("settings.settle")).grid(row=2, column=0, sticky="w", pady=px(3))
        ttk.Spinbox(
            grid,
            from_=MIN_SETTLE_MS,
            to=MAX_SETTLE_MS,
            increment=10,
            textvariable=self.var_settle,
            width=5,
        ).grid(row=2, column=1, sticky="w", padx=(px(8), px(6)))
        ttk.Label(
            grid,
            text=tr("settings.settle_hint", min=MIN_SETTLE_MS, max=MAX_SETTLE_MS),
            style="Hint.TLabel",
        ).grid(row=2, column=2, sticky="w")
        settle_info = ttk.Label(grid, text="ⓘ", style="Info.TLabel", cursor="hand2")
        settle_info.grid(row=2, column=3, sticky="w", padx=(px(6), 0))
        _Tooltip(
            settle_info,
            tr("settings.settle_info"),
            palette=tooltip_palette,
            family=family,
            scale=self._scale,
            max_width=320,
        )

        ttk.Checkbutton(
            edge,
            text=tr("settings.show_toast"),
            variable=self.var_toast,
        ).pack(anchor="w", pady=(px(8), px(2)))
        ttk.Checkbutton(
            edge,
            text=tr("settings.hotkeys"),
            variable=self.var_hotkeys,
        ).pack(anchor="w", pady=px(2))

        # -- how it works ------------------------------------------------------
        tips = ttk.LabelFrame(
            outer, text=tr("settings.section.tips"), padding=(px(14), px(10))
        )
        tips.pack(fill="x", pady=(px(12), 0))
        ttk.Label(
            tips,
            text=tr("settings.tips"),
            style="Hint.TLabel",
            justify="left",
            wraplength=px(500),
        ).pack(anchor="w")

        self.message_label = ttk.Label(
            outer, textvariable=self.message_var, style="Message.TLabel"
        )
        self.message_label.pack(anchor="w", pady=(px(8), px(4)))

        buttons = ttk.Frame(outer)
        buttons.pack(fill="x", pady=(px(6), 0))
        ttk.Button(buttons, text=tr("settings.quit"), command=self.app.shutdown).pack(side="left")
        ttk.Button(buttons, text=tr("settings.save"), command=self._save).pack(side="right")
        ttk.Button(buttons, text=tr("settings.close"), command=self.close).pack(
            side="right", padx=(0, px(8))
        )
        ttk.Button(buttons, text=tr("settings.defaults"), command=self._reset_defaults).pack(
            side="right", padx=(0, px(8))
        )

        # Center on the primary monitor and take focus when opened from the tray.
        win.update_idletasks()
        _set_title_bar_dark(win, dark)
        width = win.winfo_reqwidth()
        height = win.winfo_reqheight()
        monitor = app.backend.get_primary_monitor_rect()
        x = monitor.left + max(0, (monitor.width - width) // 2)
        y = monitor.top + max(0, (monitor.height - height) // 2 - px(24))
        win.geometry(f"+{x}+{y}")
        win.lift()
        win.focus_force()

    # -- actions -------------------------------------------------------------

    def _load_values(self, cfg: Config) -> None:
        if self.var_count is None or self.var_zone is None or self.var_margin is None:
            return
        self.var_count.set(str(cfg.screen_count))
        self.var_zone.set(str(cfg.edge_zone_px))
        self.var_margin.set(str(cfg.cursor_landing_margin_px))
        if self.var_settle is not None:
            self.var_settle.set(str(cfg.settle_time_ms))
        if self.var_toast is not None:
            self.var_toast.set(cfg.show_toast)
        if self.var_hotkeys is not None:
            self.var_hotkeys.set(cfg.hotkeys_enabled)
        if self.var_language is not None:
            self.var_language.set(LANGUAGES.get(cfg.language, LANGUAGES[DEFAULT_LANGUAGE]))
        if self.var_theme is not None:
            code = cfg.theme if cfg.theme in self._theme_labels else "system"
            self.var_theme.set(self._theme_labels.get(code, self._theme_labels.get("system", "")))

    def _set_message(self, text: str, error: bool = False) -> None:
        if self.message_var is None or self.message_label is None:
            return
        self.message_var.set(text)
        self.message_label.configure(style="Error.TLabel" if error else "Message.TLabel")

    def _save(self) -> None:
        if self.var_count is None or self.var_zone is None or self.var_margin is None:
            return
        current = self.app.config
        try:
            count = int(self.var_count.get().strip())
            zone = int(self.var_zone.get().strip())
            margin = int(self.var_margin.get().strip())
            settle = (
                int(self.var_settle.get().strip())
                if self.var_settle
                else current.settle_time_ms
            )
        except (ValueError, tk.TclError):
            self._set_message(
                translate("settings.invalid_numbers", current.language), error=True
            )
            return
        language = current.language
        if self.var_language is not None:
            language = _LANGUAGE_BY_LABEL.get(self.var_language.get(), current.language)
        theme = current.theme
        if self.var_theme is not None:
            theme = self._theme_by_label.get(self.var_theme.get(), current.theme)
        new_config = Config(
            screen_count=count,
            edge_zone_px=zone,
            cursor_landing_margin_px=margin,
            show_toast=bool(self.var_toast.get()) if self.var_toast else current.show_toast,
            toast_duration_ms=current.toast_duration_ms,
            hotkeys_enabled=bool(self.var_hotkeys.get())
            if self.var_hotkeys
            else current.hotkeys_enabled,
            settle_time_ms=settle,
            language=language,
            theme=theme,
        ).normalized()
        language_changed = new_config.language != current.language
        theme_changed = new_config.theme != current.theme
        self.app.apply_config(new_config)
        if language_changed or theme_changed:
            # Rebuild the window so labels and colors match the new appearance.
            self.close()
            self._build()
        else:
            self._load_values(self.app.config)
        self._set_message(translate("settings.saved", self.app.config.language))

    def _reset_defaults(self) -> None:
        if self.status_var is None:
            return
        self._load_values(Config())
        self._set_message(
            translate("settings.defaults_loaded", self.app.config.language)
        )
