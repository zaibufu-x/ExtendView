"""Tk application layer: timers, tray, hotkeys, toast and settings wiring."""

from __future__ import annotations

import logging
import logging.handlers
import queue
import sys
import time
import tkinter as tk
from pathlib import Path

from . import winapi
from .backend import WindowsBackend
from .config import Config
from .controller import Controller
from .i18n import translate, window_unit
from .storage import data_dir as resolve_data_dir
from .theme import effective_theme
from .ui_settings import SettingsWindow
from .ui_toast import ToastOverlay

log = logging.getLogger(__name__)

MOUSE_POLL_MS = 15
SCAN_INTERVAL_MS = 250

# Virtual-key codes polled for the global hotkeys.
VK_CONTROL = 0x11
VK_MENU = 0x12
VK_LEFT = 0x25
VK_RIGHT = 0x27
VK_P = 0x50


def configure_logging(data_path: Path) -> None:
    """Log to a rotating file in the data directory (and stderr when present)."""
    root = logging.getLogger()
    root.setLevel(logging.INFO)
    formatter = logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
    try:
        file_handler = logging.handlers.RotatingFileHandler(
            data_path / "extendview.log",
            maxBytes=512 * 1024,
            backupCount=1,
            encoding="utf-8",
        )
        file_handler.setFormatter(formatter)
        root.addHandler(file_handler)
    except OSError:
        pass
    if sys.stderr is not None:
        stream_handler = logging.StreamHandler()
        stream_handler.setFormatter(formatter)
        stream_handler.setLevel(logging.INFO)
        root.addHandler(stream_handler)


class Application:
    """Wires the controller to Tk timers, the tray icon and the two windows."""

    def __init__(self, config: Config, data_path: Path) -> None:
        self.data_path = data_path
        self.config_path = data_path / "config.json"
        self.backend = WindowsBackend()
        self.config = config.normalized()
        self.controller = Controller(self.backend, self.config, data_path / "state.json")
        self.controller.on_switched = self._on_switched
        self.controller.on_paused_changed = self._on_paused_changed
        self.controller.on_inventory_changed = self._on_inventory_changed

        self.actions: "queue.Queue[str]" = queue.Queue()
        self.root = tk.Tk()
        self.root.withdraw()
        self.root.title("ExtendView")
        self.ui_scale = max(1.0, self.root.winfo_fpixels("1i") / 96.0)
        self.toast = ToastOverlay(
            self.backend.get_primary_monitor_rect,
            language=self.config.language,
            dark=self._is_dark(),
        )
        self.settings = SettingsWindow(self)
        self.tray = None

        self.ui_status = ""
        self.ui_header = "ExtendView"
        self._hotkey_prev = {"prev": False, "next": False, "pause": False}
        self._timer_mouse: str | None = None
        self._timer_scan: str | None = None
        self._toast_job: str | None = None
        self._closing = False
        self._error_log_at = 0.0

    def _is_dark(self) -> bool:
        """Whether the configured theme currently resolves to dark."""
        return effective_theme(self.config.theme) == "dark"

    # -- lifecycle -----------------------------------------------------------

    def run(self) -> None:
        self.controller.start()
        self._refresh_ui()
        self._start_tray()
        model = self.controller.model
        lang = self.config.language
        self._show_toast(
            translate(
                "toast.screen", lang, active=model.active + 1, count=model.screen_count
            ),
            translate("toast.ready_detail", lang),
        )
        self._timer_mouse = self.root.after(MOUSE_POLL_MS, self._mouse_tick)
        self._timer_scan = self.root.after(SCAN_INTERVAL_MS, self._scan_tick)
        try:
            self.root.mainloop()
        finally:
            self.shutdown()

    def shutdown(self) -> None:
        """Quit: reveal all hidden windows, drop the session and close the UI."""
        if self._closing:
            return
        self._closing = True
        for attr in ("_timer_mouse", "_timer_scan", "_toast_job"):
            job = getattr(self, attr, None)
            if job is not None:
                try:
                    self.root.after_cancel(job)
                except Exception:
                    pass
                setattr(self, attr, None)
        if self.tray is not None:
            try:
                self.tray.stop()
            except Exception:
                log.debug("Tray stop failed", exc_info=True)
            self.tray = None
        try:
            self.toast.destroy()
        except Exception:
            log.debug("Toast destroy failed", exc_info=True)
        try:
            self.controller.shutdown()
        except Exception:
            log.exception("Error while restoring windows on exit")
        try:
            self.settings.destroy()
        except Exception:
            log.debug("Settings destroy failed", exc_info=True)
        try:
            self.root.quit()
            self.root.destroy()
        except Exception:
            pass

    # -- timers --------------------------------------------------------------

    def _mouse_tick(self) -> None:
        if self._closing:
            return
        try:
            self._drain_actions()
            if self._closing:
                return
            self._poll_hotkeys()
            self.controller.mouse_tick()
        except Exception:
            self._log_throttled("Error in mouse poll loop")
        finally:
            if not self._closing:
                self._timer_mouse = self.root.after(MOUSE_POLL_MS, self._mouse_tick)

    def _scan_tick(self) -> None:
        if self._closing:
            return
        try:
            self.controller.scan()
        except Exception:
            self._log_throttled("Error in window scan")
        finally:
            if not self._closing:
                self._timer_scan = self.root.after(SCAN_INTERVAL_MS, self._scan_tick)

    def _log_throttled(self, message: str) -> None:
        now = time.monotonic()
        if now - self._error_log_at >= 5.0:
            self._error_log_at = now
            log.exception(message)

    # -- tray / hotkey actions ----------------------------------------------

    def _drain_actions(self) -> None:
        while True:
            try:
                action = self.actions.get_nowait()
            except queue.Empty:
                return
            try:
                self._handle_action(action)
            except Exception:
                self._log_throttled(f"Error while handling action {action!r}")
            if self._closing:
                return

    def _handle_action(self, action: str) -> None:
        if action == "prev":
            self.controller.prev_screen("tray")
        elif action == "next":
            self.controller.next_screen("tray")
        elif action == "toggle_pause":
            self.controller.set_paused(not self.controller.paused)
        elif action == "gather":
            moved = self.controller.gather_all_windows()
            log.info(
                "Gathered %d window(s) onto screen %d",
                moved,
                self.controller.model.active + 1,
            )
        elif action == "settings":
            self.open_settings()
        elif action == "quit":
            self.shutdown()
        else:
            log.warning("Unknown tray action %r", action)

    def _poll_hotkeys(self) -> None:
        if not self.config.hotkeys_enabled:
            for key in self._hotkey_prev:
                self._hotkey_prev[key] = False
            return
        ctrl = winapi.is_key_down(VK_CONTROL)
        alt = winapi.is_key_down(VK_MENU)
        states = {
            "prev": ctrl and alt and winapi.is_key_down(VK_LEFT),
            "next": ctrl and alt and winapi.is_key_down(VK_RIGHT),
            "pause": ctrl and alt and winapi.is_key_down(VK_P),
        }
        for name, down in states.items():
            if down and not self._hotkey_prev[name]:
                if name == "prev":
                    self.controller.prev_screen("hotkey")
                elif name == "next":
                    self.controller.next_screen("hotkey")
                else:
                    self.controller.set_paused(not self.controller.paused)
            self._hotkey_prev[name] = down

    # -- controller callbacks ------------------------------------------------

    def _on_switched(self) -> None:
        self._refresh_ui()
        lang = self.config.language
        model = self.controller.model
        active = model.active
        count = model.screen_count
        counts = self.controller.window_counts()
        dots = "  ".join("●" if index == active else "○" for index in range(count))
        here = counts[active] if active < len(counts) else 0
        detail = translate(
            "toast.detail", lang, dots=dots, windows=window_unit(here, lang)
        )
        self._show_toast(
            translate("toast.screen", lang, active=active + 1, count=count), detail
        )

    def _on_inventory_changed(self) -> None:
        self._refresh_ui()

    def _on_paused_changed(self, paused: bool) -> None:
        self._refresh_ui()
        lang = self.config.language
        if paused:
            self._show_toast(
                translate("toast.paused_title", lang),
                translate("toast.paused_detail", lang),
            )
        else:
            self._show_toast(
                translate("toast.resumed_title", lang),
                translate("toast.resumed_detail", lang),
            )

    def _refresh_ui(self) -> None:
        lang = self.config.language
        model = self.controller.model
        active = model.active
        count = model.screen_count
        counts = self.controller.window_counts()
        here = counts[active] if active < len(counts) else 0
        elsewhere = sum(counts) - here
        self.ui_header = translate("ui.header", lang, active=active + 1, count=count)
        self.ui_status = translate(
            "ui.status",
            lang,
            active=active + 1,
            count=count,
            here=window_unit(here, lang),
            elsewhere=window_unit(elsewhere, lang),
        )
        if self.tray is not None:
            self.tray.refresh(self._tray_header())
        self.settings.refresh_status()

    # -- UI helpers ----------------------------------------------------------

    def _show_toast(self, title: str, detail: str) -> None:
        if not self.config.show_toast or self._closing:
            return
        try:
            # Resolve the theme on every show so "Follow system" tracks Windows.
            self.toast.set_theme(self._is_dark())
            self.toast.show(title, detail)
        except Exception:
            self._log_throttled("Could not show the on-screen indicator")
            return
        if self._toast_job is not None:
            try:
                self.root.after_cancel(self._toast_job)
            except tk.TclError:
                pass
        self._toast_job = self.root.after(self.config.toast_duration_ms, self._hide_toast)

    def _hide_toast(self) -> None:
        self._toast_job = None
        try:
            self.toast.hide()
        except Exception:
            log.debug("Toast hide failed", exc_info=True)

    def _start_tray(self) -> None:
        tray = None
        try:
            from .ui_tray import TrayIcon

            tray = TrayIcon(
                post_action=self.actions.put,
                labels=self._tray_labels,
                is_paused=lambda: self.controller.paused,
            )
            tray.start()
            tray.refresh(self._tray_header())
            self.tray = tray
        except Exception:
            log.exception("Tray icon unavailable; opening Settings instead")
            if tray is not None:
                try:
                    tray.stop()
                except Exception:
                    log.debug("Tray cleanup failed", exc_info=True)
            self.tray = None
            self.open_settings()

    def _tray_header(self) -> str:
        if self.controller.paused:
            return self.ui_header + translate("ui.paused_suffix", self.config.language)
        return self.ui_header

    def _tray_labels(self) -> dict[str, str]:
        lang = self.config.language
        return {
            "header": self._tray_header(),
            "prev": translate("tray.prev", lang),
            "next": translate("tray.next", lang),
            "pause": translate("tray.pause", lang),
            "gather": translate("tray.gather", lang),
            "settings": translate("tray.settings", lang),
            "quit": translate("tray.quit", lang),
        }

    def open_settings(self) -> None:
        try:
            self.settings.open()
        except Exception:
            log.exception("Could not open the settings window")

    def apply_config(self, new_config: Config) -> None:
        new_config = new_config.normalized()
        # Update the language before the controller callbacks refresh the UI.
        self.config = new_config
        self.controller.apply_config(new_config)
        self.config = self.controller.config
        try:
            self.config.save(self.config_path)
        except OSError:
            log.exception("Could not save configuration")
        try:
            self.toast.set_language(self.config.language)
            self.toast.set_theme(self._is_dark())
        except Exception:
            log.debug("Toast appearance update failed", exc_info=True)
        self._refresh_ui()


def main() -> int:
    winapi.enable_dpi_awareness()
    data_path = resolve_data_dir()
    configure_logging(data_path)
    config = Config.load(data_path / "config.json")
    if not winapi.acquire_single_instance():
        winapi.message_box(
            translate("ui.already_running", config.language),
            "ExtendView",
        )
        return 0
    try:
        app = Application(config, data_path)
        app.run()
    except Exception:
        log.exception("Fatal error")
        return 1
    return 0
