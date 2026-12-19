# ExtendView

**简体中文** · [English](#english)

<a id="zh-cn"></a>

## 简体中文

ExtendView 把一块 Windows 显示器变成多个**虚拟屏工作区**。每个虚拟屏拥有一组应用窗口：当鼠标指针碰到主屏的左右边缘时，ExtendView 立即切换到相邻虚拟屏，隐藏上一组窗口、显示目标组窗口，并把光标放到对侧边缘内侧——手感就像跨越到相邻的物理显示器。

你也可以按住窗口标题栏把它拖到左右边缘，把窗口一起带到相邻虚拟屏。

> ExtendView 建立的是工作区分组，不是真正的显示设备：应用仍然只看到一块显示器，窗口是被隐藏/显示的，而不是移动到驱动级虚拟显示器上。

### 功能

- **撞边切换** —— 指针碰到主屏左/右边缘立即切换，光标出现在对侧边缘内侧。
- **落点稳定期** —— 每次切换后光标会在落点短暂停留（默认 20 ms），快速甩鼠标的残余移动不会把光标带过新屏幕，也不会误触发下一次切换。
- **整组窗口切换** —— 每个打开的窗口都属于某个虚拟屏；只有当前虚拟屏的窗口可见（任务栏和 Alt+Tab 中也一样）。
- **拖窗口到边缘移屏** —— 按住任意窗口的标题栏拖到左/右边缘，窗口和视图一起切到相邻虚拟屏，光标跳到对侧，拖拽无缝继续。经典 Win32 边框以及自绘标题栏窗口（VS Code、Chrome、Edge、QQ 等 Chromium/Electron/WinUI 应用）都支持。
- **不循环** —— 切到第一个/最后一个虚拟屏后停止。
- **智能窗口归属** —— 新打开的窗口加入当时处于活动状态的虚拟屏；对话框跟随其父窗口所在的虚拟屏。应用自己隐藏的窗口（例如“最小化到托盘”）绝不会被强行弹出来。
- **焦点恢复** —— 每个虚拟屏记住自己最近聚焦的窗口，切回来时自动恢复。
- **崩溃恢复** —— 窗口与虚拟屏的归属关系持续保存。ExtendView 被强杀或崩溃后，已隐藏的窗口保持隐藏，下次启动自动恢复布局；正常退出会显示所有窗口并清除会话记录。
- **系统托盘控制** —— 上一屏/下一屏、暂停边缘切换、将所有窗口移到当前屏、设置、退出（原生 Win32 通知区域图标）。
- **键盘快捷键** —— `Ctrl+Alt+Left` / `Ctrl+Alt+Right` 切换（和撞边切换一样会把光标移到对侧），`Ctrl+Alt+P` 暂停/恢复边缘切换。
- **屏幕提示条** —— 每次切换后在屏幕底部显示一个不抢焦点的小提示条（可通过设置关闭）。
- **零第三方依赖** —— 只使用 Python 标准库：`ctypes` 调用 Win32、Tkinter/ttk 构建设置界面、原生 `Shell_NotifyIcon` 托盘图标。任何 Python 3.10+ 环境都能直接运行。
- **英文 / 简体中文界面** —— 在 *设置 → 常规 → 语言* 中切换（或修改 `config.json` 的 `language`）。设置窗口、托盘菜单、屏幕提示条和状态文字全部本地化，点击*保存并应用*后立即生效。
- **浅色 / 深色 / 跟随系统主题** —— 在 *设置 → 常规 → 主题* 中选择外观。主题作用于设置窗口（含标题栏）、信息气泡提示和屏幕提示条；“跟随系统”会跟随 Windows 应用明暗设置，点击*保存并应用*后立即生效。

### 环境要求

- Windows 10 或 Windows 11（64 位），已在 Windows 11 build 26300 上测试。
- Python 3.10+（已在 Python 3.13 与 3.15 上测试）。
- 不需要任何第三方包。

### 快速开始

```bat
cd ExtendView
python -m extendview
```

不想显示控制台窗口时，直接双击 **`run.pyw`**（或运行 `pythonw run.pyw`）。

也可以安装为命令：

```bat
pip install -e .
extendview
```

如果只是想在**没有安装 Python** 的电脑上运行，直接使用打包好的单文件程序 `dist\ExtendView.exe`（GitHub 上从 Releases 下载；本地可用 `build_exe.bat` 生成，详见下文“打包为独立 exe”）。

> **提示**：首次双击 exe 时若弹出“Windows 已保护你的电脑 / 未知发布者”，点击 **更多信息 → 仍要运行** 即可。

ExtendView 会在后台运行，并在时钟旁边的通知区域显示托盘图标。同一时间只能运行一个实例。

### 使用方法

| 操作 | 方式 |
|---|---|
| 下一个虚拟屏 | 鼠标移到主屏**右**边缘（或按 `Ctrl+Alt+Right`） |
| 上一个虚拟屏 | 鼠标移到主屏**左**边缘（或按 `Ctrl+Alt+Left`） |
| 切换后的光标位置 | 无论来自撞边、快捷键还是托盘菜单，光标总会落在**对侧**边缘内侧 |
| 把窗口移到下/上一个虚拟屏 | 按住窗口**标题栏**拖到右/左边缘 |
| 暂停 / 恢复边缘切换 | `Ctrl+Alt+P`，或托盘菜单 → *暂停边缘切换* |
| 把所有窗口集中到当前屏 | 托盘菜单 → *将所有窗口移到当前屏* |
| 打开设置 | 托盘菜单 → *设置...*（或左键单击托盘图标） |
| 退出（并恢复所有窗口） | 托盘菜单 → *退出 ExtendView*，或设置窗口里的 *退出 ExtendView* 按钮 |

说明：

- 切换后，光标会落在**对侧**边缘内侧 `cursor_landing_margin_px` 像素处，纵向位置保持不变。例如撞右边缘会落在新屏幕的左侧附近，这样继续向右移动就能穿过整个屏幕去下一屏。
- 在接下来的 `settle_time_ms` 毫秒（默认 20 ms）内会忽略鼠标移动，把光标稳定在落点。这能吸收快速甩鼠标的残余移动——否则 Windows 的指针加速会把它放大，把光标一路带过新屏幕。这段短暂窗口内也会忽略边缘触发，避免手部回弹立刻又切回去。将 `settle_time_ms` 设为 `0` 可关闭此功能。
- 切到第一个和最后一个虚拟屏后继续撞边不会循环切换，光标停在边缘。
- 撞边切换要求**干净地靠近**边缘：到达边缘时按着任意鼠标键（框选文字、拖动边框缩放、拖动非窗口标题栏的东西）都不会切换，需要先把指针移出边缘触发区再重新进入。直接在边缘上按下的点击也不会触发任何操作。
- 按住标题栏拖动窗口并在边缘切换时，跳跃后仍保持标题栏上的抓取点不变，可以继续在新屏幕里拖拽。
- 快捷键与托盘切换同样会把光标移到对侧（*下一屏* 落在左侧，*上一屏* 落在右侧）。如果光标恰好停在边缘上，切换后会被忽略，直到它离开边缘再回来。
- 暂停边缘切换时，快捷键/托盘切换与暂停开关仍然可用。

### 工作原理

#### 隐藏窗口

ExtendView 用 `ShowWindow(hwnd, SW_HIDE)` 隐藏窗口，用 `ShowWindow(hwnd, SW_SHOWNA)` 恢复显示：

- 被隐藏的窗口会从屏幕、任务栏、Alt+Tab 和任务视图中消失，但应用仍照常运行。
- `SW_SHOWNA` 显示窗口时不会激活它，也**不会改变其最大化/最小化状态**：最大化的窗口恢复后仍然最大化，最小化的窗口回到任务栏后仍然是最小化状态。
- 对 DWM cloak（`DWMWA_CLOAK`）只读取、不写入：Windows 11 拒绝对其他进程的窗口调用 `DwmSetWindowAttribute(DWMWA_CLOAK, ...)`（返回 `E_ACCESSDENIED`），因此用可跨进程的 `ShowWindow` 实现。被系统 DWM cloak 的窗口（挂起的 UWP 应用、位于其他 Windows 虚拟桌面上的窗口）会被忽略。
- 应用自己隐藏的窗口（例如纯托盘窗口）不会被当作“被 ExtendView 隐藏”，绝不会违背应用意愿把它显示出来。
- 对无响应（挂起）的应用改用 `ShowWindowAsync`，鼠标轮询循环永远不会被卡住；后续的周期扫描会补完状态转换。

#### 窗口归属

- 启动时，所有当前可见窗口归入活动的虚拟屏。
- 新打开的窗口加入当时活动的虚拟屏。
- 新的附属窗口（对话框、模态框、子窗口）跟随其所有者窗口所在的虚拟屏，即使所有者当前处于隐藏状态。后台隐藏应用弹出的对话框也会和父窗口一起保持隐藏。
- 每 250 ms 通过 `EnumWindows` 扫描一次新窗口。可管理的候选窗口是：有标题、尺寸大于 48×32 像素、不是工具窗口、属于其他进程、且不是外壳界面（桌面、任务栏、开始菜单等）的可见顶层窗口。
- 切走时已经不可见的窗口（例如已最小化到托盘）不会被触碰；如果应用在其所在虚拟屏不活动时重新显示了自己的窗口，扫描会再次把它隐藏。

#### 拖到边缘的判定

指针每 15 ms 轮询一次。按下鼠标左键时，ExtendView 记录指针下方的顶层窗口及其位置尺寸。满足以下任一条件时，这次按压会被判定为窗口拖拽：

1. **经典标题栏命中测试** —— 对窗口发送 `WM_NCHITTEST`，按下点返回 `HTCAPTION`（资源管理器、记事本、Tk 等标准 Win32 边框）。60 ms 超时的 `SendMessageTimeout` 可避免无响应应用卡住轮询循环。
2. **窗口跟随指针** —— 按住按键期间，被按下的窗口随指针一起移动（方向相同、距离一致，容差可吸收事件延迟，且尺寸不变）。第二个信号与 UI 框架无关，正是它让自绘标题栏窗口也能工作：VS Code、Chrome、Edge、QQ、WorkBuddy 等 Chromium/Electron/WinUI 窗口自己绘制标题栏，`WM_NCHITTEST` 返回 `HTCLIENT`，并由应用自己启动原生窗口拖动。

在窗口内容区拖动（选择文字、拖动列表项、拖动标签页）不会移动整个窗口，永远不会触发切换；拖动边框缩放会改变窗口尺寸，同样被忽略；最大化窗口拖动时先恢复，会以新几何位置重新锚定，一旦跟随指针即被识别。只有按住标题栏拖动才能把窗口移到其他虚拟屏。

#### 外观（主题）

`theme` 取值为 `system`（默认）、`light`、`dark`。“跟随系统”读取 Windows 应用主题（`HKCU\Software\Microsoft\Windows\CurrentVersion\Themes\Personalize\AppsUseLightTheme`）：Windows 深色时 ExtendView 为深色，否则为浅色。每次打开设置窗口以及每次显示屏幕提示条时都会重新解析该值，所以切换 Windows 主题无需重启。浅色主题保留原生 ttk *vista* 外观；深色主题使用定制的 *clam* 调色板、深色标题栏（DWM 沉浸式深色模式）以及深色的信息气泡与提示条。托盘菜单由 Windows 绘制，自身跟随系统主题。

#### 切换后的落点稳定期

快速甩动鼠标时，即使光标已经撞到边缘，手仍在继续移动。在屏幕翻转的瞬间，Windows 的指针加速可能把光标带离落点——有时直接横穿新屏幕甚至撞到对侧边缘，从而再触发一次切换，看起来就像光标没有移动到对侧。

为了让落点确定可靠，每次切换（撞边、快捷键、托盘或拖拽）都会开启一个短暂的稳定窗口（`settle_time_ms`，默认 20 ms）：

- 仅在该窗口期间安装低级鼠标钩子（`WH_MOUSE_LL`）并吞掉鼠标移动事件，窗口结束立即卸载，平时对指针输入零开销。鼠标按键和滚轮完全不受影响。
- 作为兜底（或处理钩子生效前漏过的输入），窗口内每次轮询也会把指针拉回落点。
- 窗口期间暂停边缘触发，残余移动或手部回弹都不会触发反向切换。拖拽窗口时，拖拽会在落点侧短暂停住，之后正常继续。

#### 崩溃恢复与保存的状态

- `state.json` 保存当前活动虚拟屏以及窗口到虚拟屏的映射（窗口句柄、进程 ID、窗口类名、虚拟屏、隐藏标志）。加载时会用句柄、进程 ID 与类名校验每个条目，失效或被复用的句柄会被忽略。
- 崩溃后重启时：恢复映射，显示活动屏上的窗口，其他屏上的窗口保持隐藏（包括崩溃前就已经隐藏的窗口）。
- 正常退出会显示所有被隐藏的窗口并删除 `state.json`。

### 设置

从托盘菜单打开 **设置...**。点击**保存并应用**后改动立即生效并写入 `config.json`。**恢复默认**会把默认值填入表单；**关闭**会丢弃未保存的修改。界面语言（*常规 → 语言*：English / 简体中文）和颜色主题（*常规 → 主题*：跟随系统 / 浅色 / 深色）在对话框顶部选择，应用后整个界面——设置窗口、气泡提示和屏幕提示条——立即切换。

*落点稳定时间* 旁的 ⓘ 图标会弹出气泡，说明 Windows 指针加速的影响，并提示若频繁无法移至对侧应调高此项。

| 配置项 | 默认值 | 取值范围 | 说明 |
|---|---|---|---|
| `screen_count` | `3` | 2–9 | 虚拟屏数量。缩小时，被移除虚拟屏上的窗口会合并到新的最后一个虚拟屏。 |
| `edge_zone_px` | `2` | 1–32 | 屏幕左/右边缘触发区宽度，单位物理像素。 |
| `cursor_landing_margin_px` | `32` | 4–600，且不小于 `edge_zone_px + 2` | 切换后光标落在对侧边缘内侧的距离，单位物理像素。 |
| `show_toast` | `true` | — | 切换/暂停后是否显示屏幕提示条。 |
| `toast_duration_ms` | `1100` | 200–10000 | 提示条显示时长。 |
| `hotkeys_enabled` | `true` | — | 启用 `Ctrl+Alt+Left`、`Ctrl+Alt+Right` 和 `Ctrl+Alt+P`。 |
| `settle_time_ms` | `20` | 0–1000 | 切换后忽略鼠标移动、把指针稳定在落点的时长（吸收快速甩动的惯性）。`0` 表示关闭稳定期。 |
| `language` | `"en"` | `"en"`, `"zh-CN"` | 界面语言：英文或简体中文。也接受 `zh`、`zh_CN`、`简体中文` 等写法。 |
| `theme` | `"system"` | `"system"`, `"light"`, `"dark"` | 设置窗口、气泡提示与屏幕提示条的颜色主题。`system` 跟随 Windows 应用主题（`AppsUseLightTheme`）。也接受 `auto`、`跟随系统`、`浅色`、`深色` 等写法。 |

像素值均为物理屏幕像素（在 150% 缩放下，32 px 约等于 21 个逻辑像素）。手工编辑 `config.json` 时，超出范围的值会自动收敛到合法范围。

### 数据文件

所有数据默认位于 `%APPDATA%\ExtendView\`，可通过环境变量 `EXTENDVIEW_DATA_DIR` 改到其他目录：

| 文件 | 用途 |
|---|---|
| `config.json` | 用户设置（点击*保存并应用*时写入）。 |
| `state.json` | 用于崩溃恢复的实时会话布局；正常退出时删除。 |
| `extendview.log` | 轮转诊断日志（512 KB × 1 份备份）。 |

`state.json` 只在 ExtendView 运行期间写入；应用关闭时删除它没有任何影响。

### 局限与注意事项

- **单显示器设计。** 只有主屏的左右边缘会触发切换。多显示器环境下其他显示器上的窗口仍会被管理（切换时会被隐藏），因此建议在单显示器上使用，或在多显示器桌面上关闭 ExtendView。
- **管理员权限窗口。** Windows 禁止普通进程隐藏提权进程的窗口（UIPI）。这类窗口会在所有虚拟屏上保持可见；ExtendView 只会记录一次警告，不会反复重试。如需管理管理员权限应用，请以管理员身份运行 ExtendView。
- **独占全屏游戏**会捕获或锁定指针，指针到不了显示器边缘；这类场景请用 `Ctrl+Alt+Left/Right`。隐藏全屏应用可能使其最小化或暂停，取决于具体应用。
- **不循环切换。** 第一屏和最后一屏是硬边界。
- **切换后的短暂停顿。** 每次切换后的 `settle_time_ms` 内，指针被固定在落点，期间忽略鼠标移动和边缘切换。如果你的鼠标特别快或特别慢，可在设置中调整 `settle_time_ms`（0–1000 ms）。
- **不是真正的显示设备。** 应用看不到额外显示器，窗口也无法摆到物理屏幕边界之外。
- **位于其他 Windows 11 虚拟桌面上的窗口 / 挂起的 UWP 应用**会被 DWM cloak，在它们出现在当前桌面之前会被忽略。
- **启动时：** ExtendView 启动时已打开的窗口都会加入第一个虚拟屏（除非恢复了上一次的会话）。

### 开发

```
ExtendView/
├── run.pyw                   # 无控制台启动器（pythonw）
├── requirements.txt          # 空文件：仅使用标准库
├── pyproject.toml
├── build_exe.bat             # PyInstaller 打包脚本（生成单文件 exe）
├── LICENSE                   # MIT 许可证
├── CHANGELOG.md              # 版本变更记录
├── RELEASING.md              # 发布步骤说明
├── .github/workflows/release.yml  # 推送 v* 标签时自动测试、打包并创建 Release
├── extendview/
│   ├── app.py                # Tk 定时器、热键、托盘/动作队列、生命周期
│   ├── backend.py            # 高层 Win32 后端（可见性、焦点、窗口发现）
│   ├── config.py             # 设置数据类、校验、读写
│   ├── i18n.py               # 英文 / 简体中文界面文案
│   ├── controller.py         # 工作区编排（与界面无关，可单元测试）
│   ├── edges.py              # 撞边状态机与落点几何计算
│   ├── geometry.py           # Rect 辅助
│   ├── model.py              # 纯窗口-虚拟屏映射
│   ├── state.py              # 会话状态（崩溃恢复）
│   ├── storage.py            # 数据目录与原子 JSON 写入
│   ├── theme.py              # 浅色/深色调色板与 Windows 主题检测
│   ├── ui_settings.py        # Tkinter/ttk 设置窗口
│   ├── ui_toast.py           # 原生 Win32 不抢焦点屏幕提示条
│   ├── ui_tray.py            # 原生 Win32 托盘图标与弹出菜单（Shell_NotifyIcon）
│   ├── version_info.txt      # exe 文件版本信息（PyInstaller）
│   ├── assets/extendview.ico # 应用 / 托盘图标
│   └── winapi.py             # 精简的 ctypes 绑定
└── tests/
    ├── test_config.py
    ├── test_controller.py    # 用假后端测试切换/拖拽/归属/会话逻辑
    ├── test_edges.py
    ├── test_i18n.py
    ├── test_metadata.py      # 版本号、许可证与发布文档一致性
    ├── test_model.py
    ├── test_state.py
    ├── test_storage.py
    ├── test_theme.py
    └── test_tray.py
```

运行单元测试（不需要与 Windows 桌面交互；包含中英文翻译键一致性检查）：

```bat
python -m unittest discover -s tests -v
```

控制器测试使用内存中的假后端；Win32 调用、真实输入注入、DWM 行为与焦点处理已在真实 Windows 11 桌面上单独验证。

#### 打包为独立 exe（给没有安装 Python 的人使用）

项目通过 PyInstaller 打包为单文件程序 **`dist\ExtendView.exe`**（约 13 MB，适用于 64 位 Windows 10/11；发布版本作为 GitHub Releases 附件提供，本地执行 `build_exe.bat` 也可生成）。把它单独发给对方，**双击即可运行，目标电脑无需安装 Python 或任何依赖**。程序行为与源码运行完全一致：托盘图标常驻，配置/状态/日志仍写入 `%APPDATA%\ExtendView\`。

- 单文件 exe 每次启动会先把运行库解压到临时目录，首次启动大约 1–3 秒（之后通常 1 秒左右）；启动后常驻托盘。
- exe 未做代码签名，Windows SmartScreen 可能提示“Windows 已保护你的电脑 / 未知发布者”，点击“更多信息 → 仍要运行”即可。
- PyInstaller 只能生成与构建机相同架构的 exe（这里是 x64）；如果需要在 ARM64 等平台使用，请在对应架构的 Python 环境下重新运行 `build_exe.bat`。

自行重新构建（构建机需要 Python 3.10+）：

```bat
pip install pyinstaller
build_exe.bat
```

`build_exe.bat` 等价于：

```bat
python -m PyInstaller --noconfirm --clean --onefile --windowed --name ExtendView ^
    --icon extendview\assets\extendview.ico ^
    --add-data "extendview\assets\extendview.ico;extendview\assets" ^
    --version-file extendview\version_info.txt ^
    --paths . run.pyw
```

`--onefile --windowed` 生成无控制台的单个 exe，并把 `extendview.ico` 一并打包为托盘/窗口/程序图标；即使图标资源缺失，托盘也会退回系统默认图标。`--version-file` 会把 `version_info.txt` 写入 exe 的文件属性（产品名、版本 1.0.0、版权信息等）。

#### 发布

版本号同步位置、发布前检查、GitHub Actions 自动打包与手动发布步骤见 [RELEASING.md](RELEASING.md)，变更记录见 [CHANGELOG.md](CHANGELOG.md)。推送 `v*` 标签后，`.github/workflows/release.yml` 会自动运行测试、构建 `ExtendView.exe` 并创建 GitHub Release。

### 许可证

本项目基于 [MIT License](LICENSE) 开源，Copyright (c) 2026 topleft。再分发时请保留 `LICENSE` 文件。

---

<a id="english"></a>

## English

ExtendView turns a single Windows monitor into several **virtual screen workspaces**. Each virtual screen owns a group of application windows. When the pointer touches the left or right edge of the primary monitor, ExtendView immediately flips to the adjacent virtual screen, hides the previous group's windows, shows the target group's windows, and places the pointer near the opposite edge — the same feeling as crossing onto a physically adjacent display.

You can also drag a window by its title bar into an edge to carry it to the neighbouring virtual screen.

> ExtendView creates workspace groups, not real display devices. Applications still see one monitor; windows are hidden/shown rather than moved onto a driver-level virtual display.

### Features

- **Edge switching** — touch the left or right edge of the primary monitor to switch immediately; the pointer reappears just inside the opposite edge.
- **Momentum settle** — after every switch the pointer is briefly held at its landing point (20 ms by default), so the residual motion of a fast swipe cannot carry it away across the new screen or trigger an accidental second switch.
- **Whole-group window switching** — every open window belongs to one virtual screen; only the active screen's windows are visible (in the taskbar and Alt+Tab too).
- **Drag a window to an edge** — grab any window by its title bar and drag it into the left or right edge. The window and the view flip to the neighbouring screen together, the pointer jumps to the opposite side, and the drag continues seamlessly. Works with classic Win32 frames as well as custom title bars (VS Code, Chrome, Edge, QQ, Electron and WinUI apps).
- **No wrap-around** — switching stops at the first and last virtual screen.
- **Smart window assignment** — new windows join the screen that is active when they appear; dialogs follow the screen of their owner window. Windows that an application hides itself (for example "minimize to tray") are never popped up behind its back.
- **Focus restoration** — each screen remembers its last focused window and restores it when you return.
- **Crash recovery** — window-to-screen assignments are saved continuously. If ExtendView is killed or crashes, hidden windows stay hidden and the layout is restored on the next launch. Quitting normally reveals every window and clears the session.
- **System tray control** — previous/next screen, pause edge switching, move all windows here, settings, quit (native Win32 notification-area icon).
- **Keyboard shortcuts** — `Ctrl+Alt+Left` / `Ctrl+Alt+Right` to switch (the pointer is moved to the opposite side, just like an edge switch), `Ctrl+Alt+P` to pause edge switching.
- **On-screen indicator** — a small non-activating pill shows the active screen after each switch (can be disabled).
- **Zero dependencies** — Python standard library only: `ctypes` for Win32, Tkinter/ttk for settings, and a native `Shell_NotifyIcon` tray icon. Runs with any Python 3.10+ installation.
- **English and Simplified Chinese UI** — switch the interface language in *Settings → General → Language* (or set `language` in `config.json`). The settings window, tray menu, on-screen indicators and status texts are all translated; the change applies immediately after *Save & Apply*.
- **Light / Dark / Follow system themes** — choose the appearance in *Settings → General → Theme*. The theme applies to the settings window (including its title bar), the info tooltips and the on-screen indicator; *Follow system* tracks the Windows app light/dark setting. The change applies immediately after *Save & Apply*.

### Requirements

- Windows 10 or Windows 11 (64-bit). Tested on Windows 11 build 26300.
- Python 3.10+ (tested with Python 3.13 and 3.15).
- No third-party packages are required.

### Quick start

```bat
cd ExtendView
python -m extendview
```

For a console-free launch, double-click **`run.pyw`** (or run `pythonw run.pyw`).

Alternatively install it as a command:

```bat
pip install -e .
extendview
```

If you just want to run ExtendView on a PC **without Python**, use the prebuilt single-file executable `dist\ExtendView.exe` (download it from Releases on GitHub, or build it locally with `build_exe.bat` — see *Packaging* below).

> **Tip:** if Windows SmartScreen shows "Windows protected your PC" / unknown publisher on first launch, click **More info → Run anyway**.

ExtendView runs in the background with a tray icon next to the clock. Only one instance can run at a time.

### Usage

| Action | How |
|---|---|
| Next virtual screen | Move the pointer into the **right** edge of the primary monitor (or press `Ctrl+Alt+Right`) |
| Previous virtual screen | Move the pointer into the **left** edge (or press `Ctrl+Alt+Left`) |
| Pointer position after switching | Always moved just inside the **opposite** edge, whether the switch came from an edge, a shortcut or the tray menu |
| Move a window to the next/previous screen | Drag the window **by its title bar** into the right/left edge |
| Pause / resume edge switching | `Ctrl+Alt+P` or tray menu → *Pause Edge Switching* |
| Bring every window onto the current screen | Tray menu → *Move All Windows Here* |
| Settings | Tray menu → *Settings...* (or left-click / activate the tray icon) |
| Quit (and show every window again) | Tray menu → *Quit ExtendView*, or the *Quit ExtendView* button in Settings |

Details:

- After a switch, the pointer lands `cursor_landing_margin_px` pixels inside the **opposite** edge at the same vertical position. For example, hitting the right edge lands you near the left edge of the new screen, so you can keep moving right across the screen to reach the next one.
- For the next `settle_time_ms` milliseconds (20 ms by default) pointer movement is ignored and the pointer stays at that landing point. This absorbs the leftover motion of a fast swipe, which would otherwise keep carrying the pointer across the new screen (Windows pointer acceleration amplifies it). Edge switching is also ignored during this brief window, so a recoil cannot bounce you straight back. Set `settle_time_ms` to `0` to disable this.
- Edge switching stops at the first and last virtual screen. The pointer stays at the edge; nothing wraps around.
- Switching requires a **clean approach** to the edge. Holding any mouse button when reaching the edge (text selection, resizing, dragging something that is not a window title bar) suppresses the switch; the pointer has to leave the edge zone and come back. A click that starts on the edge never triggers anything.
- When you drag a window by its title bar, the drag keeps the same grab point on the title bar after the jump, so you can keep dragging in the new screen.
- Keyboard and tray switches also move the pointer to the opposite side (left for *Next*, right for *Previous*). A pointer that happens to rest on an edge is ignored after the switch until it leaves the edge and comes back.
- Keyboard/tray switching and pausing still work while edge switching is paused.

### How it works

#### Hiding windows

ExtendView hides windows with `ShowWindow(hwnd, SW_HIDE)` and restores them with `ShowWindow(hwnd, SW_SHOWNA)`:

- Hidden windows disappear from the screen, the taskbar, Alt+Tab and Task View, while their applications keep running normally.
- `SW_SHOWNA` restores a window without activating it and **without changing its maximized or minimized state**: a maximized window comes back maximized, a minimized window comes back to the taskbar still minimized.
- DWM cloaking (`DWMWA_CLOAK`) is only read, never written: Windows 11 refuses `DwmSetWindowAttribute(DWMWA_CLOAK, ...)` on windows owned by another process (`E_ACCESSDENIED`), so `ShowWindow` is the portable cross-process mechanism. DWM-cloaked windows (suspended UWP apps, windows on other Windows virtual desktops) are ignored.
- Windows of applications that hide themselves (e.g. tray-only windows) are not treated as "hidden by ExtendView" and are never shown against the application's will.
- Calls on unresponsive ("hung") applications use `ShowWindowAsync`, so the mouse polling loop can never freeze; the periodic scan finishes the transition later.

#### Window assignment

- On startup all currently visible windows are adopted by the active virtual screen.
- A newly opened window joins whatever screen is active at that moment.
- A new owned window (a dialog, a modal box, a child window) joins the screen of its owner window, even if the owner is currently hidden. If a hidden application opens a dialog in the background, the dialog stays hidden with its parent.
- Windows are discovered by a scan every 250 ms (`EnumWindows`). Managed candidates are visible top-level windows that have a title, are larger than 48×32 px, are not tool windows, belong to another process, and are not shell surfaces (desktop, taskbar, Start menu, etc.).
- A window that was already hidden when you switched away (e.g. minimized to tray) is left untouched. If an application re-shows one of its windows while its screen is inactive, the scan hides it again.

#### Drag-to-edge detection

The pointer is polled every 15 ms. When the left button goes down, ExtendView records the top-level window under the pointer and its geometry. A press counts as a window drag when either:

1. **Classic caption hit test** — `WM_NCHITTEST` on the window reports `HTCAPTION` for the pressed point (standard Win32 frames such as Explorer, Notepad, Tk, ...). A 60 ms `SendMessageTimeout` keeps an unresponsive application from blocking the poll loop.
2. **Window follows the pointer** — while the button is held, the pressed window has moved together with the pointer (same direction, same distance within a tolerance that absorbs event latency, unchanged size). This second signal is toolkit-agnostic and is what makes custom-chrome windows work: VS Code, Chrome, Edge, QQ, WorkBuddy and other Chromium/Electron/WinUI windows draw their own title bars and report `HTCLIENT` from `WM_NCHITTEST`, starting the native window drag themselves.

Dragging inside a client area (text selection, moving items, dragging tabs) never moves the window itself and never triggers a switch; resizing changes the window size and is ignored; a window restored from maximized re-anchors on its new geometry and is recognised as soon as it follows the pointer. Only title-bar drags can move a window between screens.

#### Appearance (theme)

`theme` accepts `system` (default), `light` and `dark`. *Follow system* reads the Windows app theme (`HKCU\Software\Microsoft\Windows\CurrentVersion\Themes\Personalize\AppsUseLightTheme`) so ExtendView turns dark when Windows is in dark mode and light otherwise; the value is resolved again whenever the settings window is opened and whenever a screen indicator is shown, so switching the Windows theme takes effect without restarting. The light theme keeps the native ttk *vista* look; the dark theme uses a custom *clam* color palette, a dark title bar (DWM immersive dark mode) and dark info tooltips and indicator pills. The tray menu is drawn by Windows and follows the system theme on its own.

#### Post-switch pointer settle

A fast swipe keeps producing pointer movement after the cursor has reached the edge. By the time the screen has flipped, the hand is still moving, and Windows pointer acceleration can carry the cursor far from the landing point — sometimes all the way across the new screen or into the far edge, where it triggers another switch. That makes it look as if the cursor was not moved to the opposite side.

To make the landing deterministic, every switch (edge, shortcut, tray or drag) opens a short settle window (`settle_time_ms`, 20 ms by default):

- A low-level mouse hook (`WH_MOUSE_LL`) is installed just for that window and swallows mouse-move events; it is removed immediately when the window ends, so normal pointer input has no hook overhead. Mouse buttons and the wheel are never affected.
- As a fallback (or for input that slips through before the hook is active), every poll inside the window puts the pointer back at the landing point.
- Edge detection is paused for the window, so residual motion or hand recoil cannot trigger a bounce-back switch. During a window drag the drag simply pauses at the landing side and continues normally afterwards.

#### Crash recovery and saved state

- `state.json` holds the active screen and the window-to-screen mapping (window handle, process id, window class, screen, hidden flag). Entries are validated on load by handle, process id and class name, so stale or reused handles are ignored.
- On restart after a crash, the mapping is restored, windows on the active screen are revealed, and windows on other screens stay hidden (including windows that were already hidden before the crash).
- A clean quit reveals every hidden window and deletes `state.json`.

### Settings

Open **Settings...** from the tray menu. Changes take effect immediately when you click **Save & Apply** and are written to `config.json`. **Defaults** loads the default values into the form; **Close** discards unsaved edits. The interface language (*General → Language*: English / 简体中文) and the color theme (*General → Theme*: Follow system / Light / Dark) are selected at the top of the dialog and the whole UI — dialog, tooltips and on-screen indicator — switches as soon as you apply them.

The ⓘ icon next to *Pointer settle time* opens a tooltip explaining the effect of Windows pointer acceleration and advising you to raise the value if the pointer often fails to land on the opposite side.

| Key | Default | Range | Description |
|---|---|---|---|
| `screen_count` | `3` | 2–9 | Number of virtual screens. Shrinking merges the windows of removed screens into the new last screen. |
| `edge_zone_px` | `2` | 1–32 | Width of the trigger zone at the left/right monitor edge, in physical pixels. |
| `cursor_landing_margin_px` | `32` | 4–600, at least `edge_zone_px + 2` | How far inside the opposite edge the pointer lands after a switch, in physical pixels. |
| `show_toast` | `true` | — | Show the on-screen indicator after switching/pausing. |
| `toast_duration_ms` | `1100` | 200–10000 | How long the indicator stays visible. |
| `hotkeys_enabled` | `true` | — | Enable `Ctrl+Alt+Left`, `Ctrl+Alt+Right` and `Ctrl+Alt+P`. |
| `settle_time_ms` | `20` | 0–1000 | After a switch, how long pointer movement is ignored so the pointer stays at the landing point (absorbs fast-swipe momentum). `0` disables the settle window. |
| `language` | `"en"` | `"en"`, `"zh-CN"` | Interface language: English or Simplified Chinese. Aliases such as `zh`, `zh_CN` or `简体中文` are accepted. |
| `theme` | `"system"` | `"system"`, `"light"`, `"dark"` | Color theme of the settings window, tooltips and on-screen indicator. `system` follows the Windows app theme (`AppsUseLightTheme`). Aliases such as `auto`, `跟随系统`, `浅色` and `深色` are accepted. |

Pixel values are physical screen pixels (on a 150% display, 32 px is about 21 logical pixels). Out-of-range values in a hand-edited `config.json` are clamped automatically.

### Data files

Everything lives in `%APPDATA%\ExtendView\` unless the `EXTENDVIEW_DATA_DIR` environment variable points somewhere else:

| File | Purpose |
|---|---|
| `config.json` | User settings (written when you click *Save & Apply*). |
| `state.json` | Live session layout for crash recovery; deleted on clean exit. |
| `extendview.log` | Rotating diagnostic log (512 KB × 1 backup). |

`state.json` is only written while ExtendView is running; deleting it while the app is closed is harmless.

### Limitations and notes

- **Single-monitor design.** Only the left and right edges of the primary monitor trigger switching. On multi-monitor setups windows on other monitors are still managed (switching hides them), so use it with a single monitor or disable/close ExtendView on multi-monitor desks.
- **Elevated (administrator) windows.** Windows blocks a normal process from hiding windows of an elevated process (UIPI). Such windows stay visible on every virtual screen; ExtendView logs a single warning and does not retry them. Run ExtendView as administrator if you want elevated applications to be managed too.
- **Exclusive-fullscreen games** capture or clip the pointer, so the pointer never reaches a monitor edge; use `Ctrl+Alt+Left/Right` for those. Hiding a fullscreen application can minimize or pause it, depending on the application.
- **No wrap-around.** The first and last screens are hard stops.
- **Short post-switch pause.** For `settle_time_ms` after each switch, pointer movement and edge switching are ignored while the pointer is held at the landing point. Raise or lower `settle_time_ms` (0–1000 ms) in Settings if your mouse is unusually fast or slow.
- **No real display device.** Applications do not see extra monitors, and windows cannot be positioned beyond the physical screen bounds.
- **Windows on other Windows 11 virtual desktops / suspended UWP apps** are DWM-cloaked and are ignored until they are visible on the current desktop.
- **Startup:** windows already open when ExtendView starts all join the first virtual screen (unless a previous session is restored).

### Development

```
ExtendView/
├── run.pyw                   # console-free launcher (pythonw)
├── requirements.txt          # empty: standard library only
├── pyproject.toml
├── build_exe.bat             # one-file exe build script (PyInstaller)
├── LICENSE                   # MIT License
├── CHANGELOG.md              # release notes
├── RELEASING.md              # release guide
├── .github/workflows/release.yml  # test, build and publish a Release on v* tags
├── extendview/
│   ├── app.py                # Tk timers, hotkeys, tray/action queue, lifecycle
│   ├── backend.py            # high-level Win32 backend (visibility, focus, discovery)
│   ├── config.py             # settings dataclass, validation, load/save
│   ├── i18n.py               # English / Simplified Chinese UI strings
│   ├── controller.py         # workspace orchestration (UI-independent, testable)
│   ├── edges.py              # edge-hit state machine and landing geometry
│   ├── geometry.py           # Rect helper
│   ├── model.py              # pure window-to-screen bookkeeping
│   ├── state.py              # session state (crash recovery)
│   ├── storage.py            # data directory and atomic JSON writes
│   ├── theme.py              # light/dark palettes and Windows theme detection
│   ├── ui_settings.py        # Tkinter/ttk settings window
│   ├── ui_toast.py           # raw Win32 non-activating on-screen indicator
│   ├── ui_tray.py            # native Win32 tray icon and popup menu (Shell_NotifyIcon)
│   ├── version_info.txt      # exe version metadata (PyInstaller)
│   ├── assets/extendview.ico # application / tray icon
│   └── winapi.py             # thin ctypes bindings
└── tests/
    ├── test_config.py
    ├── test_controller.py    # switching/drag/ownership/session logic with a fake backend
    ├── test_edges.py
    ├── test_i18n.py
    ├── test_metadata.py      # version, license and release-doc consistency
    ├── test_model.py
    ├── test_state.py
    ├── test_storage.py
    ├── test_theme.py
    └── test_tray.py
```

Run the unit tests (no Windows desktop interaction required; includes a check that both language tables define the same keys):

```bat
python -m unittest discover -s tests -v
```

The controller tests use an in-memory fake backend; Win32 calls, real input injection, DWM behaviour and focus handling were verified separately against a live Windows 11 desktop.

#### Packaging as a standalone exe (for PCs without Python)

PyInstaller packages ExtendView as the single-file executable **`dist\ExtendView.exe`** (about 13 MB, 64-bit Windows 10/11; published builds are attached to GitHub Releases, and `build_exe.bat` produces it locally). Send that one file to anyone: it runs with a double-click and needs no Python or other dependencies on the target PC. Behaviour is identical to running from source: the tray icon stays resident and configuration/state/logs still live in `%APPDATA%\ExtendView\`.

- A one-file executable unpacks its runtime to a temporary folder on startup, so the first launch takes about 1–3 seconds (later launches are around a second); after that it stays in the tray.
- The executable is not code-signed, so Windows SmartScreen may warn about an unknown publisher; choose *More info → Run anyway*.
- PyInstaller can only build for the architecture of the build machine (x64 here); for ARM64 etc., rebuild with `build_exe.bat` under a matching Python installation.

To rebuild it yourself (Python 3.10+ required on the build machine):

```bat
pip install pyinstaller
build_exe.bat
```

`build_exe.bat` runs the equivalent of:

```bat
python -m PyInstaller --noconfirm --clean --onefile --windowed --name ExtendView ^
    --icon extendview\assets\extendview.ico ^
    --add-data "extendview\assets\extendview.ico;extendview\assets" ^
    --version-file extendview\version_info.txt ^
    --paths . run.pyw
```

`--onefile --windowed` produces a single console-free executable and bundles `extendview.ico` as the tray/window/exe icon; if the icon asset is missing, the tray falls back to the generic application icon. `--version-file` embeds `version_info.txt` into the exe's file properties (product name, version 1.0.0, copyright, ...).

#### Releasing

Version locations, pre-release checks, the GitHub Actions workflow and manual publishing steps are described in [RELEASING.md](RELEASING.md); changes are tracked in [CHANGELOG.md](CHANGELOG.md). Pushing a `v*` tag makes `.github/workflows/release.yml` run the tests, build `ExtendView.exe` and create a GitHub Release.

### License

Released under the [MIT License](LICENSE). Copyright (c) 2026 topleft. Keep the `LICENSE` file when redistributing.
