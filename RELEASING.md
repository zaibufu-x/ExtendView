# 发布指南（Releasing）

本文档说明如何发布 ExtendView 的新版本。项目采用 [语义化版本](https://semver.org/lang/zh-CN/) 和 [MIT 许可证](LICENSE)。

## 版本号位置

发版前把以下三处版本号改成一致（当前为 `1.0.0`）：

| 文件 | 位置 |
|---|---|
| `extendview/__init__.py` | `__version__ = "x.y.z"` |
| `pyproject.toml` | `[project]` 下的 `version = "x.y.z"` |
| `extendview/version_info.txt` | `filevers` / `prodvers` / `FileVersion` / `ProductVersion` |

`tests/test_metadata.py` 会校验三处版本号一致，因此不一致时单元测试会失败。

## 发布前检查

1. 更新 `CHANGELOG.md`：在顶部新增该版本条目，列出新增 / 修复 / 变更。
2. 运行全部单元测试：

   ```bat
   python -m unittest discover -s tests -v
   ```

3. 源码运行冒烟测试（推荐）：`python -m extendview`，确认撞边切换、拖拽移屏、设置、托盘正常。
4. 构建独立 exe 并验证：

   ```bat
   build_exe.bat
   ```

   产物为 `dist\ExtendView.exe`。双击确认托盘图标、界面语言/主题和文件版本属性（右键 → 属性 → 详细信息）正常。

## 发布到 GitHub

首次发布（仓库尚无提交时）：

```bat
git add -A
git commit -m "release: v1.0.0"
git branch -M main
git remote add origin https://github.com/<用户名>/ExtendView.git
git push -u origin main
```

之后的版本：

```bat
git add -A
git commit -m "release: v1.0.1"
git tag v1.0.1
git push --tags
```

推送 `v*` 标签后，`.github/workflows/release.yml` 会自动：

1. 安装 Python 3.13 与 PyInstaller；
2. 运行全部单元测试；
3. 用 `--onefile --windowed --version-file extendview/version_info.txt` 构建 `ExtendView.exe`；
4. 创建 GitHub Release，自动生成发布说明并附带 `ExtendView.exe`。

也可以在 Actions 页面手动触发 `Release` 工作流（只运行测试、构建并上传 artifact，不创建 Release）。

## 手动发布（不使用 GitHub Actions 时）

1. 运行 `build_exe.bat` 生成 `dist\ExtendView.exe`。
2. 计算 SHA256 并写进 Release 说明：

   ```bat
   certutil -hashfile dist\ExtendView.exe SHA256
   ```

3. 在 GitHub Releases 新建标签（如 `v1.0.0`），上传 `dist\ExtendView.exe`，附上 `CHANGELOG.md` 中该版本的内容，并提示：exe 未做代码签名，首次运行若出现 SmartScreen 提示，点击“更多信息 → 仍要运行”即可。

> `dist/`、`build/`、`*.spec` 已在 `.gitignore` 中忽略，exe 不入库，应作为 Release 附件分发。
