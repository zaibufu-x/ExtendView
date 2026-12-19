# Changelog

All notable changes to ExtendView are documented in this file.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and
this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.0.0] - 2026-12-19

Initial public release.

### Added

- Virtual screen workspaces on a single Windows monitor: touching the left/right
  edge switches immediately, the pointer lands inside the opposite edge, and
  switching stops at the first and last screen.
- Whole-group window switching: only the active screen's windows stay visible
  (also in the taskbar and Alt+Tab); owner-aware dialogs; windows hidden by
  their own application are left alone; minimized/maximized states are kept.
- Drag-to-edge window moving for classic Win32 frames and custom-chrome
  windows (Chromium/Electron/WinUI apps such as VS Code, Chrome, Edge, QQ),
  with the drag continuing on the opposite side.
- Keyboard shortcuts: `Ctrl+Alt+Left` / `Ctrl+Alt+Right` to switch,
  `Ctrl+Alt+P` to pause edge switching.
- Post-switch pointer settle (`settle_time_ms`, default 20 ms) using a
  short-lived low-level mouse hook plus a re-centring fallback to absorb the
  residual momentum of fast swipes. The setting has an info tooltip in the
  settings dialog.
- Per-screen last-focused window restoration.
- Crash recovery and session persistence (`state.json`); clean quit reveals all
  windows again.
- Native Win32 notification-area icon with localized popup menu, Tkinter/ttk
  settings dialog, and a non-activating Win32 on-screen indicator.
- Settings: number of virtual screens (2-9), edge trigger zone, cursor landing
  margin, settle time, indicator on/off, hotkeys on/off, language, theme.
- English and Simplified Chinese interface (`language`: `en` / `zh-CN`).
- Light / Dark / Follow-system themes for the settings window (including its
  title bar), info tooltips and the on-screen indicator.
- Zero third-party runtime dependencies (Python 3.10+ standard library only).
- Single-file standalone `ExtendView.exe` build via PyInstaller
  (`build_exe.bat`) with embedded Windows version metadata.
- Unit test suite covering edge detection, window model, controller (fake
  backend), ownership, drag tracking, settle window, config, state, storage,
  translations, theme and tray metadata.
