# luogu-fetch

简体中文 · [English](README.en.md)

用 Python 获取洛谷单题、批量题目和官方题单，生成 Markdown 题面、笔记和源码文件。支持导出样例、打开题解、跨题单共享题目和维护本地索引。

[使用说明](docs/洛谷题目获取脚本使用说明.md) · [练习区约定](Luogu/AGENTS.md) · [更新日志](CHANGELOG.md)

## 快速开始

需要 Python 3.9 或更高版本，仅使用标准库。下载题目需要联网。克隆仓库需要 Git。已有源码时直接进入工具根目录 `luogu-fetch/`。

### macOS / Linux

```bash
git clone https://github.com/LeoRonald08/luogu-fetch.git
cd luogu-fetch
python3 Luogu/luogu.py --help
python3 Luogu/luogu.py P1001 -t
```

### Windows PowerShell

```powershell
git clone https://github.com/LeoRonald08/luogu-fetch.git
Set-Location .\luogu-fetch
py -3 Luogu/luogu.py --help
py -3 Luogu/luogu.py P1001 -t
$LASTEXITCODE
```

Windows 示例假设已安装 `py` 启动器，尚未经 Windows 实机验证。后续命令可将 `python3` 换为 `py -3`。参见 [Windows 路径和软链接权限](docs/洛谷题目获取脚本使用说明.md#windows-路径和软链接权限)。

首次按默认配置获取后，在 VS Code 中打开 `Luogu/P1001/P1001.md`，用[内置 Markdown 预览](docs/洛谷题目获取脚本使用说明.md#在-vs-code-中阅读和编辑)阅读题面。同目录的 `note.md` 用于记录思路，`main.cpp` 用于编写代码，`test/` 存放官网样例。

| 操作 | 命令 |
|---|---|
| 查看《深入浅出》官方题单目录 | `python3 Luogu/luogu.py --list` |
| 获取搜索题单 | `python3 Luogu/luogu.py -f 112` |
| 更新已有题目并导出样例 | `python3 Luogu/luogu.py P1001 -u -t` |
| 打开题解列表 | `python3 Luogu/luogu.py P1001 -s` |
| 离线检查本地索引 | `python3 Luogu/luogu.py --check-list` |

默认跳过已有题目。更新时保留源码和笔记正文。不同题单通过相对软链接共享同一道题，编辑任一入口下的文件都会改动原件。

## 选择题库

工具根目录包含 `default.json` 和脚本目录 `Luogu/`。题库根目录存放题目、专题和 `Lists.md`，默认是脚本目录。要分开放置，保留 `Luogu/luogu.py` 和同级 `luogu_tools/`，在工具根目录的 `luogu.json` 中设置 `workspace`。已有配置时只修改相应字段。

```json
{
  "workspace": "~/practice/Luogu"
}
```

切换题库不会移动旧文件。先核对输出的题库路径。新题库缺少索引时，检查会返回 `3`，首次成功获取或执行 `--sync-list` 时创建索引。

```bash
python3 Luogu/luogu.py --check-list
python3 Luogu/luogu.py P1002 -t
python3 Luogu/luogu.py -w "/path/to/another/Luogu" --check-list
```

- `-w` 临时切换题库。`-d` 指定本次获取的输出父目录。输出到题库外时，当前题库的索引不会更新。
- 命令行相对路径从当前工作目录计算。配置中的相对题库路径从声明它的 JSON 文件所在目录计算。
- Git 默认忽略脚本目录下生成的题目和 `Lists.md`。其他位置请检查对应目录的 Git 忽略规则。

## 自定义目录和模板

仓库只提供一份[默认预设](default.json)。在工具根目录执行适合当前终端的命令，已有 `luogu.json` 时直接编辑。

```bash
cp -n default.json luogu.json
```

```powershell
if (-not (Test-Path -LiteralPath .\luogu.json)) {
    Copy-Item -LiteralPath .\default.json -Destination .\luogu.json
}
```

将 `"source": "main.cpp"` 改为 `"source": "src/main.cpp"` 就能调整新题的源码位置。用 `templates` 指定[模板文件](examples/templates)。外层目录始终使用题号，题面模板只能在完整正文后追加内容。保存后下次运行生效，旧题不会自动迁移。

```bash
python3 Luogu/luogu.py P1002 -t
python3 Luogu/luogu.py P1003 -c default.json -t
```

第二条命令仅本次恢复默认布局，仍沿用个人题库。Git 默认忽略根目录的 `luogu.json` 和 `templates/`。参见[完整配置示例](docs/洛谷题目获取脚本使用说明.md#完整配置示例)。

## 离线测试

```bash
python3 -B -m unittest discover -s Luogu
```

测试使用临时目录和模拟数据，无需登录洛谷。
