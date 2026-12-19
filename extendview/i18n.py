"""User-interface translations (English and Simplified Chinese)."""

from __future__ import annotations

DEFAULT_LANGUAGE = "en"

# Canonical language codes mapped to the names shown in the language selector.
LANGUAGES: dict[str, str] = {
    "en": "English",
    "zh-CN": "简体中文",
}

_LANGUAGE_ALIASES = {
    "en": "en",
    "en-us": "en",
    "en-gb": "en",
    "english": "en",
    "zh": "zh-CN",
    "zh-cn": "zh-CN",
    "zh-hans": "zh-CN",
    "zh-sg": "zh-CN",
    "cn": "zh-CN",
    "chinese": "zh-CN",
    "中文": "zh-CN",
    "简体中文": "zh-CN",
}


def normalize_language(value: object) -> str:
    """Map a config/CLI value to a supported canonical language code."""
    if isinstance(value, str):
        code = value.strip().lower().replace("_", "-")
        return _LANGUAGE_ALIASES.get(code, DEFAULT_LANGUAGE)
    return DEFAULT_LANGUAGE


def translate(key: str, language: str = DEFAULT_LANGUAGE, **params: object) -> str:
    """Return the UI string for ``key`` in ``language``.

    Missing translations fall back to English and finally to the key itself,
    so an incomplete table can never crash the UI.
    """
    lang = normalize_language(language)
    text = STRINGS.get(lang, {}).get(key)
    if text is None:
        text = STRINGS[DEFAULT_LANGUAGE].get(key, key)
    if params:
        try:
            return text.format(**params)
        except (KeyError, IndexError, ValueError):
            return text
    return text


def window_unit(count: int, language: str = DEFAULT_LANGUAGE) -> str:
    """Localized window count phrase, e.g. ``4 windows`` / ``4 个窗口``."""
    key = "unit.window.one" if count == 1 else "unit.window.other"
    return translate(key, language, n=count)


STRINGS: dict[str, dict[str, str]] = {
    "en": {
        # -- toast / header / status --------------------------------------
        "unit.window.one": "{n} window",
        "unit.window.other": "{n} windows",
        "toast.screen": "Screen {active} of {count}",
        "toast.detail": "{dots}   ·   {windows} here",
        "toast.ready_detail": "ExtendView is ready — move the pointer into a screen edge",
        "toast.paused_title": "Edge switching paused",
        "toast.paused_detail": "Ctrl+Alt+P or the tray menu resumes it",
        "toast.resumed_title": "Edge switching resumed",
        "toast.resumed_detail": "Move the pointer into a screen edge to switch",
        "ui.header": "ExtendView — Screen {active} of {count}",
        "ui.paused_suffix": "  (paused)",
        "ui.status": (
            "Screen {active} of {count}  ·  {here} here  ·  "
            "{elsewhere} on other screens"
        ),
        "ui.already_running": (
            "ExtendView is already running.\n"
            "Use its tray icon next to the clock to open the settings."
        ),
        # -- tray menu -----------------------------------------------------
        "tray.prev": "Previous Screen\tCtrl+Alt+Left",
        "tray.next": "Next Screen\tCtrl+Alt+Right",
        "tray.pause": "Pause Edge Switching\tCtrl+Alt+P",
        "tray.gather": "Move All Windows Here",
        "tray.settings": "Settings...",
        "tray.quit": "Quit ExtendView",
        # -- settings window -----------------------------------------------
        "settings.title": "ExtendView Settings",
        "settings.subtitle": "Virtual screen workspaces for your desktop",
        "settings.section.general": "General",
        "settings.language": "Language:",
        "settings.theme": "Theme:",
        "settings.appearance_hint": "Language and theme apply after Save & Apply",
        "theme.system": "Follow system",
        "theme.light": "Light",
        "theme.dark": "Dark",
        "settings.section.screens": "Virtual screens",
        "settings.screen_count": "Number of virtual screens:",
        "settings.screens_hint": (
            "New windows join the active screen, and dialogs follow the screen "
            "of their parent window. Drag a title bar to an edge to move a "
            "window to the neighbouring screen."
        ),
        "settings.section.edge": "Edge switching",
        "settings.edge_zone": "Edge trigger zone:",
        "settings.edge_zone_hint": "px from the edge ({min}-{max})",
        "settings.margin": "Cursor landing margin:",
        "settings.margin_hint": "px inside the opposite edge",
        "settings.settle": "Pointer settle time:",
        "settings.settle_hint": "ms ignoring residual swipe motion ({min}-{max})",
        "settings.settle_info": (
            "Because of Windows pointer acceleration, a pointer settle time is "
            "needed to keep the cursor on the opposite side. If the cursor "
            "frequently fails to land on the opposite side, increase this value."
        ),
        "settings.show_toast": "Show on-screen indicator when switching screens",
        "settings.hotkeys": "Enable keyboard shortcuts (Ctrl+Alt+Left / Right, Ctrl+Alt+P)",
        "settings.section.tips": "How it works",
        "settings.tips": (
            "• Move the pointer into the left or right edge of the primary screen to "
            "flip to the adjacent virtual screen; it reappears on the opposite side.\n"
            "• Drag a window by its title bar into an edge to move it to the "
            "neighbouring screen.\n"
            "• Switching stops at the first and last screen. Ctrl+Alt+Left / Right "
            "also switch and move the pointer to the opposite side; Ctrl+Alt+P pauses "
            "edge switching.\n"
            "• Quitting brings every window back on one normal desktop."
        ),
        "settings.quit": "Quit ExtendView",
        "settings.save": "Save & Apply",
        "settings.close": "Close",
        "settings.defaults": "Defaults",
        "settings.saved": "Settings saved and applied.",
        "settings.defaults_loaded": "Defaults loaded. Click Save & Apply to use them.",
        "settings.invalid_numbers": (
            "Please enter whole numbers for the screen count and pixel values."
        ),
    },
    "zh-CN": {
        # -- toast / header / status --------------------------------------
        "unit.window.one": "{n} 个窗口",
        "unit.window.other": "{n} 个窗口",
        "toast.screen": "屏幕 {active} / {count}",
        "toast.detail": "{dots}   ·   此处 {windows}",
        "toast.ready_detail": "ExtendView 已就绪 — 将鼠标移到屏幕边缘即可切换",
        "toast.paused_title": "边缘切换已暂停",
        "toast.paused_detail": "按 Ctrl+Alt+P 或使用托盘菜单恢复",
        "toast.resumed_title": "边缘切换已恢复",
        "toast.resumed_detail": "将鼠标移到屏幕边缘即可切换",
        "ui.header": "ExtendView — 屏幕 {active} / {count}",
        "ui.paused_suffix": "  （已暂停）",
        "ui.status": (
            "屏幕 {active} / {count}  ·  此处 {here}  ·  其他屏幕 {elsewhere}"
        ),
        "ui.already_running": (
            "ExtendView 已在运行。\n"
            "请通过任务栏通知区域中的托盘图标打开设置。"
        ),
        # -- tray menu -----------------------------------------------------
        "tray.prev": "上一屏\tCtrl+Alt+Left",
        "tray.next": "下一屏\tCtrl+Alt+Right",
        "tray.pause": "暂停边缘切换\tCtrl+Alt+P",
        "tray.gather": "将所有窗口移到当前屏",
        "tray.settings": "设置...",
        "tray.quit": "退出 ExtendView",
        # -- settings window -----------------------------------------------
        "settings.title": "ExtendView 设置",
        "settings.subtitle": "为桌面提供虚拟扩展屏工作区",
        "settings.section.general": "常规",
        "settings.language": "语言：",
        "settings.theme": "主题：",
        "settings.appearance_hint": "语言和主题在点击“保存并应用”后生效",
        "theme.system": "跟随系统",
        "theme.light": "浅色",
        "theme.dark": "深色",
        "settings.section.screens": "虚拟屏",
        "settings.screen_count": "虚拟屏数量：",
        "settings.screens_hint": (
            "新窗口会加入当前虚拟屏，对话框跟随父窗口所在的虚拟屏。"
            "按住窗口标题栏拖到左/右边缘即可把窗口移到相邻虚拟屏。"
        ),
        "settings.section.edge": "边缘切换",
        "settings.edge_zone": "边缘触发宽度：",
        "settings.edge_zone_hint": "像素（距边缘 {min}-{max}）",
        "settings.margin": "光标落点边距：",
        "settings.margin_hint": "像素（落在对侧边缘内侧）",
        "settings.settle": "落点稳定时间：",
        "settings.settle_hint": "毫秒（忽略甩鼠标后的残余移动，{min}-{max}）",
        "settings.settle_info": (
            "由于 Windows 指针加速影响，需设置落点稳定时间以确保指针移至对侧。"
            "若频繁无法移至对侧，应调高此项。"
        ),
        "settings.show_toast": "切换虚拟屏时显示屏幕提示",
        "settings.hotkeys": "启用快捷键（Ctrl+Alt+左/右 切换，Ctrl+Alt+P 暂停）",
        "settings.section.tips": "使用说明",
        "settings.tips": (
            "• 将鼠标移到主屏左/右边缘即可切换到相邻虚拟屏，光标会出现在对侧边缘内侧。\n"
            "• 按住窗口标题栏拖到左/右边缘，窗口会随视图一起移到相邻虚拟屏。\n"
            "• 到第一屏/最后一屏后继续撞边不会循环切换。Ctrl+Alt+左/右 也可切换并把光标移到对侧；"
            "Ctrl+Alt+P 暂停边缘切换。\n"
            "• 退出后会恢复所有窗口，回到一个普通桌面。"
        ),
        "settings.quit": "退出 ExtendView",
        "settings.save": "保存并应用",
        "settings.close": "关闭",
        "settings.defaults": "恢复默认",
        "settings.saved": "设置已保存并应用。",
        "settings.defaults_loaded": "已载入默认值，点击“保存并应用”后生效。",
        "settings.invalid_numbers": "请输入整数（虚拟屏数量、像素和毫秒值）。",
    },
}
