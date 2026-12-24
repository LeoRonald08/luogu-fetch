# luogu-fetch

用 Python 获取洛谷题目和官方题单，按自定义目录和模板生成适合在 Obsidian 中阅读的 Markdown 题面、笔记和源码文件。支持导出样例、打开题解、跨题单复用题目目录，以及自动维护本地索引。

## 快速开始

需要 Python 3.9 或更高版本，仅使用标准库。下载题目时需要联网。

```bash
git clone https://github.com/LeoRonald08/luogu-fetch.git
cd luogu-fetch
python3 Luogu/luogu.py --help
python3 Luogu/luogu.py P1001 -t
```

按默认配置首次获取后，打开 `Luogu/P1001/P1001.md` 阅读题面，在 `note.md` 记录思路，在 `main.cpp` 编写代码。官网样例保存在 `test/`。

| 操作 | 命令 |
|---|---|
| 查看《深入浅出》官方题单 | `python3 Luogu/luogu.py --list` |
| 获取搜索题单 | `python3 Luogu/luogu.py -f 112` |
| 更新已有题目并导出样例 | `python3 Luogu/luogu.py P1001 -u -t` |
| 打开题解列表 | `python3 Luogu/luogu.py P1001 -s` |
| 离线检查本地索引 | `python3 Luogu/luogu.py --check-list` |

同一道题在不同题单中通过相对软链接共享文件。脚本默认跳过已有题目，更新时会保留源码和笔记。生成的题目目录和 `Luogu/Lists.md` 默认由 Git 忽略。用 `-d` 指定其他目录时，请自行确认该目录的 Git 忽略规则。

[完整使用说明](docs/洛谷题目获取脚本使用说明.md) · [洛谷练习区约定](Luogu/AGENTS.md)

## 工具和题库分开放置

工具可以放在任意目录，保留 `Luogu/luogu.py` 和同级 `luogu_tools/`。无需往题库复制脚本。将以下字段加入工具仓库根目录的 `luogu.json`，路径指向存放 `Lists.md` 的目录。

```json
{
  "workspace": "~/Developer/learning/algorithms/Luogu"
}
```

保存后，题目、官方专题、查重、软链接和索引维护都会使用该题库。旧文件不会自动搬移。切换后先运行 `--check-list` 核对路径。没有配置时仍用脚本所在的 `Luogu/`。

```bash
python3 Luogu/luogu.py --check-list
python3 Luogu/luogu.py P1002 -t
python3 Luogu/luogu.py -w "/path/to/another/Luogu" --check-list
```

Windows 可使用 `py -3 Luogu/luogu.py -w "D:/算法练习/Luogu" --check-list`。JSON 路径推荐使用 `/`。外部题库使用自己的 Git 忽略规则。

`-w` 临时切换题库根目录。`-d` 仅指定本次输出父目录，在题库外使用时不更新当前题库索引。命令行相对路径基于当前目录，配置内的相对题库路径基于该配置文件所在目录。

## 自定义目录和模板

项目只提供一份[默认预设](default.json)。第一次自定义时，在仓库根目录复制一份个人配置。已有 `luogu.json` 时跳过此步。

```bash
cp -n default.json luogu.json
```

直接编辑 `luogu.json`，保存后下次运行自动读取。比如把 `"source": "main.cpp"` 改成 `"source": "src/main.cpp"`，新题的源码就会放到题号目录下的 `src/` 中。需要调整文件初始内容时，在 `templates` 字段指定[模板文件](examples/templates)。最外层目录始终使用题号，题面只允许在完整正文后追加内容。

```bash
# 使用个人配置
python3 Luogu/luogu.py P1002 -t
# 仅本次使用原始默认布局
python3 Luogu/luogu.py P1003 -c default.json -t
```

个人配置和根目录的 `templates/` 默认由 Git 忽略。修改配置不会批量迁移旧题。详见[配置字段与更新规则](docs/洛谷题目获取脚本使用说明.md#自定义目录和模板)。

## 离线测试

```bash
python3 -B -m unittest discover -s Luogu
```

测试使用临时目录和模拟数据，无需登录洛谷。
