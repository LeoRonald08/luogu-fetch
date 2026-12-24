# 更新日志

简体中文 · [English](CHANGELOG.en.md) · [项目首页](README.md) · [使用说明](docs/洛谷题目获取脚本使用说明.md)

## [v0.1.1](https://github.com/LeoRonald08/luogu-fetch/releases/tag/v0.1.1) · 2026-12-24

- 补充在 VS Code 中预览题面、编辑笔记和打开题解的操作步骤。使用说明改用标准 Markdown 引用。题面、索引和个人配置格式保持不变。

## [v0.1.0](https://github.com/LeoRonald08/luogu-fetch/releases/tag/v0.1.0) · 2026-12-24

首个公开版本。需要 Python 3.9 或更高版本，仅使用标准库。

### 题目与题单 · [f500b0c](https://github.com/LeoRonald08/luogu-fetch/commit/f500b0cc9d8bfad7419ce59dc95b9e03bec40783)

- 支持单题、批量和官方题单获取、样例导出、原地更新及跨题单软链接。
- 支持打开题解、为旧题面补链接，以及检查和同步本地索引 `Lists.md`。

### 自定义布局和模板 · [70e8dbb](https://github.com/LeoRonald08/luogu-fetch/commit/70e8dbb37ad4ed327a8b15c27359ba78831ec464)

- 通过 `luogu.json` 或 `-c` 自定义题号目录内的文件路径、模板、附加文件和目录。仓库仅提供 [default.json](default.json) 预设。
- 外层目录保留题号，题面模板仅追加内容。更新旧题时建议沿用原布局。

### 题库路径和跨平台兼容性 · [dbe2ff6](https://github.com/LeoRonald08/luogu-fetch/commit/dbe2ff6f76add56d653b7075f29024f3436fda44)

- 新增 `workspace` 和 `-w`，允许工具与题库分开存放。未配置时仍使用脚本目录。切换题库不会迁移旧文件。
- 改进 Windows 路径、文件名和换行处理，修正从 Windows 迁移到 macOS 时相对题库路径的解析。

### 文档

- 补齐中英文 README、使用说明、练习区约定和更新日志。英文约定仅供参考，生效文件仍为 [Luogu/AGENTS.md](Luogu/AGENTS.md)。
- 统一工具根目录、脚本目录、题库根目录和当前工作目录的含义，修正自定义布局下的文件创建与更新说明。
- 补充 PowerShell 操作、Windows 软链接权限排查，以及使用全部模板的[完整配置示例](docs/洛谷题目获取脚本使用说明.md#完整配置示例)。
